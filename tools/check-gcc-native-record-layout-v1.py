#!/usr/bin/env python3
"""Check physical initialized-record words in completed GCC matrix runs.

Pass the output directories containing the three fixture cohorts. The
oracle uses host integer arithmetic and the linked image, not generated
target loads or the compiler's reported object sizes.
"""
import collections
import os
from pathlib import Path
import re
import subprocess
import sys


def chars(*values):
    return sum((value & 511) << (27 - 9 * i)
               for i, value in enumerate(values))


EXPECTED = {
    '20021127-2.c': {'array': [chars(1, 0), chars(0, 1)]},
    'gcc-native-record-tail-padding-v1.c': {
        'singles': [chars(i) for i in (1, 2, 3)],
        'pairs': [chars(i, i + 1) for i in (1, 3, 5)],
        'triples': [chars(i, i + 1, i + 2) for i in (7, 10, 13)],
        'mixed': [chars(i) | (v & 0o777777)
                  for i, v in ((16, -17), (18, -19), (20, -21))],
        'sparse': [0, chars(0, 0, 0o777), 0, chars(0, 0o401)],
    },
    'gcc-native-nested-static-padding-v1.c': {
        'x': [chars(0o101, 0o402), 0o12345],
        'y': [chars(0o103, 0o404), 0o12346,
              chars(0o105, 0o406), 0o12347],
    },
}


def one_file(directory, pattern):
    matches = list(directory.glob(pattern))
    assert len(matches) == 1, (directory, pattern, matches)
    return matches[0]


def check_cell(status, expected, tool):
    run = status.parent / 'run'
    image = one_file(run, '*.dxr')
    labels = one_file(run, '*.labels')
    dump = subprocess.check_output([str(tool), '-d', str(image)],
                                   text=True, timeout=30)
    words = {int(a, 8): int(v, 8) for a, v in
             re.findall(r'^IMAGE\s+([0-7]+)\s+([0-7]+)', dump, re.M)}
    symbols = {n: int(v, 8) for n, v in
               (line.split() for line in labels.read_text().splitlines())}
    base = symbols['__start']
    for symbol, values in expected.items():
        offset = symbols[symbol] - base
        actual = [words[offset + i] for i in range(len(values))]
        assert actual == values, (status, symbol, actual, values)
    # These fixtures contain only word-aligned initialized data objects.
    # Check their complete extents, including the final image word, to
    # detect an extra zero reservation even after the last record.
    extents = sorted((symbols[n] - base, len(v))
                     for n, v in expected.items())
    assert all(b == a + n for (a, n), (b, _) in
               zip(extents, extents[1:])), (status, extents)
    assert extents[-1][0] + extents[-1][1] == len(words), (status, extents)


def main():
    if len(sys.argv) < 2:
        raise SystemExit('usage: check-gcc-native-record-layout-v1.py RUN_DIR...')
    tool = Path(os.environ['PDP10_PREFIX']) / 'bin/dxrcheck'
    counts = collections.Counter()
    seen = set()
    for root in sys.argv[1:]:
        for status in (Path(root) / 'cells').glob('*/status'):
            row = dict(line.split('=', 1) for line in
                       status.read_text().splitlines()
                       if '=' in line and not line.startswith('#'))
            name = Path(row.get('test', '')).name
            if row.get('compiler') != 'gcc' or name not in EXPECTED:
                continue
            key = tuple(row[k] for k in
                        ('test', 'machine', 'compiler', 'profile', 'kind'))
            assert key not in seen, key
            seen.add(key)
            assert row['status'] == 'pass', (key, row['status'])
            check_cell(status, EXPECTED[name], tool)
            counts[name] += 1
    assert counts == {name: 44 for name in EXPECTED}, counts
    for name in sorted(counts):
        print('%s: %d/44 exact physical layouts PASS' % (name, counts[name]))


if __name__ == '__main__':
    main()
