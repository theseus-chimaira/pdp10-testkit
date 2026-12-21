#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 idiv positive instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = tuple(('div_%d' % x for x in range(1, 11)))
MODE = 'doubleword'
COUNT = 100


def guest(family, number):
    """Positive IDIV with verified quotient and remainder AC+1."""
    scale = int(family[4:])
    divisor = scale * 17 + 1
    quotient = number * scale * 91 + 3
    remainder = (number * 7) % divisor
    dividend = quotient * divisor + remainder
    assert dividend < (1 << 35) and 0 <= remainder < divisor
    words = {
        0o1000: instruction(0o200, 2, address=0o1010),
        0o1001: instruction(0o200, 3, address=0o1011),
        0o1002: instruction(0o230, 2, address=0o1012),
        0o1003: instruction(0o202, 2, address=0o1020),
        0o1004: instruction(0o202, 3, address=0o1021),
        0o1005: 0o254200000000,
        0o1010: dividend,
        0o1011: 0,
        0o1012: divisor,
    }
    return words, [0o1000,0o1001,0o1002,0o1003,0o1004,0o1005], ['200','200','230','202','202','254'], quotient, [], 0o1020, remainder


if __name__ == "__main__":
    run_suite('batch-idiv-positive', FAMILIES, guest, MODE, COUNT)
