#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 imul negative instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = tuple(('mul_%d' % x for x in range(1, 11)))
MODE = 'result'
COUNT = 100


def guest(family, number):
    """IMUL low-word outputs where mathematical product fits 35 bits.

    The overflow path is deliberately NOT modeled by this fixture.
    Ten multiplicand sizes by ten multiplier values exercise the
    nonoverflow multiplier microcycles without treating overflow output
    as a plain truncated twos-complement result.
    """
    scale = int(family[4:])
    multiplicand = -(scale * 0o12345 + number)
    multiplier = number * 0o1765 + scale
    product = multiplicand * multiplier
    assert -(1 << 35) < product < 0
    words = {
        0o1000: instruction(0o200, 1, address=0o1012),
        0o1001: instruction(0o220, 1, address=0o1010),
        0o1002: instruction(0o202, 1, address=0o1020),
        0o1003: 0o254200000000,
        0o1010: multiplier,
        0o1012: multiplicand & MASK,
    }
    return words, [0o1000, 0o1001, 0o1002, 0o1003], ['200', '220', '202', '254'], product & MASK, [], 0o1020


if __name__ == "__main__":
    run_suite('batch-imul-negative', FAMILIES, guest, MODE, COUNT)
