#!/usr/bin/env python3
# sources-only: supported
"""AAP PDP-6 blt overlap instruction/timing regression (%d cases)."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from aap_batch_testlib import MASK, OPERANDS, instruction, run_suite

FAMILIES = tuple(('len%d' % d for d in range(1, 11)))
MODE = 'blt-overlap'
COUNT = 100


def guest(family, number):
    """BLT overlapping source/destination with architectural forward copy."""
    length = int(family[3:])
    offset = number - 6   # -5 .. +4, including identical and overlapping.
    source = 0o1200
    dest = source + offset
    state = {}
    for address in range(source - 6, source + length + 6):
        state[address] = ((address * 0o1234567) ^
                          (number * 0o7654321)) & MASK
    words = {
        0o1000: instruction(0o200, 1, address=0o1010),
        0o1001: instruction(0o251, 1, address=dest + length - 1),
        0o1002: 0o254200000000,
        0o1010: (source << 18) | dest,
    }
    words.update(state)
    # BLT copies in increasing address order, so forward overlap can
    # overwrite subsequent source words. Model each read at transfer time.
    for i in range(length):
        state[dest + i] = state[source + i]
    addresses = sorted(set(range(source, source + length)) |
                       set(range(dest, dest + length)))
    expected_map = {address: state[address] for address in addresses}
    output_address = dest + length - 1
    return words, [0o1000, 0o1001, 0o1002], ['200', '251', '254'], state[output_address], [], output_address, expected_map


if __name__ == "__main__":
    run_suite('batch-blt-overlap', FAMILIES, guest, MODE, COUNT)
