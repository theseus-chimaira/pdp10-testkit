#!/usr/bin/env python3
"""Compare Type 166 callee-save BLT and scalar instruction sequences.

Compose the established word, EA and transfer models. Model only a
noninterleaved core bank, fast ACs, nonwrapping stack slots, AC0 scratch,
AC17 index, and uninterrupted transfers. No fitted timing parameters.
"""
import argparse
import csv
import importlib.util
from collections import defaultdict
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    'word_price', Path(__file__).with_name('derive-pdp6-word-price-v1.py'))
word = importlib.util.module_from_spec(spec)
spec.loader.exec_module(word)
ea = word.ea_model
transfer = ea.transfer
MASK = transfer.HALF
BASES = (0o20, 0o77, 0o377, 0o1777, 0o7777, 0o37770)
OFFSETS = (0, 0o777777, 0o777771, 0o777400)
COUNTS = (0, 0o777700)
MANIFEST = word.ROOT / 'manifests/PDP6-CALLEE-BLT-PRICE-20261203-V1.tsv'


def direct(y):
    return [(y, None, False)]


def indexed(y, sp):
    return [(y & MASK, sp, False)]


def blt(src, dst, n, steps):
    """Use the transfer schedule with a full-width initial EA."""
    end, ticks, mem = ea.address_ticks(steps)
    assert end == dst + n - 1
    ticks = mem.read(ticks, 0) + 200
    for i in range(n):
        s, d = src + i, dst + i
        ticks = mem.read(ticks, s) + 300
        ticks = mem.write(ticks, d) + 300
        ticks += 365 + transfer.carry_extra(~d & transfer.WORD, end) + 200
        ticks += transfer.pair_increment_delay((s << 18) | d)
        if i + 1 < n:
            ticks += 300
    return ticks


def cases():
    key = 0
    for base in BASES:
        for offset in OFFSETS:
            for count in COUNTS:
                sp = (count << 18) | ((base - offset) & MASK)
                for start in range(8, 15):
                    for n in range(1, 16 - start):
                        for save in (False, True):
                            yield key, base, offset, sp, start, n, save
                            key += 1


def expected():
    for key, base, offset, sp, start, n, save in cases():
        src, dst = (start, base) if save else (base, start)
        movei = word.word_ticks(0o201, 0, 0, dst,
                                indexed(offset, sp) if save else direct(dst))
        hrli = word.word_ticks(0o505, 0, dst, src,
                               direct(src) if save else indexed(offset, sp))
        b = blt(src, dst, n, indexed(offset + n - 1, sp) if save
                else direct(dst + n - 1))
        prefix = 'save' if save else 'restore'
        rows = [('setup-movei', 0o201, key, movei),
                ('setup-hrli', 0o505, key, hrli),
                (prefix + '-blt', 0o251, key, b)]
        for i in range(n):
            op = 0o202 if save else 0o200
            ticks = word.word_ticks(op, start + i, 0, 0, indexed(offset + i, sp))
            rows.append((prefix + '-scalar', op, 8 * key + i, ticks))
        yield prefix, n, rows


def check(path):
    groups = defaultdict(list)
    wanted = {}
    for direction, n, rows in expected():
        b = sum(r[3] for r in rows[:3])
        scalar = sum(r[3] for r in rows[3:])
        groups[direction, n].append((b, scalar))
        for name, op, key, ticks in rows:
            assert (name, op, key) not in wanted
            wanted[name, op, key] = ticks
    total = len(wanted)
    with path.open(encoding='ascii', newline='') as f:
        reader = csv.DictReader(f, delimiter='\t')
        if reader.fieldnames != ['form', 'opcode_octal', 'parameter',
                                 'control_transfer', 'ticks']:
            raise ValueError('unexpected callee BLT sample schema')
        for r in reader:
            key = r['form'], int(r['opcode_octal'], 8), int(r['parameter'])
            predicted = wanted.pop(key, None)
            if predicted != int(r['ticks']) or r['control_transfer'] != '0':
                raise ValueError('%r: predicted %r, measured %s' %
                                 (key, predicted, r['ticks']))
    if wanted:
        raise ValueError('%d missing instruction samples' % len(wanted))
    # At equal code size (three words), even the lower BLT estimate
    # exceeds the upper scalar estimate. Setup has exactly one index
    # calculation: MOVEI + HRLI + 645. For saves, the first core
    # write accepts no earlier than 4950; successive writes are at
    # least 4700 apart. For restores, each read likewise occupies
    # the bank for 4700. Final tails follow the transfer schedule.
    setup_min = 3971 + 4451 + 645
    save_lower = setup_min + 4950 + 2 * 4700 + 700 + 300 + 365 + 200 + 65
    restore_lower = setup_min + 4950 + 2 * 4700 + 2700 + 300 + 420 + 300 + 365 + 200 + 65
    # Full 36-bit carry bound is 705; only the write request can
    # miss the initial bank release. Indexed MOVE overlaps the EA.
    save_upper = 3 * (5650 + max(0, 3150 + 1350 + 781 + 50 - 4950))
    restore_upper = 3 * 8471
    assert save_lower > save_upper and restore_lower > restore_upper
    for direction, lower, upper in (('save', save_lower, save_upper),
                                    ('restore', restore_lower, restore_upper)):
        assert all(b >= lower and s <= upper for b, s in groups[direction, 3])
        print('%s, three registers: BLT >= %d, scalar <= %d ticks' %
              (direction, lower, upper))
    print('direction words cases BLT_min BLT_max scalar_min scalar_max delta_min delta_max')
    for (direction, n), pairs in sorted(groups.items()):
        b, s = zip(*pairs)
        d = [x-y for x, y in pairs]
        print(direction, n, len(pairs), min(b), max(b), min(s), max(s), min(d), max(d))
    print('Exact instruction samples: %d; transfer alternatives: %d' %
          (total, sum(map(len, groups.values()))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', nargs='?', type=Path, default=MANIFEST)
    args = parser.parse_args()
    check(args.manifest)


if __name__ == '__main__':
    main()
