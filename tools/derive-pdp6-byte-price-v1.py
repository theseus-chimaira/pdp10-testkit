#!/usr/bin/env python3
"""Derive and verify the fixed-address Type 166 byte timing components.

Only widths 1..36 and valid load/deposit positions are covered.
Incrementing forms admit initial P=0..36. Addresses and operand
contents are those of test-aap-price-byte-domain-v1.c. The endpoint
calibration is empirical; it is not a general memory-cycle proof.
"""
import argparse
import collections
import csv
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("opcode_octal", "pointer", "data", "outer", "inner",
          "rollover", "width_base_ticks", "overlap_floor_ticks")
SOURCE = ROOT / "manifests/PDP6-PRICE-BYTE-DOMAIN-20261203-V1.tsv"


def derive():
    groups = collections.defaultdict(dict)
    seen = set()
    with SOURCE.open(encoding="ascii", newline="") as src:
        for row in csv.DictReader(src, delimiter="\t"):
            op = int(row["opcode_octal"], 8)
            key = int(row["parameter"])
            if row["form"] != "byte-address" or op not in range(0o133, 0o140):
                raise ValueError("unexpected byte sample")
            if (op, key) in seen or int(row["control_transfer"]) != 0:
                raise ValueError("duplicate or nonordinary sample")
            seen.add((op, key))
            key, outer = divmod(key, 4)
            key, inner = divmod(key, 4)
            key, target = divmod(key, 2)
            key, pointer = divmod(key, 2)
            s, p = divmod(key, 64)
            inc = op in (0o133, 0o134, 0o136)
            if not 1 <= s <= 36 or not 0 <= p <= (36 if inc else 36-s):
                raise ValueError("invalid width/position")
            if op == 0o133 and (target or inner):
                raise ValueError("redundant IBP class")
            roll = int(inc and p < s)
            pos = 0 if op == 0o133 else 36-s if roll else p-s if inc else p
            group = (op, pointer, target, outer, inner, roll)
            ticks = int(row["ticks"])
            if ticks <= 0 or groups[group].get((s, pos), ticks) != ticks:
                raise ValueError("inconsistent path timing")
            groups[group][s, pos] = ticks

    # Enumerate the required exact sample keys, not just row counts.
    expected = set()
    for op in range(0o133, 0o140):
        inc = op in (0o133, 0o134, 0o136)
        for s in range(1, 37):
            for p in range((36 if inc else 36-s)+1):
                for ptr in range(2):
                    for target in range(1 if op == 0o133 else 2):
                        for outer in range(4):
                            for inner in range(1 if op == 0o133 else 4):
                                key = ((((s*64+p)*2+ptr)*2+target)*4+inner)*4+outer
                                expected.add((op, key))
    if seen != expected or len(groups) != 400:
        raise ValueError("incomplete byte domain")

    for group, values in sorted(groups.items()):
        op, pointer, target, outer, inner, roll = group
        if op == 0o133:
            a = b = values[1, 0]
        else:
            # Fit only the two endpoint widths. For rollover,
            # the postincrement position is necessarily 36-S.
            a = values[36, 0] - 75*35
            b = values[1, 35 if roll else 0] - (75*35 if roll else 0)
        for (s, pos), ticks in values.items():
            predicted = a if op == 0o133 else 75*pos + max(a+75*(s-1), b)
            if ticks != predicted:
                raise ValueError("byte timing mismatch: %r %r" % (group, (s, pos)))
        yield ("%03o" % op, "core" if pointer else "ac",
               "-" if op == 0o133 else "core" if target else "ac",
               outer, inner, roll, a, b)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", type=Path)
    args = parser.parse_args()
    import io
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter="\t", lineterminator="\n")
    writer.writerow(FIELDS)
    writer.writerows(derive())
    content = buf.getvalue()
    if args.check:
        if args.check.read_text(encoding="ascii") != content:
            parser.exit(1, "byte model differs from recorded components\n")
        print("PDP-6 byte model: PASS (266400 samples, 400 components)")
    else:
        sys.stdout.write(content)


if __name__ == "__main__":
    main()
