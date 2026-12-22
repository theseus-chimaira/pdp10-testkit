#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 nested xct aobjn instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('xct_movei', 'xct_nested', 'xct_memory', 'xct_jrst', 'aobjn_long')
MODE = 'result'
COUNT = 50


def guest(family, number):
    """XCT branches, nested execution and longer AOBJN loops."""
    value = number * 7 + 3
    nested = []
    if family in ('xct_movei', 'xct_nested', 'xct_memory'):
        words = {0o1000: instruction(0o256, 0, address=0o1010),
                 0o1001: instruction(0o202, 1, address=0o1020),
                 0o1002: 0o254200000000}
        if family == 'xct_movei':
            words[0o1010] = instruction(0o201, 1, address=value)
            nested = ['201']
        elif family == 'xct_nested':
            words[0o1010] = instruction(0o256, 0, address=0o1012)
            words[0o1012] = instruction(0o201, 1, address=value)
            nested = ['256', '201']
        else:
            words[0o1010] = instruction(0o200, 1, address=0o1014)
            words[0o1014] = value
            nested = ['200']
        pcs = [0o1000, 0o1001, 0o1002]
        ops = ['256', '202', '254']
        expected = value
    elif family == 'xct_jrst':
        words = {
            0o1000: instruction(0o256, 0, address=0o1010),
            0o1001: 0o254200000000,
            0o1003: instruction(0o201, 1, address=value),
            0o1004: instruction(0o202, 1, address=0o1020),
            0o1005: 0o254200000000,
            0o1010: instruction(0o254, 0, address=0o1003),
        }
        pcs = [0o1000, 0o1003, 0o1004, 0o1005]
        ops = ['256', '201', '202', '254']
        nested = ['254']
        expected = value
    elif family == 'aobjn_long':
        trip = number + 10
        words = {
            0o1000: instruction(0o200, 1, address=0o1010),
            0o1001: instruction(0o253, 1, address=0o1001),
            0o1002: instruction(0o202, 1, address=0o1020),
            0o1003: 0o254200000000,
            0o1010: (((1 << 18) - trip) << 18),
        }
        pcs = [0o1000] + [0o1001] * trip + [0o1002, 0o1003]
        ops = ['200'] + ['253'] * trip + ['202', '254']
        expected = trip
    else:
        raise ValueError(family)
    return words, pcs, ops, expected, nested, 0o1020


if __name__ == "__main__":
    run_suite('batch-nested-xct-aobjn', FAMILIES, guest, MODE, COUNT)
