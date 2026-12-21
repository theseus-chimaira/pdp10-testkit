#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 basic addressing instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('direct', 'indexed', 'indirect', 'nested', 'arithmetic')
MODE = 'sequential'
COUNT = 50


def guest(family, number):
    value = number * 7 + 3
    words = {}
    if family == 'direct':
        words[0o1000] = instruction(0o200, 1, address=0o1010)
        words[0o1010] = value
        opcodes = ['200', '202', '254']
        expected = value
    elif family == 'indexed':
        words[0o1000] = instruction(0o201, 2, address=2)
        words[0o1001] = instruction(0o200, 1, index=2, address=0o1010)
        words[0o1012] = value
        opcodes = ['201', '200', '202', '254']
        expected = value
    elif family == 'indirect':
        words[0o1000] = instruction(0o200, 1, indirect=1, address=0o1010)
        words[0o1010] = 0o1012
        words[0o1012] = value
        opcodes = ['200', '202', '254']
        expected = value
    elif family == 'nested':
        words[0o1000] = instruction(0o200, 1, indirect=1, address=0o1010)
        words[0o1010] = (1 << 22) | 0o1014
        words[0o1014] = 0o1016
        words[0o1016] = value
        opcodes = ['200', '202', '254']
        expected = value
    elif family == 'arithmetic':
        words[0o1000] = instruction(0o201, 1, address=value)
        words[0o1001] = instruction(0o271, 1, address=number)
        opcodes = ['201', '271', '202', '254']
        expected = (value + number) & MASK
    else:
        raise ValueError(family)
    address = 0o1000 + len(opcodes) - 2
    words[address] = instruction(0o202, 1, address=0o1020)
    words[address + 1] = 0o254200000000
    return words, opcodes, expected


if __name__ == "__main__":
    run_suite('batch-basic-addressing', FAMILIES, guest, MODE, COUNT)
