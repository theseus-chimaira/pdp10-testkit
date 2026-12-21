#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 word alu boundaries instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = ('move', 'movn', 'movm', 'setz', 'seto', 'add', 'sub', 'xor', 'and', 'ior')
MODE = 'result'
COUNT = 100


def guest(family, number):
    """Ten operations across ten distinct 36-bit operand boundaries."""
    value = OPERANDS[number - 1]
    memory = 0o123456701234
    opcodes = {
        'move': 0o200, 'movn': 0o210, 'movm': 0o214,
        'setz': 0o400, 'seto': 0o474,
        'add': 0o270, 'sub': 0o274, 'xor': 0o430,
        'and': 0o404, 'ior': 0o434,
    }
    op = opcodes[family]
    expected = {
        'move': memory, 'movn': (-memory) & MASK,
        'movm': abs(memory), 'setz': 0, 'seto': MASK,
        'add': (value + memory) & MASK,
        'sub': (value - memory) & MASK,
        'xor': value ^ memory,
        'and': value & memory, 'ior': value | memory,
    }[family]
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
    run_suite('batch-word-alu-boundaries', FAMILIES, guest, MODE, COUNT)
