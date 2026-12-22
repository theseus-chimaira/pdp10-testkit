#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 branch xct instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('jumpe_taken', 'jumpn_fall', 'aobjn_loop', 'xct_move', 'xct_nested')
MODE = 'branch'
COUNT = 50


def guest(family, number):
    value = number * 7 + 3
    words = {}
    nested = []
    if family == 'jumpe_taken':
        words[0o1000] = instruction(0o201, 1, address=0)
        words[0o1001] = instruction(0o322, 1, address=0o1003)
        words[0o1002] = 0o254200000000
        words[0o1003] = instruction(0o201, 1, address=value)
        pcs = [0o1000, 0o1001, 0o1003, 0o1004, 0o1005]
        ops = ['201', '322', '201', '202', '254']
    elif family == 'jumpn_fall':
        words[0o1000] = instruction(0o201, 1, address=0)
        words[0o1001] = instruction(0o326, 1, address=0o1005)
        words[0o1002] = instruction(0o201, 1, address=value)
        pcs = list(range(0o1000, 0o1005))
        ops = ['201', '326', '201', '202', '254']
    elif family == 'aobjn_loop':
        # LH=-number, RH=0; AOBJN increments both halves per iteration.
        words[0o1010] = ((1 << 18) - number) << 18
        words[0o1000] = instruction(0o200, 1, address=0o1010)
        words[0o1001] = instruction(0o253, 1, address=0o1001)
        pcs = [0o1000] + [0o1001] * number + [0o1002, 0o1003]
        ops = ['200'] + ['253'] * number + ['202', '254']
        value = number
    elif family == 'xct_move':
        words[0o1000] = instruction(0o256, 0, address=0o1010)
        words[0o1010] = instruction(0o201, 1, address=value)
        pcs = [0o1000, 0o1001, 0o1002]
        ops = ['256', '202', '254']
        nested = ['201']
    elif family == 'xct_nested':
        words[0o1000] = instruction(0o256, 0, address=0o1010)
        words[0o1010] = instruction(0o256, 0, address=0o1012)
        words[0o1012] = instruction(0o201, 1, address=value)
        pcs = [0o1000, 0o1001, 0o1002]
        ops = ['256', '202', '254']
        nested = ['256', '201']
    else:
        raise ValueError(family)
    if family == 'jumpe_taken':
        store = 0o1004
    elif family == 'jumpn_fall':
        store = 0o1003
    elif family == 'aobjn_loop':
        store = 0o1002
    else:
        store = 0o1001
    words[store] = instruction(0o202, 1, address=0o1020)
    words[store + 1] = 0o254200000000
    return words, pcs, ops, value, nested


if __name__ == "__main__":
    run_suite('batch-branch-xct', FAMILIES, guest, MODE, COUNT)
