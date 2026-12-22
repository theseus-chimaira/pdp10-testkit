#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 byte word boundary instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = tuple((m + str(w) for m in ('ldci', 'dpci') for w in (3, 6, 9, 12, 18)))
MODE = 'byte-increment'
COUNT = 100


def guest(family, number):
    """Preincrement byte pointer at a PDP-6 word boundary."""
    width = int(family[4:])
    mode = family[:4]
    position = 36 - width
    mask = (1 << width) - 1
    old_word = (0o765432107654 ^ (number * 0o1234567)) & MASK
    next_word = (0o123456701234 ^ (number * 0o7654321)) & MASK
    value = ((number * 0o7654321) ^ 0o123456) & MASK
    # The pointer is at the right end (P=0). Incrementing advances
    # to the next word and positions the next byte at P=36-S.
    initial_pointer = (width << 24) | 0o1014
    final_pointer = (position << 30) | (width << 24) | 0o1015
    if mode == 'ldci':
        expected = (next_word >> position) & mask
        words = {0o1000: instruction(0o134, 1, address=0o1010),
                 0o1001: instruction(0o202, 1, address=0o1020),
                 0o1002: 0o254200000000,
                 0o1010: initial_pointer,
                 0o1014: old_word, 0o1015: next_word}
        pcs, ops, output = [0o1000,0o1001,0o1002], ['134','202','254'], 0o1020
    else:
        expected = ((next_word & ~(mask << position)) |
                    ((value & mask) << position)) & MASK
        words = {0o1000: instruction(0o200, 1, address=0o1016),
                 0o1001: instruction(0o136, 1, address=0o1010),
                 0o1002: 0o254200000000,
                 0o1010: initial_pointer, 0o1014: old_word,
                 0o1015: next_word, 0o1016: value}
        pcs, ops, output = [0o1000,0o1001,0o1002], ['200','136','254'], 0o1015
    return words, pcs, ops, expected, [], output, final_pointer


if __name__ == "__main__":
    run_suite('batch-byte-word-boundary', FAMILIES, guest, MODE, COUNT)
