#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 doubleword shift rotate instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('lshc01', 'lshc02', 'lshc03', 'lshc09', 'lshc18', 'lshc35', 'rotc01', 'rotc02', 'rotc03', 'rotc09')
MODE = 'doubleword'
COUNT = 100


def guest(family, number):
    """Independent 72-bit unsigned doubleword shifts and rotations."""
    mode = family[:-2]
    count = int(family[-2:]) if family[-2:].isdigit() else int(family[-1])
    # Ten signed and unsigned operand shapes, including sign boundaries.
    left = OPERANDS[number - 1]
    right = OPERANDS[(number + 3) % 10]
    value = (left << 36) | right
    mask72 = (1 << 72) - 1
    if mode == 'lshc':
        op = 0o246
        expected = (value << count) & mask72
    elif mode == 'rotc':
        op = 0o245
        expected = ((value << count) | (value >> (72 - count))) & mask72
    elif mode == 'ashc':
        op = 0o244
        signed = value if left < (1 << 35) else value - (1 << 72)
        expected = (signed << count) & mask72
    else:
        raise ValueError(family)
    words = {
        0o1000: instruction(0o200, 2, address=0o1010),
        0o1001: instruction(0o200, 3, address=0o1011),
        0o1002: instruction(op, 2, address=count),
        0o1003: instruction(0o202, 2, address=0o1020),
        0o1004: instruction(0o202, 3, address=0o1021),
        0o1005: 0o254200000000,
        0o1010: left,
        0o1011: right,
    }
    return words, [0o1000,0o1001,0o1002,0o1003,0o1004,0o1005], ['200','200','%03o' % op,'202','202','254'], expected >> 36, [], 0o1020, expected & MASK


if __name__ == "__main__":
    run_suite('batch-doubleword-shift-rotate', FAMILIES, guest, MODE, COUNT)
