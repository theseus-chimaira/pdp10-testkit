#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 byte pointer instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = tuple(('ibp%d' % w for w in (1, 2, 3, 4, 6, 7, 8, 9, 12, 18)))
MODE = 'pointer'
COUNT = 100


def guest(family, number):
    """IBP increments a PDP-6 byte pointer without loading its data."""
    width = int(family[3:])
    position = ((36 - width) * (number - 1)) // 9
    initial = ((position + width) << 30) | (width << 24) | 0o1014
    expected = (position << 30) | (width << 24) | 0o1014
    words = {
        0o1000: instruction(0o133, 0, address=0o1010),
        0o1001: instruction(0o200, 1, address=0o1010),
        0o1002: instruction(0o202, 1, address=0o1020),
        0o1003: 0o254200000000,
        0o1010: initial,
        0o1014: number * 0o1234567,
    }
    return words, [0o1000, 0o1001, 0o1002, 0o1003], ['133', '200', '202', '254'], expected, [], 0o1020, expected


if __name__ == "__main__":
    run_suite('batch-byte-pointer', FAMILIES, guest, MODE, COUNT)
