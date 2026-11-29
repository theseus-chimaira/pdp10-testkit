#!/usr/bin/env python3
"""Regenerate and check the integer-derived PDP-10 SF oracle tables."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'tests/semantic/regression/gcc-scalar-sf-rounding-v60q.c'
MASK = (1 << 36) - 1


def expected(n):
    """Return the canonical word and exactly representable rounded integer."""
    magnitude = abs(n)
    if not magnitude:
        return 0, 0
    exponent = magnitude.bit_length() - 1
    shift = exponent - 26
    if shift > 0:
        fraction, remainder = divmod(magnitude, 1 << shift)
        half = 1 << (shift - 1)
        if remainder > half or (remainder == half and fraction & 1):
            fraction += 1
        if fraction == 1 << 27:
            fraction >>= 1
            exponent += 1
    else:
        fraction = magnitude << -shift
    word = ((129 + exponent) << 27) | fraction
    shift = exponent - 26
    integer = fraction << shift if shift >= 0 else fraction >> -shift
    return ((-word if n < 0 else word) & MASK,
            -integer if n < 0 else integer)


def inputs():
    unsigned = {0, 1, 255, 256, 511, 512, 1024, MASK,
                (1 << 35) - 1, 1 << 35}
    for exponent in range(27, 36):
        ulp = 1 << (exponent - 26)
        for mantissa in (0, 1, 2):
            for offset in (-1, 0, 1):
                unsigned.add((1 << exponent) + mantissa * ulp + ulp // 2 + offset)
    signed = {n for m in unsigned if m < 1 << 35 for n in (m, -m)}
    signed.add(-(1 << 35))
    return sorted(unsigned), sorted(signed)


def main():
    text = SOURCE.read_text(encoding='ascii')
    for name, values, low, high in zip(
            ('unsigned_cases', 'signed_cases'), inputs(),
            (0, -(1 << 35)), (MASK, (1 << 35) - 1)):
        table = text.split('struct sample ' + name + '[] = {\n', 1)[1]
        table = table.split('};', 1)[0]
        rows = [tuple(int(x, 8) for x in row) for row in
                re.findall(r'\{(0[0-7]*|0)UL, (0[0-7]*|0)UL, '
                           r'(0[0-7]*|0)UL, ([01])\},', table)]
        want = []
        for value in values:
            word, integer = expected(value)
            valid = low <= integer <= high
            want.append((value & MASK, word, integer & MASK if valid else 0,
                         int(valid)))
        if rows != want:
            raise AssertionError('SF table does not match exact oracle: ' + name)
        print('%s: %d independent rows PASS' % (name, len(rows)))


if __name__ == '__main__':
    main()
