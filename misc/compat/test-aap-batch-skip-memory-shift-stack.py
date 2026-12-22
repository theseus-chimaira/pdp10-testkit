#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 skip memory shift stack instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('jumpn_taken', 'skipe_taken', 'addm', 'lsh', 'push')
MODE = 'result'
COUNT = 50


def guest(family, number):
    value = number * 7 + 3
    words = {}
    nested = []
    if family == 'jumpn_taken':
        words[0o1000] = instruction(0o201, 1, address=value)
        words[0o1001] = instruction(0o326, 1, address=0o1003)
        words[0o1002] = 0o254200000000
        pcs = [0o1000, 0o1001, 0o1003, 0o1004]
        ops = ['201', '326', '202', '254']
        store = 0o1003
        expected = value
    elif family == 'skipe_taken':
        words[0o1000] = instruction(0o201, 1, address=value)
        words[0o1001] = instruction(0o332, 0, address=0o1010)
        words[0o1002] = 0o254200000000
        words[0o1010] = 0
        pcs = [0o1000, 0o1001, 0o1003, 0o1004]
        ops = ['201', '332', '202', '254']
        store = 0o1003
        expected = value
    elif family == 'addm':
        words[0o1000] = instruction(0o201, 1, address=value)
        words[0o1001] = instruction(0o272, 1, address=0o1010)
        words[0o1010] = number
        pcs = [0o1000, 0o1001, 0o1002, 0o1003]
        ops = ['201', '272', '200', '254']
        words[0o1002] = instruction(0o200, 1, address=0o1010)
        store = None
        expected = value + number
    elif family == 'lsh':
        words[0o1000] = instruction(0o201, 1, address=value)
        words[0o1001] = instruction(0o242, 1, address=number)
        pcs = [0o1000, 0o1001, 0o1002, 0o1003]
        ops = ['201', '242', '202', '254']
        store = 0o1002
        expected = (value << number) & MASK
    elif family == 'push':
        # AC 2 holds stack pointer LH=-1 and RH=1030; PUSH increments
        # both halves before storing to 1031.
        words[0o1010] = (0o777777 << 18) | 0o1030
        words[0o1000] = instruction(0o200, 2, address=0o1010)
        words[0o1001] = instruction(0o201, 1, address=value)
        words[0o1002] = instruction(0o261, 2, address=1)
        words[0o1003] = instruction(0o200, 1, address=0o1031)
        pcs = [0o1000, 0o1001, 0o1002, 0o1003, 0o1004, 0o1005]
        ops = ['200', '201', '261', '200', '202', '254']
        store = 0o1004
        expected = value
    else:
        raise ValueError(family)
    if family == 'addm':
        # Read back ADDM destination directly through console.
        words[0o1003] = 0o254200000000
        return words, pcs, ops, expected, nested, 0o1010
    words[store] = instruction(0o202, 1, address=0o1020)
    words[store + 1] = 0o254200000000
    return words, pcs, ops, expected, nested, 0o1020


if __name__ == "__main__":
    run_suite('batch-skip-memory-shift-stack', FAMILIES, guest, MODE, COUNT)
