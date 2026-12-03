#!/usr/bin/env python3
"""Static Type 166 EA path and core occupancy for the ordinary fixture.

Each step consists of an 18-bit Y, an optional full 36-bit index
word and an indirect bit. The caller supplies pointer contents in
execution order. No memory data or measured timestamps are needed.
Only executive mode with a single private noninterleaved core bank
and Type 162 fast ACs is covered by this model.
"""
import argparse
import csv
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "transfer_price_v1", Path(__file__).with_name("derive-pdp6-transfer-price-v1.py"))
transfer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(transfer)
WORD, HALF = transfer.WORD, transfer.HALF
ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "manifests/PDP6-EA-PRICE-20261203-V1.tsv"


def address_ticks(steps):
    """Return (resolved E, FT0 time, memory state).

    A non-None index is an actual index AC read, even if its value
    is zero. The low 18 bits determine E, but carry propagation
    through all 36 bits determines arithmetic completion time.
    """
    mem = transfer.Memory()
    ticks = 3150
    for pos, (y, index, indirect) in enumerate(steps):
        if not 0 <= y <= HALF or (index is not None and not 0 <= index <= WORD):
            raise ValueError("invalid EA operand")
        if bool(indirect) != (pos + 1 < len(steps)):
            raise ValueError("incomplete or excess indirect path")
        ea = y
        if index is not None:
            # AT2/AT3: 380-tick AC read, 165-tick addition,
            # 100 ticks to AT4, and the complete carry delay.
            ticks += 645 + transfer.carry_extra(y, index)
            ea = (y + index) & HALF
        if indirect:
            if ea >= 0o40000:
                raise ValueError("indirect address outside installed bank")
            ticks = mem.read(ticks, ea) + 200
    if not steps:
        raise ValueError("empty EA path")
    return ea, ticks, mem


def instruction_ticks(op, steps):
    """Compose EA with the independently specified word/branch paths."""
    ea, ticks, mem = address_ticks(steps)
    if op in (0o200, 0o202) and ea >= 0o40000:
        raise ValueError("operand address outside installed bank")
    if op == 0o201:  # MOVEI: no operand fetch, register result.
        total = ticks + 821
    elif op == 0o200:  # MOVE: no destination fetch.
        total = mem.read(ticks, ea) + 821
    elif op == 0o202:  # MOVEM: AC read, execute, memory store.
        total = mem.write(ticks + 781, ea)
    elif op == 0o254:  # Plain JRST AC0.
        total = ticks + 1000
    else:
        raise ValueError("unsupported EA witness instruction")
    return ea, ticks, total


def random_words():
    state = 166
    while True:
        state ^= (state << 13) & ((1 << 64) - 1)
        state ^= state >> 7
        state ^= (state << 17) & ((1 << 64) - 1)
        yield state & WORD


def cases():
    rng = random_words()
    for n in range(165):
        if n <= 36:
            y = (1 << min(n, 18)) - 1
            index = 1 | (((1 << n) - 1) & (WORD ^ HALF))
        else:
            y, index = next(rng) & HALF, next(rng)
        yield "ea-direct", 0o201, n, [(y, index, False)], (y + index) & HALF
    for n in range(18):
        y = (1 << n) - 1
        yield "ea-direct", 0o201, 165 + n, [(y, None, False)], y
    indices = (0, 1, WORD, 0o400000000000, 0o777777000001,
               0o123456543210, 0o000000400000, 0o777777777776,
               0o000000777777, 0o525252525252)
    ops = (0o201, 0o200, 0o202, 0o254)
    for depth in range(7):
        for mask in range(1 << depth):
            for mode in range(3):
                for k in range(len(indices)):
                    for o, op in enumerate(ops):
                        for loc in range(1 if o == 3 else 2):
                            ea = 0o1100 if o == 3 else 0o1200 if loc else 3
                            targets = [0o2000 + 0o10*j if mask & (1 << j)
                                       else 0o10+j for j in range(depth)] + [ea]
                            steps = []
                            for j, target in enumerate(targets):
                                index = None if mode == 0 or (mode == 2 and not (j & 1)) \
                                    else indices[(k+j % 3) % len(indices)]
                                y = (target - (index or 0)) & HALF
                                steps.append((y, index, j < depth))
                            key = ((((depth*64+mask)*3+mode)*10+k)*4+o)*2+loc
                            yield "ea-chain", op, key, steps, ea


def expected():
    for kind, op, key, steps, ea in cases():
        resolved, stage, total = instruction_ticks(op, steps)
        if resolved != ea:
            raise ValueError("internal EA fixture mismatch")
        yield (kind, op, key), (int(op == 0o254), total)
        yield (kind + "-stage", op, key), (0, stage)


def check(path):
    remaining = dict(expected())
    count = len(remaining)
    with path.open(encoding="ascii", newline="") as src:
        reader = csv.DictReader(src, delimiter="\t")
        if reader.fieldnames != ["form", "opcode_octal", "parameter", "control_transfer", "ticks"]:
            raise ValueError("unexpected EA manifest schema")
        for row in reader:
            key = row["form"], int(row["opcode_octal"], 8), int(row["parameter"])
            actual = int(row["control_transfer"]), int(row["ticks"])
            predicted = remaining.pop(key, None)
            if actual != predicted:
                raise ValueError("%r: predicted %r, measured %r" % (key, predicted, actual))
    if remaining:
        raise ValueError("%d missing EA records" % len(remaining))
    return count // 2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path, nargs="?", default=MANIFEST)
    args = parser.parse_args()
    count = check(args.manifest)
    print("EA timing: %d instruction intervals and %d FT0 stages exact" % (count, count))


if __name__ == "__main__":
    main()
