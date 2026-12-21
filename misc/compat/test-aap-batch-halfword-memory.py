#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 halfword memory instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('hllm', 'hrlm', 'hlrm', 'hrrm', 'hllzm', 'hrlzm', 'hlrzm', 'hrrzm', 'hllom', 'hrrom')
MODE = 'result'
COUNT = 100


def guest(family, number):
    """Ten halfword memory-destination forms, ten 36-bit AC patterns."""
    value = OPERANDS[number - 1]
    memory = 0o123456701234
    half = (1 << 18) - 1
    lh = value >> 18
    rh = value & half
    ml = memory >> 18
    mr = memory & half
    forms = {
        'hllm': (0o502, lh, mr),
        'hrlm': (0o506, rh, mr),
        'hlrm': (0o546, ml, lh),
        'hrrm': (0o542, ml, rh),
        'hllzm': (0o512, lh, 0),
        'hrlzm': (0o516, rh, 0),
        'hlrzm': (0o556, 0, lh),
        'hrrzm': (0o552, 0, rh),
        'hllom': (0o522, lh, half),
        'hrrom': (0o562, half, rh),
    }
    op, left, right = forms[family]
    expected = ((left & half) << 18) | (right & half)
    words = {
        0o1000: instruction(0o200, 1, address=0o1012),
        0o1001: instruction(op, 1, address=0o1010),
        0o1002: 0o254200000000,
        0o1010: memory,
        0o1012: value,
    }
    return words, [0o1000, 0o1001, 0o1002], ['200', '%03o' % op, '254'], expected, [], 0o1010


if __name__ == "__main__":
    run_suite('batch-halfword-memory', FAMILIES, guest, MODE, COUNT)
