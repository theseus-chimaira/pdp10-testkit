#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 aoj soj conditions instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('aojl', 'aoje', 'aojle', 'aojge', 'aojn', 'sojl', 'soje', 'sojle', 'sojge', 'sojn')
MODE = 'result'
COUNT = 100


def guest(family, number):
    """AOJ/SOJ arithmetic-and-conditional-jump with signed boundaries."""
    signed = number - 6
    value = signed & MASK
    is_soj = family.startswith('soj')
    result = signed - 1 if is_soj else signed + 1
    op = {'aojl': 0o341, 'aoje': 0o342, 'aojle': 0o343,
          'aojge': 0o345, 'aojn': 0o346,
          'sojl': 0o361, 'soje': 0o362, 'sojle': 0o363,
          'sojge': 0o365, 'sojn': 0o366}[family]
    condition = family[-1] if family[-2:] not in ('le','ge') else family[-2:]
    taken = {'l': result < 0, 'e': result == 0,
             'le': result <= 0, 'ge': result >= 0,
             'n': result != 0}[condition]
    words = {
        0o1000: instruction(0o200, 1, address=0o1010),
        0o1001: instruction(op, 1, address=0o1003),
        0o1002: instruction(0o254, 0, address=0o1003),
        0o1003: instruction(0o202, 1, address=0o1020),
        0o1004: 0o254200000000,
        0o1010: value,
    }
    pcs = [0o1000, 0o1001] + ([] if taken else [0o1002]) + [0o1003, 0o1004]
    ops = ['200','%03o' % op] + ([] if taken else ['254']) + ['202','254']
    return words, pcs, ops, result & MASK, [], 0o1020


if __name__ == "__main__":
    run_suite('batch-aoj-soj-conditions', FAMILIES, guest, MODE, COUNT)
