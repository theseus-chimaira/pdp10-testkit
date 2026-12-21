#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 skip predicates instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('skipe_zero', 'skipn_nonzero', 'skipl_negative', 'skipge_zero', 'skipg_zero')
MODE = 'result'
COUNT = 50


def guest(family, number):
    """Five SKIP predicates, with varied signed or unsigned operand."""
    value = number * 7 + 3
    if family == 'skipe_zero':
        op, operand, skip = 0o332, 0, True
    elif family == 'skipn_nonzero':
        op, operand, skip = 0o336, value, True
    elif family == 'skipl_negative':
        op, operand, skip = 0o331, (-value) & MASK, True
    elif family == 'skipge_zero':
        op, operand, skip = 0o335, 0, True
    elif family == 'skipg_zero':
        op, operand, skip = 0o337, 0, False
    else:
        raise ValueError(family)
    words = {
        0o1000: instruction(0o200, 1, address=0o1012),
        0o1001: instruction(op, 0, address=0o1010),
        0o1002: instruction(0o254, 0, address=0o1003),
        0o1003: instruction(0o202, 1, address=0o1020),
        0o1004: 0o254200000000,
        0o1010: operand,
        0o1012: value,
    }
    pcs = [0o1000, 0o1001] + ([] if skip else [0o1002]) + [0o1003, 0o1004]
    ops = ['200', '%03o' % op] + ([] if skip else ['254']) + ['202', '254']
    return words, pcs, ops, value, [], 0o1020


if __name__ == "__main__":
    run_suite('batch-skip-predicates', FAMILIES, guest, MODE, COUNT)
