#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 memory inc dec instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('aoj', 'soj', 'aos', 'aose', 'aosn', 'aosl', 'sos', 'sose', 'sosn', 'sosl')
MODE = 'result'
COUNT = 100


def guest(family, number):
    """PDP-6 AOJ/SOJ and memory-increment AOS/SOS predicate paths."""
    signed = number - 6
    value = signed & MASK
    decrement = family.startswith(('soj', 'sos'))
    result = signed - 1 if decrement else signed + 1
    if family in ('aoj', 'soj'):
        opcode = 0o360 if decrement else 0o340
        words = {0o1000: instruction(0o200, 1, address=0o1010),
                 0o1001: instruction(opcode, 1, address=0o1003),
                 0o1002: instruction(0o254, 0, address=0o1003),
                 0o1003: instruction(0o202, 1, address=0o1020),
                 0o1004: 0o254200000000,
                 0o1010: value}
        pcs=[0o1000,0o1001,0o1002,0o1003,0o1004]
        ops=['200','%03o' % opcode,'254','202','254']
    else:
        opcode = {'aos': 0o350, 'aose': 0o352, 'aosn': 0o356,
                  'aosl': 0o351, 'sos': 0o370, 'sose': 0o372,
                  'sosn': 0o376, 'sosl': 0o371}[family]
        suffix = family[3:]
        skip = {'': False, 'e': result == 0, 'n': result != 0,
                'l': result < 0}[suffix]
        words = {0o1000: instruction(opcode, 0, address=0o1010),
                 0o1001: instruction(0o254, 0, address=0o1002),
                 0o1002: instruction(0o200, 1, address=0o1010),
                 0o1003: instruction(0o202, 1, address=0o1020),
                 0o1004: 0o254200000000,
                 0o1010: value}
        pcs=[0o1000] + ([] if skip else [0o1001]) + [0o1002,0o1003,0o1004]
        ops=['%03o' % opcode] + ([] if skip else ['254']) + ['200','202','254']
    return words, pcs, ops, result & MASK, [], 0o1020


if __name__ == "__main__":
    run_suite('batch-memory-inc-dec', FAMILIES, guest, MODE, COUNT)
