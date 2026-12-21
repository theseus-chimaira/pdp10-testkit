#!/usr/bin/env python3
"""Compare archived PDP-6 and KA10 sizes without comparing CPU timings."""
import argparse
import csv
from collections import defaultdict, Counter
from decimal import Decimal
from pathlib import Path

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('tables', nargs='+', type=Path)
    p.add_argument('--out-dir', required=True, type=Path)
    args = p.parse_args()
    groups = defaultdict(lambda: defaultdict(list))
    for path in args.tables:
        with path.open() as f:
            for r in csv.DictReader(f, delimiter='\t'):
                if r['machine'] not in ('pdp6', 'ka10') or r['status'] != 'pass':
                    continue
                # Match base with base, native with native, and companions.
                family = r['family'].split('-', 1)[1]
                target, sep, companion = family.partition('-with-')
                if target in ('pdp6', 'pdp10', 'ka10'):
                    target = 'native'
                key = (r['test'], r['compiler'], r['opt'], target, companion)
                groups[key][r['machine']].append(r)
    args.out_dir.mkdir(parents=True, exist_ok=False)
    for metric, status in [('words','size_status'), ('resident_words','resident_status')]:
        rows = []
        for key, g in groups.items():
            # Collapse repeated identical sizes, preserving evidence paths.
            def variants(cpu):
                result = {}
                for r in g[cpu]:
                    if r.get(status) == 'archived' and r.get(metric):
                        result.setdefault(int(r[metric]), r)
                return result
            a, b = variants('pdp6'), variants('ka10')
            if not a or not b:
                rows.append((*key, '', '', '', 'unverified', '', '', '', ''))
                continue
            for x, ar in a.items():
                for y, br in b.items():
                    pct = Decimal(abs(x-y))*100/min(x,y) if min(x,y) else None
                    verdict = ('normal' if x == y else 'critical') if pct is None else (
                        'critical' if pct > 10 else 'suspect' if pct > 1 else 'normal')
                    rows.append((*key,x,y,pct if pct is not None else '',verdict,
                                 ar['run'],br['run'],ar.get('object',''),br.get('object','')))
        rows.sort(key=lambda r: (r[8]=='unverified', -Decimal(r[7] or 0), r[0]))
        with (args.out_dir / (metric+'.tsv')).open('w') as f:
            w = csv.writer(f, delimiter='\t')
            w.writerow(('test','compiler','opt','family','companion','pdp6','ka10',
                        'delta_pct','verdict','pdp6_run','ka10_run','pdp6_object','ka10_object'))
            w.writerows(rows)
        print(metric, dict(Counter(r[8] for r in rows)), flush=True)

if __name__ == '__main__':
    main()
