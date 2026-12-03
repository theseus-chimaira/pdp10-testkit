#!/usr/bin/env python3
"""Static Type 166 ordinary integer word instruction timing.

Compose the previously validated EA and memory model with the
instruction's fetch, arithmetic, and destination paths. No measured
timings are used as model inputs. Scope: the executive-mode single
bank, fast-AC fixture; no interrupts or operand/address aliases.
"""
import argparse
import csv
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "ea_price_v1", Path(__file__).with_name("derive-pdp6-ea-price-v1.py"))
ea_model = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ea_model)
WORD, HALF = ea_model.WORD, ea_model.HALF
SIGN = 1 << 35
carry_extra = ea_model.transfer.carry_extra
ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "manifests/PDP6-WORD-PRICE-20261203-V1.tsv"


def increment_ticks(value):
    """Single carry input through trailing one bits, including wrap."""
    n = 0
    while value & 1:
        n += 1
        value >>= 1
    return max(65, 50 + 20 * n)


def negation_ticks(value):
    return 100 + increment_ticks(~value & WORD)


def word_ticks(op, ac, a, b, steps):
    """Return nominal IT0 interval for one ordinary word instruction.

    a and b are the initial AC and E operand words. For immediates,
    b is the resolved E, not an independently supplied word.
    """
    if not 0 <= ac < 16 or not 0 <= a <= WORD or not 0 <= b <= WORD:
        raise ValueError("invalid word operand or AC")
    addr, t, mem = ea_model.address_ticks(steps)
    mode = op & 3
    extra = 0
    fetch_ac = fetch_e = rmw = store_e = False
    store_ac = True
    execute = 301
    if 0o200 <= op <= 0o217:
        fetch_ac = mode == 2
        fetch_e = mode in (0, 3)
        rmw = mode == 3
        store_e = mode == 2
        store_ac = mode != 2 and (mode != 3 or ac != 0)
        operand = a if mode == 2 else addr if mode == 1 else b
        if op & 0o10 and (not op & 4 or operand & SIGN):
            extra = negation_ticks(operand)
    elif op == 0o250:
        fetch_ac = fetch_e = rmw = True
    elif 0o270 <= op <= 0o277 or 0o400 <= op <= 0o577:
        # Halfword self forms use the memory word for both operands.
        fetch_ac = not (0o500 <= op <= 0o577 and mode == 3)
        fetch_e = mode != 1
        rmw = mode >= 2
        store_ac = mode != 2 and not (0o500 <= op <= 0o577 and mode == 3 and ac == 0)
        if op < 0o300:
            operand = addr if mode == 1 else b
            sub = bool(op & 4)
            extra = (365 if sub else 165) + carry_extra(~a & WORD if sub else a, operand)
    elif 0o300 <= op <= 0o317:
        fetch_ac = True
        fetch_e = bool(op & 0o10)
        store_ac = False
        execute = 1000
        extra = 365 + carry_extra(~a & WORD, b if fetch_e else addr)
    elif 0o330 <= op <= 0o377 and op & 0o10:
        fetch_e = rmw = True
        store_ac = ac != 0
        execute = 1000
        if op >= 0o370:
            extra = 200 + increment_ticks(~b & WORD)
        elif op >= 0o350:
            extra = increment_ticks(b)
    elif 0o600 <= op <= 0o677:
        fetch_ac = True
        fetch_e = bool(op & 0o10)
        store_ac = bool(op & 0o60)
        execute = 1000
    else:
        raise ValueError("unsupported word opcode %03o" % op)

    if (fetch_e or store_e) and addr >= 0o40000:
        raise ValueError("operand outside installed bank")
    if fetch_ac:
        t = mem.read(t, ac) + 100
    if fetch_e:
        t = mem.read(t, addr)
    t += execute + extra
    if rmw:
        # ST2 uses the second call of the existing read/write cycle,
        # rather than making a new memory request and waiting again.
        t += 265
    if store_e:
        t = mem.write(t, addr)
    if store_ac:
        t = mem.write(t + 100, ac)
    return t


def fixed_steps(addr, form):
    target = 0o1260 if form & 2 else addr
    result = [((target - bool(form & 1)) & HALF,
               1 if form & 1 else None, bool(form & 2))]
    if form & 2:
        result.append((addr, None, False))
    return result


def old_cases():
    """Reconstruct operand values in existing independent result probes."""
    for row in csv.DictReader((ROOT / "manifests/PDP6-PRICE-WORD-ADDRESS-20261203-V1.tsv").open(), delimiter="\t"):
        op = int(row['opcode_octal'], 8)
        k, form = divmod(int(row['parameter']), 4)
        name = row['form']
        ac = 1
        addr = 0o1200 if name.endswith('core') else 3
        if name.startswith(('move-', 'exch-')):
            p = (0, 1, WORD, SIGN+1, 0o123456654321, 0o765432123456)
            a, b = p[k], p[(k+3)%6]
            if name.endswith('immediate'):
                addr = b & HALF
        elif name.startswith(('cai', 'cam')):
            a, b = (k-2)&WORD, 0
            if name == 'cai':
                addr = 0
        elif name.startswith(('skip-', 'aos-', 'sos-')):
            k, ac = divmod(k, 2)
            a, b = 7, (k-2)&WORD
        else:
            continue
        yield row, word_ticks(op, ac, a, b, fixed_steps(addr, form))

    for row in csv.DictReader((ROOT / "manifests/PDP6-PRICE-LOGIC-ADDRESS-20261203-V1.tsv").open(), delimiter="\t"):
        op = int(row['opcode_octal'], 8)
        k, form = divmod(int(row['parameter']), 4)
        name = row['form']
        addr = 0o1200 if name.endswith('core') else 3
        if name.startswith('test-'):
            a = (0, WORD, SIGN, 0o525252123456)[k]
            b = 0o123456654321
            if name.endswith('immediate'):
                addr = 0o123456
        else:
            p = (0, WORD, SIGN, 0o525252123456, 0o314712765432)
            a, b = p[k], p[(k+3)%5]
            if name.endswith('immediate'):
                addr = b & HALF
        yield row, word_ticks(op, 1, a, b, fixed_steps(addr, form))

    # Recreate the original carry probe's exact loop ordering and
    # PRNG sequence. This is separate from the extended word matrix.
    rng = ea_model.random_words()
    expected = {}
    for sub in range(2):
        for mode in range(4):
            for loc in range(1 if mode == 1 else 2):
                for k in range(70):
                    if k <= 37:
                        a = SIGN if k == 36 else WORD if k == 37 else (1 << k)-1
                        if sub:
                            a = WORD ^ a
                        b = 1
                    else:
                        a, b = next(rng), next(rng)
                    if mode == 1:
                        b &= HALF
                    addr = b if mode == 1 else 0o1200 if loc else 3
                    name = 'carry-immediate' if mode == 1 else 'carry-core' if loc else 'carry-ac'
                    op = 0o270 + sub*4 + mode
                    for form in range(4):
                        expected[name, op, k*4+form] = word_ticks(op, 1, a, b, fixed_steps(addr, form))
    with (ROOT / 'manifests/PDP6-PRICE-OPERANDS-20261203-V1.tsv').open() as src:
        for row in csv.DictReader(src, delimiter='\t'):
            if not row['form'].startswith('carry-'):
                continue
            key = row['form'], int(row['opcode_octal'],8), int(row['parameter'])
            yield row, expected.pop(key)
    if expected:
        raise ValueError('missing original ADD/SUB samples')


def check_old():
    seen = set()
    for row, predicted in old_cases():
        actual = int(row['ticks'])
        key = row['form'], row['opcode_octal'], row['parameter']
        if actual != predicted or key in seen:
            raise ValueError("old %r predicted %d" % (row, predicted))
        seen.add(key)
    if len(seen) != 13056:
        raise ValueError("incomplete original word evidence")
    return len(seen)


def signed(a):
    return a - (1 << 36) if a & SIGN else a


def condition(c, a):
    return (False, a < 0, a == 0, a <= 0, True, a >= 0, a != 0, a > 0)[c]


def operand_pair(k):
    # Carry lengths 0..36, both polarities, and deterministic dense
    # patterns. The first pair member is the initial accumulator.
    if k < 37:
        return (1 << k) - 1, 1
    if k < 74:
        return WORD ^ ((1 << (k-37)) - 1), 1
    if k < 111:
        return 0, 1 << (k-74) if k < 110 else 0
    if k < 148:
        return 0, WORD ^ ((1 << (k-111)) - 1)
    return ((k * 0o12345676543) & WORD,
            ((k ^ 0o525) * 0o76543212345) & WORD)


def general_steps(addr, path, k):
    # Finite paths with two independent full-width index words.
    # The first index can propagate through all 36 bits. Neither
    # index register aliases an operand or indirect pointer.
    x = (0, 1, WORD, SIGN, 0o777777000001,
         0o123456543210, 0o525252525252, 0o000000777777)[k % 8]
    z = (WORD ^ x) & WORD
    if path == 0:
        return [(addr, None, False)]
    if path == 1:
        return [((addr-x)&HALF, x, False)]
    if path == 2:
        return [(0o10, None, True), ((addr-z)&HALF, z, False)]
    if path == 3:
        return [((0o2000-x)&HALF, x, True), (addr, None, False)]
    if path == 4:
        return [(0o2000, None, True), ((0o10-z)&HALF, z, True),
                ((addr-x)&HALF, x, False)]
    if path == 5:
        return [((0o10-x)&HALF, x, True), (0o2000, None, True),
                ((addr-z)&HALF, z, False)]
    raise ValueError("unsupported path")


def extended_cases():
    ops = list(range(0o200,0o220)) + [0o250] + list(range(0o270,0o320))
    ops += [op for op in range(0o330,0o400) if op & 0o10]
    ops += list(range(0o400,0o700))
    for op in ops:
        immediate = ((0o200 <= op <= 0o217 or 0o270 <= op <= 0o277 or
                      0o400 <= op <= 0o577) and op & 3 == 1 or
                     0o300 <= op <= 0o307 or 0o600 <= op <= 0o677 and not op & 8)
        optional_ac = (0o200 <= op <= 0o217 or 0o500 <= op <= 0o577) and op & 3 == 3 or 0o330 <= op <= 0o377
        # Full carry sweeps for arithmetic, negation, comparison and
        # increment/decrement. Other instructions need fewer inputs.
        dependent = 0o210 <= op <= 0o217 or 0o270 <= op <= 0o317 or 0o350 <= op <= 0o377
        representative = (0, 1, 35, 36, 37, 73, 110, 147, 151, 159)
        ks = range(160) if dependent else representative
        for k in ks:
            a, b = operand_pair(k)
            if 0o350 <= op <= 0o377 and k < 74:
                b = a
            # Negate all trailing-zero patterns as AC or E source.
            if 0o210 <= op <= 0o217:
                if op & 3 == 2:
                    a = b
                if k < 37:
                    b = (1 << k) & WORD
                    a = b
                elif k < 74:
                    b = (-(1 << (k-37))) & WORD
                    a = b
            for loc in range(1 if immediate else 2):
                addr = b & HALF if immediate else 0o1200 if loc else 3
                for ac in ((0,1) if optional_ac else (1,)):
                    for path in range(6):
                        if k not in representative and path != k % 6:
                            continue
                        steps = general_steps(addr, path, k)
                        if 0o300 <= op <= 0o317:
                            cond = condition(op & 7, signed(a)-signed(addr if immediate else b))
                        elif 0o330 <= op <= 0o377:
                            delta = 1 if op < 0o360 and op >= 0o350 else -1 if op >= 0o370 else 0
                            cond = condition(op & 7, signed((b+delta)&WORD))
                        elif 0o600 <= op <= 0o677:
                            mask = addr if immediate else b
                            if op & 1:
                                mask = ((mask & HALF) << 18) | (mask >> 18)
                            cond = (False, not a & mask, True, bool(a & mask))[(op >> 1)&3]
                        else:
                            cond = False
                        key = (((k*2+loc)*2+ac)*6+path)
                        yield ("word-general", op, key), (int(cond), word_ticks(op, ac, a, b, steps))


def check_extended(path):
    expected = dict(extended_cases())
    count = len(expected)
    with path.open(encoding="ascii", newline="") as src:
        reader = csv.DictReader(src, delimiter="\t")
        if reader.fieldnames != ["form", "opcode_octal", "parameter", "control_transfer", "ticks"]:
            raise ValueError("unexpected word price manifest schema")
        for row in reader:
            key = row['form'], int(row['opcode_octal'],8), int(row['parameter'])
            observed = int(row['control_transfer']), int(row['ticks'])
            predicted = expected.pop(key, None)
            if observed != predicted:
                raise ValueError("%r: predicted %r, measured %r" % (key,predicted,observed))
    if expected:
        raise ValueError("%d missing word cases" % len(expected))
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extended", type=Path, default=MANIFEST)
    args = parser.parse_args()
    print("Existing ordinary word rows: %d exact" % check_old())
    print("Extended ordinary word rows: %d exact" % check_extended(args.extended))


if __name__ == "__main__":
    main()
