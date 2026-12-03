#!/usr/bin/env python3
"""Static Type 166 stack/BLT timing for the Type 161C/162 fixture.

Model memory service and bank occupancy, not a per-instruction sample
table. Executive mode, core code, one private noninterleaved core bank,
fast ACs, no interrupts, and fixed direct/unit-index/core-indirect E
forms. No stack pointer wrap or pointer/index/code aliasing is implied.
"""
import argparse
import csv
from pathlib import Path

WORD = (1 << 36) - 1
HALF = (1 << 18) - 1
ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / "manifests/PDP6-PRICE-TRANSFER-20261203-V1.tsv"


def carry_extra(a, b):
    """Extra add time for the longest generated carry propagation."""
    run = longest = 0
    for bit in range(36):
        x, y = (a >> bit) & 1, (b >> bit) & 1
        run = 1 if x and y else run + 1 if x != y and run else 0
        longest = max(run, longest)
    return max(0, 20 * longest - 15)


def pair_increment_delay(partial):
    """Two simultaneous carry waves; the low wave can cross into LH."""
    wave = (1 << 18) | 1
    end, elapsed = 40, 0
    while wave:
        next_wave = (partial & wave & WORD) << 1
        partial ^= wave & WORD
        end = max(end, elapsed + 25)
        elapsed += 20
        wave = next_wave
    return end + 25


class Memory:
    """Only the core bank's next available instant needs to be retained."""

    def __init__(self):
        # IT0=0, instruction fetch requests at 200, accepts at 250.
        self.ready = 250 + 4700

    def read(self, ticks, addr):
        if addr < 16:
            return ticks + 380
        start = max(ticks + 50, self.ready)
        self.ready = start + 4700
        return start + 2700

    def write(self, ticks, addr):
        if addr < 16:
            return ticks + 420
        start = max(ticks + 50, self.ready)
        self.ready = start + 4700
        # The 2215-tick write tail after the 650-tick restart is
        # shorter than the ordinary 4700-tick bank occupancy.
        return start + 700

    def address(self, ea, form, pointer):
        # Core instruction fetch and initial address decoding complete.
        ticks = 3150
        if form & 1:
            y = ((pointer if form & 2 else ea) - 1) & HALF
            ticks = self.read(ticks, 5) + 265 + carry_extra(y, 1)
        if form & 2:
            ticks = self.read(ticks, pointer) + 200
        return ticks


def stack_ticks(op, sp, ea, form):
    """PUSH/PUSHJ/POP/POPJ with AC17 as the stack pointer."""
    mem = Memory()
    ticks = mem.read(mem.address(ea, form, 0o1260), 0o17)
    pushed = (sp + 0o1000001) & WORD
    if op in (0o260, 0o261):
        # Fetch the PUSH operand, or only compute E for PUSHJ.
        ticks = mem.read(ticks + 100, ea) + 200 if op == 0o261 else ticks + 300
        # ET3 arithmetic, ET4 through ET10, then the stack write.
        ticks += pair_increment_delay(sp) + 800
        ticks = mem.write(ticks, pushed & HALF)
    elif op in (0o262, 0o263):
        # Fetch the old stack top, complement/increment/complement.
        ticks = mem.read(ticks + 200, pushed & HALF) + 300
        ticks += 200 + pair_increment_delay(~pushed & WORD) + 800
        if op == 0o262:
            ticks = mem.write(ticks, ea)
    else:
        raise ValueError("unsupported stack opcode")
    # ST3/ST5: write back the stack pointer in fast memory.
    return mem.write(ticks + 100, 0o17)


def blt_ticks(src, dst, count, form):
    """Ordered forward copy, without interruption or address wrap."""
    if count < 1 or max(src, dst) + count > 0o40000:
        raise ValueError("BLT outside single-core fixture")
    mem = Memory()
    end = dst + count - 1
    ticks = mem.read(mem.address(end, form, 0o5000), 1) + 200
    for i in range(count):
        s, d = src + i, dst + i
        # FT4 through ET3; BLT T0 through T3.
        ticks = mem.read(ticks, s) + 300
        ticks = mem.write(ticks, d) + 300
        # Compare destination with E, then increment both halves.
        ticks += 365 + carry_extra(~d & WORD, end) + 200
        ticks += pair_increment_delay((s << 18) | d)
        if i + 1 < count:
            ticks += 300  # BLT T6 through FT4 (no additional AC read).
    return ticks


OLD_ENDS = (0o10, 0o1777, 0o2000, 0o3777, 0o4000)
OLD_COUNTS = (0o777740, 0o777770, 0o777000, 0o777400)
OLD_PAIRS = ((0o1200, 0o1600), (0o10, 0o1600), (0o1200, 0o10),
             (2, 0o10), (0o1200, 0o1201), (0o1201, 0o1200),
             (0o1770, 0o3770), (0o3770, 0o1770))
NEW_ENDS = (0o10, 0o11, 0o13, 0o14, 0o15, 0o17, 0o20, 0o37,
             0o77, 0o177, 0o377, 0o1777, 0o3777, 0o7777, 0o17777)
NEW_COUNTS = (0o777776, 0o777775, 0o777773, 0o777767, 0o777757,
              0o777377, 0o773777, 0o400000)
NEW_PAIRS = ((0o10, 0o1200), (0o1200, 2), (2, 0o10),
             (0o13, 0o3000), (0o3000, 0o13), (0o13, 0o14),
             (0o1200, 0o1200), (0o1200, 0o1201), (0o1201, 0o1200),
             (0o1600, 0o1777), (0o2000, 0o1777), (0o1770, 0o3770),
             (0o3770, 0o1770), (0o7677, 0o10777), (0o17770, 0o27770))
NEW_LENGTHS = (1, 2, 3, 4, 5, 7, 8, 9, 15, 16, 17, 31, 32, 33,
               63, 64, 65, 96, 100)


def expected(extended=False):
    ends, counts = (NEW_ENDS, NEW_COUNTS) if extended else (OLD_ENDS, OLD_COUNTS)
    for s, end in enumerate(ends):
        for k, count in enumerate(counts):
            sp = (count << 18) | end
            for form in range(4):
                key = 4 * (s * 8 + k) + form
                for op, name, ea in ((0o260, "pushj-form", 0o1100),
                                     (0o263, "popj-form", 0),
                                     (0o261, "push-ac", 3),
                                     (0o262, "pop-ac", 3),
                                     (0o261, "push-core", 0o1200),
                                     (0o262, "pop-core", 0o1200)):
                    yield (name, op, key), (int(op in (0o260, 0o263)),
                                            stack_ticks(op, sp, ea, form))
    for kind, (src, dst) in enumerate(NEW_PAIRS if extended else OLD_PAIRS):
        lengths = NEW_LENGTHS if extended else range(1, (4 if min(src, dst) < 16 else 48) + 1)
        for n in lengths:
            for form in range(4):
                # The BLT pointer is AC1, X is AC5.  Neither may be
                # overwritten by the fixture when used by the instruction.
                if form & 1 and (src <= 5 < src+n or dst <= 5 < dst+n):
                    continue
                key = 4 * (kind * (128 if extended else 64) + n) + form
                yield ("blt-transfer", 0o251, key), (0, blt_ticks(src, dst, n, form))


def check(path, extended=False):
    remaining = dict(expected(extended))
    count = len(remaining)
    with path.open(encoding="ascii", newline="") as src:
        reader = csv.DictReader(src, delimiter="\t")
        if reader.fieldnames != ["form", "opcode_octal", "parameter", "control_transfer", "ticks"]:
            raise ValueError("unexpected transfer sample schema")
        for row in reader:
            key = row["form"], int(row["opcode_octal"], 8), int(row["parameter"])
            measured = int(row["control_transfer"]), int(row["ticks"])
            predicted = remaining.pop(key, None)
            if predicted != measured:
                raise ValueError("%s: %r predicted %r, measured %r" %
                                 (path.name, key, predicted, measured))
    if remaining:
        raise ValueError("%s: %d missing keys" % (path.name, len(remaining)))
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extended", type=Path, help="independent extended probe TSV")
    args = parser.parse_args()
    print("Existing transfer rows: %d exact" % check(OLD))
    if args.extended:
        print("Extended transfer rows: %d exact" % check(args.extended, True))


if __name__ == "__main__":
    main()
