#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 immediate alu pop instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('subi', 'andi', 'iori', 'ash', 'pop')
MODE = 'result'
COUNT = 50


def guest(family, number):
    """Build 10 independently predicted variants in each of five families."""
    value = number * 7 + 3
    words = {0o1000: instruction(0o201, 1, address=value)}
    nested = []
    if family == 'subi':
        words[0o1001] = instruction(0o275, 1, address=number)
        expected = value - number
        op = '275'
    elif family == 'andi':
        mask = (1 << number) - 1
        words[0o1001] = instruction(0o405, 1, address=mask)
        expected = value & mask
        op = '405'
    elif family == 'iori':
        mask = (1 << number) - 1
        words[0o1001] = instruction(0o435, 1, address=mask)
        expected = value | mask
        op = '435'
    elif family == 'ash':
        words[0o1001] = instruction(0o240, 1, address=number)
        expected = (value << number) & MASK
        op = '240'
    elif family == 'pop':
        words = {
            0o1000: instruction(0o200, 2, address=0o1010),
            0o1001: instruction(0o262, 2, address=0o1020),
            0o1002: instruction(0o200, 1, address=0o1020),
            0o1010: (1 << 18) | 0o1031,
            0o1031: value,
        }
        pcs = [0o1000, 0o1001, 0o1002, 0o1003]
        ops = ['200', '262', '200', '254']
        words[0o1003] = 0o254200000000
        return words, pcs, ops, value, nested, 0o1020
    else:
        raise ValueError(family)
    words[0o1002] = instruction(0o202, 1, address=0o1020)
    words[0o1003] = 0o254200000000
    pcs = [0o1000, 0o1001, 0o1002, 0o1003]
    ops = ['201', op, '202', '254']
    return words, pcs, ops, expected, nested, 0o1020


if __name__ == "__main__":
    run_suite('batch-immediate-alu-pop', FAMILIES, guest, MODE, COUNT)
