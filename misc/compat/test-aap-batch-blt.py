#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 blt instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = tuple(('len%d' % d for d in range(1, 11)))
MODE = 'blt'
COUNT = 100


def guest(family, number):
    """BLT with lengths 1..10 and ten independent 36-bit input patterns."""
    length = int(family[3:])
    source = 0o1200
    dest = 0o1300
    words = {
        0o1000: instruction(0o200, 1, address=0o1010),
        0o1001: instruction(0o251, 1, address=dest + length - 1),
        0o1002: 0o254200000000,
        0o1010: (source << 18) | dest,
    }
    for i in range(length):
        words[source + i] = (number * 0o123456701 + i * 0o54321) & MASK
    return words, [0o1000, 0o1001, 0o1002], ['200', '251', '254'], words[source + length - 1], [], dest + length - 1


if __name__ == "__main__":
    run_suite('batch-blt', FAMILIES, guest, MODE, COUNT)
