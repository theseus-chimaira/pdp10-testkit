#!/usr/bin/env python3
"""Report relative timing and linked resident sizes by CPU.

Historical rank verdicts remain available for provenance, but do not
establish absolute regressions against a qualified compiler reference.
Near results are diagnostic, using the existing five-percent threshold.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import importlib.util
from decimal import Decimal
from pathlib import Path


def read_cells(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream, delimiter='\t'))


def linked_words(row, audit):
    if row['status'] != 'pass' or not row['ini']:
        return None
    ini = Path(row['ini'])
    if not ini.name.endswith('-run.ini'):
        return None
    image = ini.with_name(ini.name[:-8] + '.dxr')
    try:
        if image.stat().st_mtime_ns < Path(row['asm']).stat().st_mtime_ns:
            return None
        text, bss = audit.read_image(image)
        return text + bss
    except (OSError, ValueError, audit.struct.error):
        return None


def companion_digest(row):
    directory = Path(row['asm']).parent
    files = sorted(directory.glob('companion*.s'))
    return tuple((p.name, hashlib.sha256(p.read_bytes()).hexdigest())
                 for p in files)


def report_linked(cells, out, near):
    # Reuse the canonical DXR reader and comparison-pair enumeration.
    path = Path(__file__).with_name('audit-optimization-quality-v3.py')
    spec = importlib.util.spec_from_file_location('quality_linked', path)
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    groups = defaultdict(dict)
    keys = ('run', 'machine', 'test', 'compiler', 'family', 'kind')
    for row in cells:
        key = tuple(row[k] for k in keys)
        row['linked_words'] = linked_words(row, audit)
        if row['opt'] in groups[key]:
            raise ValueError('duplicate archived profile: ' + str(key))
        groups[key][row['opt']] = row
    fields = (*keys, 'baseline', 'candidate', 'object_before', 'object_after',
              'linked_before', 'linked_after', 'delta_words', 'delta_pct',
              'verdict', 'similarity', 'reason')
    rows = []
    for key, group in sorted(groups.items()):
        for a, b in audit.rules(key[3], group):
            x, y = group.get(a, {}), group.get(b, {})
            row = dict(zip(keys, key), baseline=a, candidate=b,
                       object_before=x.get('words', ''), object_after=y.get('words', ''),
                       linked_before=x.get('linked_words'), linked_after=y.get('linked_words'),
                       delta_words='', delta_pct='', verdict='unverified',
                       similarity='', reason='')
            n, m = row['linked_before'], row['linked_after']
            if n is None or m is None:
                row['reason'] = 'missing valid successful linked image'
            elif not x.get('library') or x['library'] != y.get('library'):
                row['reason'] = 'runtime library digest differs or missing'
            elif companion_digest(x) != companion_digest(y):
                row['reason'] = 'fixed companion assembly differs'
            else:
                d = m - n
                pct = Decimal(100) * d / n
                row.update(delta_words=d, delta_pct=format(pct, '.6f'),
                           verdict='growth' if d > 0 else 'shrinkage' if d < 0 else 'equal',
                           similarity='equal' if d == 0 else 'near' if abs(pct) <= near else '')
            rows.append(row)
    summary = ['CPU\tmeasured_pairs\tlinked_growth\tequal\tnear_non_equal\tunverified']
    for cpu in ('pdp6', 'ka10'):
        selected = [r for r in rows if r['machine'] == cpu]
        counts = Counter(r['verdict'] for r in selected)
        subsets = {
            'linked-relative-comparisons': lambda r: True,
            'linked-relative-growth': lambda r: r['verdict'] == 'growth',
            'linked-relative-similar': lambda r: bool(r['similarity']),
            'linked-unverified': lambda r: r['verdict'] == 'unverified',
        }
        for name, predicate in subsets.items():
            with (out / (cpu + '-' + name + '.tsv')).open('w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=fields, delimiter='\t')
                writer.writeheader()
                writer.writerows(r for r in selected if predicate(r))
        summary.append('%s\t%d\t%d\t%d\t%d\t%d' %
                       (cpu, len(selected) - counts['unverified'], counts['growth'],
                        counts['equal'], sum(r['similarity'] == 'near' for r in selected),
                        counts['unverified']))
    (out / 'linked-relative-summary.tsv').write_text('\n'.join(summary) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--comparisons', type=Path, required=True)
    parser.add_argument('--out-dir', type=Path, required=True)
    parser.add_argument('--near-pct', type=Decimal, default=Decimal(5))
    args = parser.parse_args()
    if not args.near_pct.is_finite() or args.near_pct < 0:
        parser.error('near-pct must be finite and nonnegative')
    args.out_dir.mkdir(parents=True, exist_ok=True)
    with args.comparisons.open(newline='') as stream:
        reader = csv.DictReader(stream, delimiter='\t')
        fields = list(reader.fieldnames) + ['delta_pct', 'similarity']
        rows = [r for r in reader if r['metric'] == 'ticks']
    lines = ['CPU\tmeasured_pairs\trelative_slowdowns\thistorical_rank_failures\tequal\tnear_non_equal\tunverified']
    for cpu in ('pdp6', 'ka10'):
        selected = [r for r in rows if r['machine'] == cpu]
        counts = Counter()
        for row in selected:
            row.update(delta_pct='', similarity='')
            if row['verdict'] not in ('improved', 'equal', 'regressed'):
                counts['unverified'] += 1
                continue
            before, after = int(row['before']), int(row['after'])
            if before <= 0 or after <= 0:
                raise ValueError('invalid measured tick count')
            delta = Decimal(100) * (after - before) / before
            row['delta_pct'] = format(delta, '.6f')
            if delta == 0:
                row['similarity'] = 'equal'
            elif abs(delta) <= args.near_pct:
                row['similarity'] = 'near'
            counts['measured'] += 1
            counts[row['similarity']] += 1
            counts['fail'] += row['acceptance'] == 'fail'
            counts['slower'] += row['verdict'] == 'regressed'
        subsets = {
            'historical-speed-rank-failures': lambda r: r['acceptance'] == 'fail',
            'speed-relative-slowdowns': lambda r: r['verdict'] == 'regressed',
            'speed-similar': lambda r: bool(r['similarity']),
            'speed-unverified': lambda r: r['verdict'] not in ('improved', 'equal', 'regressed'),
            'speed-diagnostic-regressions': lambda r: r['acceptance'] == 'diagnostic' and r['verdict'] == 'regressed',
        }
        for name, predicate in subsets.items():
            with (args.out_dir / (cpu + '-' + name + '.tsv')).open('w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=fields, delimiter='\t')
                writer.writeheader()
                writer.writerows(r for r in selected if predicate(r))
        lines.append('%s\t%d\t%d\t%d\t%d\t%d\t%d' %
                     (cpu, counts['measured'], counts['slower'], counts['fail'], counts['equal'],
                      counts['near'], counts['unverified']))
    summary = '\n'.join(lines) + '\n'
    (args.out_dir / 'speed-summary.tsv').write_text(summary)
    print(summary, end='')
    cells = args.comparisons.with_name('cells.tsv')
    if cells.is_file():
        report_linked(read_cells(cells), args.out_dir, args.near_pct)
    (args.out_dir / 'interpretation.md').write_text(
        '# Interpretation\n\n'
        'All cross-level ranks are relative diagnostics. Historical rank '
        'failures are retained for provenance, not absolute Policy verdicts. '
        'Linked DXR size includes linked runtime and static BSS, but does not '
        'measure peak stack. SIMH ticks are relative, not hardware cycles. '
        'Absolute qualification requires a matching qualified reference, '
        'runtime and ABI, semantic checks, and measured stack evidence.\n')


if __name__ == '__main__':
    main()
