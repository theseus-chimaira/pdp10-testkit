#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 signed branches instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('jumpl_negative', 'jumpge_zero', 'jumpg_positive', 'jumple_zero', 'jumpe_nonzero')
MODE = 'result'
COUNT = 50


def guest(family, number):
    """Five independent signed-branch predicates and PC paths."""
    value = number * 7 + 3
    if family == 'jumpl_negative':
        op, initial, taken = 0o321, (-value) & MASK, True
    elif family == 'jumpge_zero':
        op, initial, taken = 0o325, 0, True
    elif family == 'jumpg_positive':
        op, initial, taken = 0o327, value, True
    elif family == 'jumple_zero':
        op, initial, taken = 0o323, 0, True
    elif family == 'jumpe_nonzero':
        op, initial, taken = 0o322, value, False
    else:
        raise ValueError(family)
    # MOVE loads the full signed 36-bit value without truncating immediates.
    words = {
        0o1000: instruction(0o200, 1, address=0o1010),
        0o1001: instruction(op, 1, address=0o1003),
        0o1002: 0o254200000000 if taken else instruction(0o254, 0, address=0o1003),
        0o1003: instruction(0o202, 1, address=0o1020),
        0o1004: 0o254200000000,
        0o1010: initial,
    }
    if taken:
        pcs = [0o1000, 0o1001, 0o1003, 0o1004]
        ops = ['200', '%03o' % op, '202', '254']
    else:
        # Untaken JUMPE falls through the explicit JRST.
        pcs = [0o1000, 0o1001, 0o1002, 0o1003, 0o1004]
        ops = ['200', '%03o' % op, '254', '202', '254']
    return words, pcs, ops, initial, [], 0o1020


if __name__ == "__main__":
    run_suite('batch-signed-branches', FAMILIES, guest, MODE, COUNT)
