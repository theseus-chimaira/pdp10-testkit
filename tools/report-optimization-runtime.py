#!/usr/bin/env python3
"""Partition the existing optimization auditor's timing verdicts by CPU.

No new acceptance rule: preserve the recorded Policy verdict. Near results
are diagnostic only, using the same five-percent default as the size report.
"""
import argparse
from collections import Counter
import csv
from decimal import Decimal
from pathlib import Path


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
    lines = ['CPU\tmeasured_pairs\tfailures\tequal\tnear_non_equal\tunverified']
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
        subsets = {
            'speed-failures': lambda r: r['acceptance'] == 'fail',
            'speed-similar': lambda r: bool(r['similarity']),
            'speed-unverified': lambda r: r['verdict'] not in ('improved', 'equal', 'regressed'),
            'speed-diagnostic-regressions': lambda r: r['acceptance'] == 'diagnostic' and r['verdict'] == 'regressed',
        }
        for name, predicate in subsets.items():
            with (args.out_dir / (cpu + '-' + name + '.tsv')).open('w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=fields, delimiter='\t')
                writer.writeheader()
                writer.writerows(r for r in selected if predicate(r))
        lines.append('%s\t%d\t%d\t%d\t%d\t%d' %
                     (cpu, counts['measured'], counts['fail'], counts['equal'],
                      counts['near'], counts['unverified']))
    summary = '\n'.join(lines) + '\n'
    (args.out_dir / 'speed-summary.tsv').write_text(summary)
    print(summary, end='')


if __name__ == '__main__':
    main()
