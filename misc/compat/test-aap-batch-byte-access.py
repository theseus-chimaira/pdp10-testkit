#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 byte access instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = tuple((m + str(w) for m in ('ldc', 'dpc') for w in (3, 6, 9, 12, 18)))
MODE = 'byte'
COUNT = 100


def guest(family, number):
    """PDP-6 LDC/DPC byte pointer transfer, multiple field widths."""
    width = int(family[3:])
    mode = family[:3]
    # Starting at the most significant fitting field, move the position
    # towards the right as the test index increases.
    position = ((36 - width) * (number - 1)) // 9
    mask = (1 << width) - 1
    initial = (0o123456701234 ^ (number * 0o7654321)) & MASK
    value = ((number * 0o7654321) ^ 0o123456) & MASK
    pointer = (position << 30) | (width << 24) | 0o1014
    if mode == 'ldc':
        op = 0o135
        expected = (initial >> position) & mask
        words = {0o1000: instruction(op, 1, address=0o1010),
                 0o1001: instruction(0o202, 1, address=0o1020),
                 0o1002: 0o254200000000,
                 0o1010: pointer, 0o1014: initial}
        pcs, ops, output = [0o1000, 0o1001, 0o1002], ['135','202','254'], 0o1020
    else:
        op = 0o137
        expected = ((initial & ~(mask << position)) |
                    ((value & mask) << position)) & MASK
        words = {0o1000: instruction(0o200, 1, address=0o1016),
                 0o1001: instruction(op, 1, address=0o1010),
                 0o1002: 0o254200000000,
                 0o1010: pointer, 0o1014: initial, 0o1016: value}
        pcs, ops, output = [0o1000,0o1001,0o1002], ['200','137','254'], 0o1014
    return words, pcs, ops, expected, [], output


if __name__ == "__main__":
    run_suite('batch-byte-access', FAMILIES, guest, MODE, COUNT)
