#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 byte increment instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = tuple((m + str(w) for m in ('ldci', 'dpci') for w in (3, 6, 9, 12, 18)))
MODE = 'byte-increment'
COUNT = 100


def guest(family, number):
    """PDP-6 LDCI/DPCI increment byte pointer before byte access."""
    width = int(family[4:])
    mode = family[:4]
    position = ((36 - width) * (number - 1)) // 9
    mask = (1 << width) - 1
    initial = (0o123456701234 ^ (number * 0o7654321)) & MASK
    value = ((number * 0o7654321) ^ 0o123456) & MASK
    # Increment reduces pointer position by the field size, so begin
    # one byte to the left of the desired final location.
    initial_pointer = ((position + width) << 30) | (width << 24) | 0o1014
    final_pointer = (position << 30) | (width << 24) | 0o1014
    if mode == 'ldci':
        expected = (initial >> position) & mask
        words = {0o1000: instruction(0o134, 1, address=0o1010),
                 0o1001: instruction(0o202, 1, address=0o1020),
                 0o1002: 0o254200000000,
                 0o1010: initial_pointer, 0o1014: initial}
        pcs, ops, output = [0o1000, 0o1001, 0o1002], ['134','202','254'], 0o1020
    else:
        expected = ((initial & ~(mask << position)) |
                    ((value & mask) << position)) & MASK
        words = {0o1000: instruction(0o200, 1, address=0o1016),
                 0o1001: instruction(0o136, 1, address=0o1010),
                 0o1002: 0o254200000000,
                 0o1010: initial_pointer, 0o1014: initial, 0o1016: value}
        pcs, ops, output = [0o1000,0o1001,0o1002], ['200','136','254'], 0o1014
    return words, pcs, ops, expected, [], output, final_pointer


if __name__ == "__main__":
    run_suite('batch-byte-increment', FAMILIES, guest, MODE, COUNT)
