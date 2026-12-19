#!/usr/bin/env python3
"""Report existing optimization Policy results and assembly differences.

No new acceptance rules: near-equality is a diagnostic only. The existing
auditor verifies comparable archive evidence, target words and guest ticks.
"""
import argparse
from collections import Counter
import csv
from decimal import Decimal
import difflib
import hashlib
from itertools import groupby
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
KEYS = ('run', 'test', 'compiler', 'machine', 'family', 'kind')
PAIR = (*KEYS, 'baseline', 'candidate')
METRICS = {'words', 'resident_words', 'ticks', 'peak_stack_words'}
EXTRA = ('similarity', 'before_asm', 'after_asm', 'assembly', 'diff')


def rows(path):
    with path.open(newline='') as stream:
        yield from csv.DictReader(stream, delimiter='\t')


def key(row, fields):
    return tuple(row[name] for name in fields)


def similarity(row, threshold):
    """Never classify incomparable measurements as equal or near-equal."""
    if row['metric'] not in METRICS or row['verdict'] not in (
            'equal', 'improved', 'regressed'):
        return ''
    if row['verdict'] == 'equal':
        return 'equal'
    if row['delta_pct'] and abs(Decimal(row['delta_pct'])) <= threshold:
        return 'near'
    return ''


def assembly(before, after, out, pair):
    """Compare primary assembly literally; do not strip meaningful syntax."""
    if not before or not after:
        return 'missing', ''
    try:
        a, b = Path(before).read_bytes(), Path(after).read_bytes()
    except OSError:
        return 'missing', ''
    if a == b:
        return 'identical', ''
    name = hashlib.sha256(repr(pair).encode('utf-8')).hexdigest() + '.diff'
    path = out / 'diffs' / name
    # Preserve all lines, including directives and comments; a textual
    # difference is not a semantic or machine-code equivalence proof.
    with path.open('w', encoding='utf-8', newline='') as stream:
        stream.writelines(difflib.unified_diff(
            a.decode('utf-8', 'backslashreplace').splitlines(keepends=True),
            b.decode('utf-8', 'backslashreplace').splitlines(keepends=True),
            fromfile=before, tofile=after))
    return 'different', str(path.relative_to(out))


def writer(stream, fields):
    result = csv.DictWriter(stream, fieldnames=fields, delimiter='\t',
                            lineterminator='\n', extrasaction='ignore')
    result.writeheader()
    return result


def report(audits, out, threshold):
    from contextlib import ExitStack
    out.mkdir(parents=True, exist_ok=True)
    (out / 'diffs').mkdir()
    counts = Counter()
    with ExitStack() as stack:
        def table(name, fields):
            return writer(stack.enter_context((out / name).open('w', newline='')), fields)
        first = audits[0] / 'comparisons.tsv'
        with first.open(newline='') as stream:
            fields = next(csv.reader(stream, delimiter='\t'))
        outputs = {name: table(name + '.tsv', (*fields, *EXTRA)) for name in
                   ('failures', 'similar', 'unverified')}
        failed_cells = table('failed-cells.tsv', (*KEYS, 'opt', 'status', 'asm'))
        seen_runs = set()
        for audit in audits:
            cells = {}
            runs = set()
            for row in rows(audit / 'cells.tsv'):
                ident = key(row, (*KEYS, 'opt'))
                if ident in cells:
                    raise ValueError('duplicate cell: ' + repr(ident))
                cells[ident] = row['asm']
                runs.add(row['run'])
                counts['cells'] += 1
                if row['status'] != 'pass':
                    failed_cells.writerow(row)
                    counts['failed cells'] += 1
            if seen_runs & runs:
                raise ValueError('duplicate run in audit inputs')
            seen_runs.update(runs)
            for pair, group in groupby(rows(audit / 'comparisons.tsv'),
                                       lambda r: key(r, PAIR)):
                flagged = []
                for row in group:
                    row['similarity'] = similarity(row, threshold)
                    metric, verdict = row['metric'], row['acceptance']
                    if row['rule'] != 'diagnostic':
                        counts[metric, verdict] += 1
                    targets = []
                    if verdict == 'fail':
                        targets.append('failures')
                    if verdict == 'unverified':
                        targets.append('unverified')
                    if row['similarity']:
                        targets.append('similar')
                        counts[metric, row['similarity']] += 1
                    if targets:
                        flagged.append((row, targets))
                if not flagged:
                    continue
                before = cells.get((*pair[:-2], pair[-2]), '')
                after = cells.get((*pair[:-2], pair[-1]), '')
                # Do not generate diffs solely for unverified pairs.
                state, diff = ('not compared', '')
                if any(set(targets) - {'unverified'} for _, targets in flagged):
                    state, diff = assembly(before, after, out, pair)
                    counts['assembly', state] += 1
                for row, targets in flagged:
                    row.update(before_asm=before, after_asm=after,
                               assembly=state, diff=diff)
                    for target in targets:
                        outputs[target].writerow(row)
                        counts[target] += 1
    lines = ['# Optimization Policy comparison', '',
             'Near-equality: absolute percent change from baseline <= %s%%.' % threshold,
             'Equality and near-equality are not additional Policy failures.',
             'Size is in target words; speed is matched guest logical ticks.',
             'Assembly diffs compare primary source text, not machine-code equivalence.',
             '', '## Coverage', '']
    lines.extend('- %s: %d' % (name, counts[name]) for name in
                 ('cells', 'failed cells', 'failures', 'similar', 'unverified'))
    lines += ['', '## Metric counts', '', '| Metric | Result | Count |',
              '| --- | --- | ---: |']
    lines.extend('| %s | %s | %d |' % (*k, counts[k])
                 for k in sorted(k for k in counts if isinstance(k, tuple)))
    lines += ['', '## Inputs', ''] + ['- `%s`' % p for p in audits]
    lines += ['', 'Full detail: failures.tsv, similar.tsv, unverified.tsv,',
              'failed-cells.tsv and diffs/.']
    summary = '\n'.join(lines) + '\n'
    (out / 'report.md').write_text(summary)
    print(summary, end='')
    return 1 if counts['failures'] or counts['failed cells'] else 2 if counts['unverified'] or not counts['cells'] else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument('--run-dir', action='append', type=Path)
    inputs.add_argument('--audit-dir', action='append', type=Path)
    parser.add_argument('--out-dir', required=True, type=Path)
    parser.add_argument('--near-pct', type=Decimal, default=Decimal(5))
    parser.add_argument('--size-only', action='store_true')
    parser.add_argument('--strict-size', action='store_true')
    parser.add_argument('--require-stack', action='store_true')
    parser.add_argument('--max-regression-pct', type=Decimal, default=Decimal(0))
    args = parser.parse_args()
    if not args.near_pct.is_finite() or args.near_pct < 0:
        parser.error('invalid --near-pct')
    if args.audit_dir and (args.size_only or args.strict_size or
                           args.require_stack or args.max_regression_pct):
        parser.error('Policy switches apply only to --run-dir')
    if not args.max_regression_pct.is_finite() or args.max_regression_pct < 0:
        parser.error('invalid --max-regression-pct')
    if args.size_only and (args.require_stack or args.max_regression_pct):
        parser.error('--size-only cannot request a timing or stack gate')
    try:
        args.out_dir.mkdir(parents=True, exist_ok=False)
        audits = args.audit_dir or []
        for i, run in enumerate(args.run_dir or []):
            audit = args.out_dir / ('audit-%d' % (i + 1))
            cmd = [sys.executable, str(HERE / 'audit-optimization-quality-v3.py'),
                   '--run-dir', str(run), '--out-dir', str(audit)]
            if args.size_only:
                cmd.append('--size-only')
            if args.strict_size:
                cmd.append('--strict-size')
            if args.require_stack:
                cmd.append('--require-stack')
            if args.max_regression_pct:
                cmd.extend(('--max-regression-pct', str(args.max_regression_pct)))
            rc = subprocess.call(cmd)
            if rc not in (0, 1, 2) or not (audit / 'comparisons.tsv').is_file():
                raise ValueError('archive auditor failed: ' + str(run))
            audits.append(audit)
        return report(audits, args.out_dir, args.near_pct)
    except (OSError, ValueError, KeyError) as exc:
        print('optimization report: ' + str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
