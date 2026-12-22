#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 immediate multiply transfer instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('xori', 'movni', 'imuli', 'subm', 'movsi')
MODE = 'result'
COUNT = 50


def guest(family, number):
    """Five distinct instruction families, ten deterministic inputs each."""
    value = number * 7 + 3
    words = {0o1000: instruction(0o201, 1, address=value)}
    nested = []
    if family == 'xori':
        mask = (1 << number) - 1
        words[0o1001] = instruction(0o431, 1, address=mask)
        expected = value ^ mask
        op = '431'
    elif family == 'movni':
        words[0o1001] = instruction(0o211, 1, address=number)
        expected = (-number) & MASK
        op = '211'
    elif family == 'imuli':
        words[0o1001] = instruction(0o221, 1, address=number)
        expected = (value * number) & MASK
        op = '221'
    elif family == 'subm':
        words[0o1010] = value * 2
        words[0o1001] = instruction(0o276, 1, address=0o1010)
        words[0o1002] = instruction(0o200, 1, address=0o1010)
        words[0o1003] = 0o254200000000
        return (words, [0o1000, 0o1001, 0o1002, 0o1003],
                ['201', '276', '200', '254'], (-value) & MASK, nested, 0o1010)
    elif family == 'movsi':
        words[0o1001] = instruction(0o205, 1, address=number)
        expected = number << 18
        op = '205'
    else:
        raise ValueError(family)
    words[0o1002] = instruction(0o202, 1, address=0o1020)
    words[0o1003] = 0o254200000000
    return words, [0o1000, 0o1001, 0o1002, 0o1003], ['201', op, '202', '254'], expected, nested, 0o1020


if __name__ == "__main__":
    run_suite('batch-immediate-multiply-transfer', FAMILIES, guest, MODE, COUNT)
