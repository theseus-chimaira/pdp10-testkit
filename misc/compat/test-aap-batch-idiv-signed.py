#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 idiv signed instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = tuple(('div_%d' % x for x in range(1, 11)))
MODE = 'doubleword'
COUNT = 100


def guest(family, number):
    """IDIV signed quotient/remainder with truncation toward zero."""
    scale = int(family[4:])
    divisor_abs = scale * 17 + 1
    quotient_abs = number * scale * 91 + 3
    remainder_abs = (number * 7) % divisor_abs
    dividend_abs = quotient_abs * divisor_abs + remainder_abs
    # Exercise each sign combination, including negative remainders.
    sign_dividend = -1 if number % 2 else 1
    sign_divisor = -1 if (scale + number) % 2 else 1
    dividend = sign_dividend * dividend_abs
    divisor = sign_divisor * divisor_abs
    quotient = sign_dividend * sign_divisor * quotient_abs
    remainder = sign_dividend * remainder_abs
    assert quotient * divisor + remainder == dividend
    assert abs(remainder) < abs(divisor)
    words = {
        0o1000: instruction(0o200, 2, address=0o1010),
        0o1001: instruction(0o200, 3, address=0o1011),
        0o1002: instruction(0o230, 2, address=0o1012),
        0o1003: instruction(0o202, 2, address=0o1020),
        0o1004: instruction(0o202, 3, address=0o1021),
        0o1005: 0o254200000000,
        0o1010: dividend & MASK,
        0o1011: MASK if dividend < 0 else 0,
        0o1012: divisor & MASK,
    }
    return words, [0o1000,0o1001,0o1002,0o1003,0o1004,0o1005], ['200','200','230','202','202','254'], quotient & MASK, [], 0o1020, remainder & MASK


if __name__ == "__main__":
    run_suite('batch-idiv-signed', FAMILIES, guest, MODE, COUNT)
