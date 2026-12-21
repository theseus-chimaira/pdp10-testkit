#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 memory alu instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('addm', 'subm', 'andm', 'iorm', 'xorm')
MODE = 'result'
COUNT = 50


def guest(family, number):
    """Five independently modeled memory-destination instructions."""
    value = number * 7 + 3
    memory = number * 11 + 5
    if family == 'addm':
        op, expected = 0o272, (value + memory) & MASK
    elif family == 'subm':
        op, expected = 0o276, (value - memory) & MASK
    elif family == 'andm':
        op, expected = 0o406, value & memory
    elif family == 'iorm':
        op, expected = 0o436, value | memory
    elif family == 'xorm':
        op, expected = 0o432, value ^ memory
    else:
        raise ValueError(family)
    words = {
        0o1000: instruction(0o201, 1, address=value),
        0o1001: instruction(op, 1, address=0o1010),
        0o1002: instruction(0o200, 1, address=0o1010),
        0o1003: 0o254200000000,
        0o1010: memory,
    }
    return words, [0o1000, 0o1001, 0o1002, 0o1003], ['201', '%03o' % op, '200', '254'], expected, [], 0o1010


if __name__ == "__main__":
    run_suite('batch-memory-alu', FAMILIES, guest, MODE, COUNT)
