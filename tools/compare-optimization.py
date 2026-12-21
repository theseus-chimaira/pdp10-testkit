#!/usr/bin/env python3
"""Rank historical optimization deviations; never execute guest programs."""
import argparse
import csv
import hashlib
import itertools
import os
from pathlib import Path
import subprocess
from collections import defaultdict
from decimal import Decimal

RULES = [
    ('kcc-noopt', 'kcc-opt', ('words', 'resident_words', 'ticks')),
    ('gcc-o0', 'gcc-o1', ('words', 'resident_words', 'ticks')),
    *[('gcc-' + x, 'gcc-os', ('words', 'resident_words'))
      for x in ('o0', 'o1', 'o2')],
    *[('gcc-' + x, 'gcc-o2', ('ticks',))
      for x in ('o0', 'o1', 'os')],
    ('kcc-opt', 'gcc-o1', ('words', 'resident_words', 'ticks')),
]
FIELDS = ('machine', 'test', 'family', 'baseline', 'candidate', 'metric',
          'before', 'after', 'delta', 'delta_pct', 'verdict', 'reason',
          'before_run', 'after_run', 'before_asm', 'after_asm',
          'before_disassembly', 'after_disassembly')


def write_table(path, rows):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, FIELDS, delimiter='\t')
        writer.writeheader()
        writer.writerows(rows)


def family(row):
    # Keep target policy and companion choices distinct.
    return row['family'].split('-', 1)[1]


def qualify(a, b, metric):
    if not a or not b:
        return 'missing profile'
    if a['status'] != 'pass' or b['status'] != 'pass':
        return 'semantic result not PASS'
    if not a.get('oracle') or a['oracle'] != b.get('oracle'):
        return 'oracle mismatch'
    if a.get('companion') != b.get('companion') or (
            a.get('companion') and (not a.get('companion_digest') or
            a['companion_digest'] != b.get('companion_digest'))):
        return 'companion mismatch'
    if a['compiler'] == b['compiler'] and (
            not a.get('library') or a['library'] != b.get('library')):
        return 'runtime mismatch'
    if metric == 'ticks':
        if any(r.get('speed_status') != 'measured' for r in (a, b)):
            return 'timing unavailable'
        if any(not a.get(k) or a[k] != b.get(k)
               for k in ('model', 'schema', 'emulator')):
            return 'timing model mismatch'
    else:
        key = 'size_status' if metric == 'words' else 'resident_status'
        if any(r.get(key) != 'archived' for r in (a, b)):
            return 'size unavailable'
    if any(not r.get(metric) for r in (a, b)):
        return 'metric unavailable'
    return ''


def disassemble(row, out, tool):
    if not row:
        return ''
    paths = row.get('object', '').split()
    if not paths:
        return ''
    key = hashlib.sha256(('\0'.join(paths)).encode()).hexdigest()[:24]
    dest = out / (key + '.txt')
    if not dest.exists():
        parts = []
        for path in paths:
            result = subprocess.run([str(tool), '-d', '-r', path],
                                    capture_output=True, text=True)
            if result.returncode:
                return ''
            parts.append(path + '\n' + result.stdout)
        dest.write_text('\n'.join(parts))
    return str(dest)


def compare(groups, out, tool):
    for (machine, test, target), profiles in sorted(groups.items()):
        for baseline, candidate, metrics in RULES:
            # Compare within the same archive where possible. Across
            # archives, retain all pairs rather than selecting a best run.
            aa = profiles.get(baseline, []) or [None]
            bb = profiles.get(candidate, []) or [None]
            if aa == bb == [None]:
                continue
            pairs = list(itertools.product(aa, bb))
            same = [(a, b) for a, b in pairs
                    if a and b and a['run'] == b['run']]
            if same:
                pairs = same
            for a, b in pairs:
                for metric in metrics:
                    reason = qualify(a, b, metric)
                    row = dict(machine=machine, test=test, family=target,
                               baseline=baseline, candidate=candidate,
                               metric=metric, verdict='unverified', reason=reason)
                    for prefix, source in (('before', a), ('after', b)):
                        row[prefix + '_run'] = (source or {}).get('run', '')
                        row[prefix + '_asm'] = (source or {}).get('asm', '')
                    if not reason:
                        before, after = (Decimal(r[metric]) for r in (a, b))
                        delta = after - before
                        row.update(before=before, after=after, delta=delta,
                                   delta_pct=100 * delta / before if before else '',
                                   verdict='regressed' if delta > 0 else
                                   'equal' if delta == 0 else 'improved')
                        if delta > 0:
                            for prefix, source in (('before', a), ('after', b)):
                                row[prefix + '_disassembly'] = disassemble(source, out, tool)
                    yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('tables', nargs='+', type=Path,
                        help='cells.tsv from existing optimization auditor')
    parser.add_argument('--out-dir', required=True, type=Path)
    parser.add_argument('--objdump', type=Path, default=Path(
        os.environ.get('PDP10_PREFIX', str(Path.home() / 'cross'))) /
        'bin/pdp10-objdump')
    args = parser.parse_args()
    groups = defaultdict(lambda: defaultdict(list))
    seen = set()
    for path in args.tables:
        with path.open(newline='') as stream:
            for row in csv.DictReader(stream, delimiter='\t'):
                if row['machine'] not in ('pdp6', 'ka10'):
                    continue
                key = (row['run'], row['test'], row['machine'],
                       row['family'], row['opt'], row['compiler'])
                if key in seen:
                    continue
                seen.add(key)
                groups[(row['machine'], row['test'], family(row))][
                    row['compiler'] + '-' + row['opt']].append(row)
    args.out_dir.mkdir(parents=True, exist_ok=False)
    asm = args.out_dir / 'disassembly'
    asm.mkdir()
    rows = list(compare(groups, asm, args.objdump))
    for machine in ('pdp6', 'ka10'):
        for metric in ('words', 'resident_words', 'ticks'):
            selected = [r for r in rows if r['machine'] == machine
                        and r['metric'] == metric]
            selected.sort(key=lambda r: (r['verdict'] != 'regressed',
                          -Decimal(r.get('delta_pct') or 0),
                          -Decimal(r.get('delta') or 0), r['test']))
            write_table(args.out_dir / (machine + '-' + metric + '.tsv'), selected)
            print(machine, metric, 'comparisons', len(selected),
                  'regressions', sum(r['verdict'] == 'regressed' for r in selected),
                  'unverified', sum(r['verdict'] == 'unverified' for r in selected))


if __name__ == '__main__':
    main()
