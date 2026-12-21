#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 ashc right instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = tuple(('ashc%02d' % n for n in (1, 2, 3, 4, 5, 6, 7, 8, 9, 18)))
MODE = 'doubleword'
COUNT = 100


def guest(family, number):
    """PDP-6 ASHC arithmetic right shift with duplicate sign bits."""
    count = int(family[4:])
    left = OPERANDS[number - 1]
    right = OPERANDS[(number + 3) % 10]
    sign = left & (1 << 35)
    data_mask = (1 << 35) - 1
    # Arithmetic doubleword contains 70 data bits. AC+1 bit 35 is a
    # redundant sign position; ASHC does not shift it into AC's data.
    payload = ((left & data_mask) << 35) | (right & data_mask)
    signed = payload - (1 << 70) if sign else payload
    payload = (signed >> count) & ((1 << 70) - 1)
    upper = sign | (payload >> 35)
    lower = sign | (payload & data_mask)
    words = {
        0o1000: instruction(0o200, 2, address=0o1010),
        0o1001: instruction(0o200, 3, address=0o1011),
        0o1002: instruction(0o244, 2, address=(-count) & 0o777777),
        0o1003: instruction(0o202, 2, address=0o1020),
        0o1004: instruction(0o202, 3, address=0o1021),
        0o1005: 0o254200000000,
        0o1010: left,
        0o1011: right,
    }
    return words, [0o1000,0o1001,0o1002,0o1003,0o1004,0o1005], ['200','200','244','202','202','254'], upper, [], 0o1020, lower


if __name__ == "__main__":
    run_suite('batch-ashc-right', FAMILIES, guest, MODE, COUNT)
