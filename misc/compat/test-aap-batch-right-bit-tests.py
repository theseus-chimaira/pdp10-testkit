#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 right bit tests instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('trne', 'trnn', 'trna', 'trze', 'trzn', 'trza', 'trce', 'trcn', 'troe', 'tron')
MODE = 'bit-test'
COUNT = 100


def guest(family, number):
    """PDP-6 TR/TL bit-test and modification with both skip outcomes."""
    forms = {
        'trne': 0o602, 'trnn': 0o606,
        'trna': 0o604, 'trze': 0o622, 'trzn': 0o626,
        'trza': 0o624, 'trce': 0o642, 'trcn': 0o646,
        'troe': 0o662, 'tron': 0o666,
    }
    op = forms[family]
    mask = 1 << (number - 1)
    target_bit = (mask << 18) if family.startswith('tl') else mask
    # Deliberately alternate zero and nonzero test results.
    base = ((number * 0o7654321) << 10) & MASK
    initial = ((base | target_bit) if number % 2 else
               (base & ~target_bit)) & MASK
    matched = bool(initial & target_bit)
    condition_n = (op & 7) == 6
    skips = True if (op & 7) == 4 else (matched if condition_n else not matched)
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
    run_suite('batch-right-bit-tests', FAMILIES, guest, MODE, COUNT)
