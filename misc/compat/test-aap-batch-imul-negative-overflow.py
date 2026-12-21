#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 imul negative overflow instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = tuple(('mul_%d' % x for x in range(1, 11)))
MODE = 'result'
COUNT = 100


def guest(family, number):
    """Negative product with overflow beyond a 35-bit IMUL payload.

    PDP-6 IMUL retains the low 35 payload bits for these overflowing
    negative magnitudes; the 36th bit is the product sign, not a modulo-36
    overflow bit. Confirmed previously for the 0777777 operand case.
    """
    scale = int(family[4:])
    multiplicand = -((1 << 17) + scale * 0o12345 + number)
    multiplier = (1 << 18) + number * 0o1765 + scale
    product = multiplicand * multiplier
    assert product <= -(1 << 35) and abs(multiplicand) < (1 << 35)
    expected = (-(abs(product) & ((1 << 35) - 1))) & MASK
    words = {
        0o1000: instruction(0o200, 1, address=0o1012),
        0o1001: instruction(0o220, 1, address=0o1010),
        0o1002: instruction(0o202, 1, address=0o1020),
        0o1003: 0o254200000000,
        0o1010: multiplier,
        0o1012: multiplicand & MASK,
    }
    return words, [0o1000, 0o1001, 0o1002, 0o1003], ['200', '220', '202', '254'], expected, [], 0o1020


if __name__ == "__main__":
    run_suite('batch-imul-negative-overflow', FAMILIES, guest, MODE, COUNT)
