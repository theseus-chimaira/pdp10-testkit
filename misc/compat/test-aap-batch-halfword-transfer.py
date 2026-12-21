#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 halfword transfer instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('hll', 'hrl', 'hlr', 'hrr', 'hllz', 'hrlz', 'hlrz', 'hrrz', 'hllo', 'hrro')
MODE = 'result'
COUNT = 100


def guest(family, number):
    """Ten halfword transfer families using ten 36-bit boundary inputs."""
    value = OPERANDS[number - 1]
    memory = 0o123456701234
    half = (1 << 18) - 1
    lh = memory >> 18
    rh = memory & half
    aleft, aright = value >> 18, value & half
    forms = {
        'hll': (0o500, lh, aright),
        'hrl': (0o504, rh, aright),
        'hlr': (0o544, aleft, lh),
        'hrr': (0o540, aleft, rh),
        'hllz': (0o510, lh, 0),
        'hrlz': (0o514, rh, 0),
        'hlrz': (0o554, 0, lh),
        'hrrz': (0o550, 0, rh),
        'hllo': (0o520, lh, half),
        'hrro': (0o560, half, rh),
    }
    op, left, right = forms[family]
    expected = (left << 18) | right
    words = {
        0o1000: instruction(0o200, 1, address=0o1012),
        0o1001: instruction(op, 1, address=0o1010),
        0o1002: instruction(0o202, 1, address=0o1020),
        0o1003: 0o254200000000,
        0o1010: memory,
        0o1012: value,
    }
    return words, [0o1000, 0o1001, 0o1002, 0o1003], ['200', '%03o' % op, '202', '254'], expected, [], 0o1020


if __name__ == "__main__":
    run_suite('batch-halfword-transfer', FAMILIES, guest, MODE, COUNT)
