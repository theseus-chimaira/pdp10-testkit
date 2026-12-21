#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 shift rotate instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('lsh_right', 'ash_right', 'rot_left', 'rot_right', 'ash_left')
MODE = 'result'
COUNT = 50


def guest(family, number):
    """Five shift/rotate modes with signed count and 36-bit semantics."""
    value = number * 7 + 3
    negative_count = (-number) & 0o777777
    if family == 'lsh_right':
        op, source, count = 0o242, value << 12, negative_count
        expected = source >> number
    elif family == 'ash_right':
        op, source, count = 0o240, (-value) & MASK, negative_count
        expected = (-value >> number) & MASK
    elif family == 'rot_left':
        op, source, count = 0o241, value, number
        expected = ((source << number) | (source >> (36-number))) & MASK
    elif family == 'rot_right':
        op, source, count = 0o241, value, negative_count
        expected = ((source >> number) | (source << (36-number))) & MASK
    elif family == 'ash_left':
        op, source, count = 0o240, (-value) & MASK, number
        expected = ((-value) << number) & MASK
    else:
        raise ValueError(family)
    words = {
        0o1000: instruction(0o200, 1, address=0o1010),
        0o1001: instruction(op, 1, address=count),
        0o1002: instruction(0o202, 1, address=0o1020),
        0o1003: 0o254200000000,
        0o1010: source,
    }
    return words, [0o1000, 0o1001, 0o1002, 0o1003], ['200', '%03o' % op, '202', '254'], expected, [], 0o1020


if __name__ == "__main__":
    run_suite('batch-shift-rotate', FAMILIES, guest, MODE, COUNT)
