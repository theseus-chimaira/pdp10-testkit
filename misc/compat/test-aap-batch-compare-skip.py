#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 compare skip instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('caie', 'cain', 'cail', 'caile', 'caige', 'caig', 'came', 'camn', 'caml', 'camle')
MODE = 'result'
COUNT = 100


def guest(family, number):
    """CAI/CAM comparisons with independently known skip destinations."""
    value = number * 7 + 3
    # Compare AC1 to the immediate field or a core word.
    # Each family deliberately selects a definite predicate outcome.
    forms = {
        'caie': (0o302, 1, False),  # equality predicate, not taken
        'cain': (0o306, 0, False),  # inequality predicate, not taken
        'cail': (0o301, 1, True),  # <
        'caile': (0o303, 0, True), # <=
        'caige': (0o305, 0, True), # >=
        'caig': (0o307, -1, True), # >
        'came': (0o312, 0, True), # equality predicate, taken
        'camn': (0o316, 1, True), # inequality predicate, taken
        'caml': (0o311, 1, True),  # <
        'camle': (0o313, -1, False), # <= false
    }
    op, delta, expected_skip = forms[family]
    other = value + delta
    is_cam = family.startswith('cam')
    words = {
        0o1000: instruction(0o201, 1, address=value),
        0o1001: instruction(op, 1, address=0o1010 if is_cam else other),
        0o1002: instruction(0o254, 0, address=0o1003),
        0o1003: instruction(0o202, 1, address=0o1020),
        0o1004: 0o254200000000,
        0o1010: other,
    }
    pcs = [0o1000, 0o1001] + ([] if expected_skip else [0o1002]) + [0o1003, 0o1004]
    ops = ['201', '%03o' % op] + ([] if expected_skip else ['254']) + ['202', '254']
    return words, pcs, ops, value, [], 0o1020


if __name__ == "__main__":
    run_suite('batch-compare-skip', FAMILIES, guest, MODE, COUNT)
