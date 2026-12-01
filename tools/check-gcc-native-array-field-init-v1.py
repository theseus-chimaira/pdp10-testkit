#!/usr/bin/env python3
"""Verify native array-field initializers in actual matrix-linked DXRs.

Run with the completed original and regression matrix output directories.
Expected words are derived from host integers, not target loads or GCC
object sizes. The final image boundary also detects surplus reservations.
"""
import collections
import os
from pathlib import Path
import re
import subprocess
import sys


def bytes9(*values):
    return sum((v & 0o777) << (27 - 9 * i) for i, v in enumerate(values))


def halves(a, b):
    return ((a & 0o777777) << 18) | (b & 0o777777)


EXPECTED = {
    'global_packed_init_copy_more.c': ('gp', [
        bytes9(1, 2, 3, 4), bytes9(5) | 11, halves(-12, 13),
        bytes9(6, 7, 8, 9), 10]),
    'gcc-native-array-field-init-v1.c': ('records', [
        bytes9(1, 2, 3, 4), bytes9(0o405) | 11, halves(-12, 13),
        bytes9(6, 7, 8, 9), 0o12345,
        0, bytes9(0o777), halves(-0o400, 0), bytes9(0, 0, 0o401),
        (-17) & ((1 << 36) - 1)]),
}


def one(directory, pattern):
    files = list(directory.glob(pattern))
    assert len(files) == 1, (directory, pattern)
    return files[0]


def main():
    tool = Path(os.environ['PDP10_PREFIX']) / 'bin/dxrcheck'
    counts = collections.Counter()
    seen = set()
    for root in sys.argv[1:]:
        for status in (Path(root) / 'cells').glob('*/status'):
            row = dict(s.split('=', 1) for s in status.read_text().splitlines()
                       if '=' in s and not s.startswith('#'))
            name = Path(row['test']).name
            if row['compiler'] != 'gcc' or name not in EXPECTED:
                continue
            key = tuple(row[k] for k in ('test', 'machine', 'compiler', 'profile', 'kind'))
            assert key not in seen and row['status'] == 'pass', (key, row['status'])
            seen.add(key)
            run = status.parent / 'run'
            image = subprocess.check_output([str(tool), '-d', str(one(run, '*.dxr'))],
                                            text=True, timeout=30)
            words = {int(a, 8): int(v, 8) for a, v in
                     re.findall(r'^IMAGE\s+([0-7]+)\s+([0-7]+)', image, re.M)}
            report = one(run, '*.report.txt').read_text()
            start = int(re.search(r'^start=([0-7]+)$', report, re.M).group(1), 8)
            labels = {n: int(v, 8) for n, v in
                      (s.split() for s in one(run, '*.labels').read_text().splitlines())}
            symbol, expected = EXPECTED[name]
            offset = labels[symbol] - start
            actual = [words[offset + i] for i in range(len(expected))]
            assert actual == expected, (key, actual, expected)
            assert offset + len(expected) == len(words), (key, offset, len(words))
            counts[name] += 1
    assert counts == {name: 44 for name in EXPECTED}, counts
    for name in sorted(counts):
        print('%s: %d/44 exact physical layouts PASS' % (name, counts[name]))


if __name__ == '__main__':
    main()
