#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 left bit tests instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('tlne', 'tlnn', 'tlna', 'tlze', 'tlzn', 'tlza', 'tlce', 'tlcn', 'tloe', 'tlon')
MODE = 'bit-test'
COUNT = 100


def guest(family, number):
    """PDP-6 TR/TL bit-test and modification with both skip outcomes."""
    # PDP-10 test-instruction low opcode bit selects TL (left half).
    # The earlier experimental 612/616 encodings were TD* forms,
    # not TLNE/TLNN: this was a test-encoding defect.
    forms = {
        'tlne': 0o603, 'tlnn': 0o607, 'tlna': 0o605,
        'tlze': 0o623, 'tlzn': 0o627, 'tlza': 0o625,
        'tlce': 0o643, 'tlcn': 0o647,
        'tloe': 0o663, 'tlon': 0o667,
    }
    op = forms[family]
    mask = 1 << (number - 1)
    target_bit = (mask << 18) if family.startswith('tl') else mask
    # Deliberately alternate zero and nonzero test results.
    base = ((number * 0o7654321) << 10) & MASK
    initial = ((base | target_bit) if number % 2 else
               (base & ~target_bit)) & MASK
    matched = bool(initial & target_bit)
    condition_n = (op & 7) == 7
    skips = True if (op & 7) == 5 else (matched if condition_n else not matched)
    if family[2] == 'z':
        expected = initial & ~target_bit
    elif family[2] == 'o':
        expected = initial | target_bit
    elif family[2] == 'c':
        expected = initial ^ target_bit
    else:
        expected = initial
    words = {
        0o1000: instruction(0o200, 1, address=0o1010),
        0o1001: instruction(op, 1, address=mask),
        0o1002: instruction(0o254, 0, address=0o1003),
        0o1003: instruction(0o202, 1, address=0o1020),
        0o1004: 0o254200000000,
        0o1010: initial,
    }
    pcs = [0o1000, 0o1001] + ([] if skips else [0o1002]) + [0o1003, 0o1004]
    ops = ['200','%03o' % op] + ([] if skips else ['254']) + ['202','254']
    return words, pcs, ops, expected, [], 0o1020, expected


if __name__ == "__main__":
    run_suite('batch-left-bit-tests', FAMILIES, guest, MODE, COUNT)
