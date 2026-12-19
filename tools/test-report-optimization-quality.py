#!/usr/bin/env python3
"""Exercise the reporter using tables in the existing Policy format."""
import csv
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPORT = HERE / 'report-optimization-quality.py'
KEYS = ('run', 'test', 'compiler', 'machine', 'family', 'kind')


def write(path, fields, records):
    with path.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, delimiter='\t')
        writer.writeheader()
        writer.writerows(records)


def read(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream, delimiter='\t'))


def main():
    os.environ.setdefault('TMPDIR', str(Path.home() / 'tmp'))
    Path(os.environ['TMPDIR']).mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=os.environ['TMPDIR']) as tmp:
        root = Path(tmp)
        audit, out = root / 'audit', root / 'report'
        audit.mkdir()
        a, b = root / 'a.s', root / 'b.s'
        a.write_text('MOVE 1,2\n')
        b.write_text('MOVE 1,3\n')
        common = dict(zip(KEYS, ('run', 'source.c', 'gcc', 'pdp6', 'native', 'semantic')))
        write(audit / 'cells.tsv', (*KEYS, 'opt', 'status', 'asm'), [
            dict(common, opt='o1', status='pass', asm=str(a)),
            dict(common, opt='o2', status='pass', asm=str(b)),
            dict(common, opt='os', status='fail', asm='')])
        pair = dict(common, baseline='o1', candidate='o2', rule='nonincreasing')
        records = [
            dict(pair, metric='words', verdict='regressed', acceptance='fail', delta_pct='3'),
            dict(pair, metric='resident_words', verdict='equal', acceptance='pass', delta_pct='0'),
            dict(pair, metric='ticks', verdict='improved', acceptance='pass', delta_pct='-5'),
            dict(pair, metric='peak_stack_words', verdict='improved', acceptance='pass', delta_pct='-6'),
            dict(pair, metric='correctness', verdict='failed', acceptance='fail', delta_pct='',
                 baseline='os'),
            dict(pair, metric='ticks', verdict='profile_unverified', acceptance='unverified',
                 delta_pct='0', baseline='os')]
        write(audit / 'comparisons.tsv', (*KEYS, 'baseline', 'candidate',
              'rule', 'metric', 'verdict', 'acceptance', 'delta_pct'), records)
        rc = subprocess.call([sys.executable, str(REPORT), '--audit-dir', str(audit),
                              '--out-dir', str(out)])
        assert rc == 1
        failures = read(out / 'failures.tsv')
        similar = read(out / 'similar.tsv')
        unverified = read(out / 'unverified.tsv')
        assert len(failures) == 2 and len(similar) == 3 and len(unverified) == 1
        assert [r['similarity'] for r in similar] == ['near', 'equal', 'near']
        assert failures[0]['assembly'] == 'different'
        assert failures[1]['assembly'] == 'missing'
        assert len(list((out / 'diffs').glob('*.diff'))) == 1
        diff = (out / failures[0]['diff']).read_text()
        assert '-MOVE 1,2' in diff and '+MOVE 1,3' in diff
        assert len(read(out / 'failed-cells.tsv')) == 1
        assert not unverified[0]['similarity']
    print('Optimization report tests PASS')


if __name__ == '__main__':
    main()
