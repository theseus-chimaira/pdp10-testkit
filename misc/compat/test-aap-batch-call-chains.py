#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 call chains instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = tuple(('depth%d' % d for d in range(1, 11)))
MODE = 'result'
COUNT = 100


def guest(family, number):
    """PUSHJ/POPJ call chains with independently specified return PCs."""
    depth = int(family[5:])
    value = number * 7 + 3
    start = 0o1050
    words = {
        0o1000: instruction(0o200, 2, address=0o1010),
        0o1001: instruction(0o260, 2, address=start),
        0o1002: instruction(0o202, 1, address=0o1020),
        0o1003: 0o254200000000,
        0o1010: (0o777777 << 18) | 0o1100,
    }
    pcs = [0o1000, 0o1001]
    ops = ['200', '260']
    for index in range(depth):
        pc = start + 2 * index
        pcs.append(pc)
        if index < depth - 1:
            words[pc] = instruction(0o260, 2, address=pc + 2)
            ops.append('260')
        else:
            words[pc] = instruction(0o201, 1, address=value)
            ops.append('201')
        words[pc + 1] = instruction(0o263, 2)
    for index in reversed(range(depth)):
        pcs.append(start + 2 * index + 1)
        ops.append('263')
    pcs += [0o1002, 0o1003]
    ops += ['202', '254']
    return words, pcs, ops, value, [], 0o1020


if __name__ == "__main__":
    run_suite('batch-call-chains', FAMILIES, guest, MODE, COUNT)
