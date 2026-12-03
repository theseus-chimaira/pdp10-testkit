#!/usr/bin/env python3
"""Extract the independently checked ADD/SUB cost components.

Only the versioned operand probe's exact addressing configurations
are described. These are nominal logical ticks, not general hardware
bounds or a complete compiler price table.
"""
import argparse
import collections
import csv
from pathlib import Path
import sys


def derive(path):
    groups = collections.defaultdict(dict)
    seen = set()
    with path.open(encoding="ascii", newline="") as src:
        reader = csv.DictReader(src, delimiter="\t")
        if reader.fieldnames != ["form", "opcode_octal", "parameter",
                                 "control_transfer", "ticks"]:
            raise ValueError("unexpected operand sample schema")
        for row in reader:
            form, op = row["form"], row["opcode_octal"]
            key, af = divmod(int(row["parameter"]), 4)
            ticks = int(row["ticks"])
            identity = (form, op, key, af)
            if identity in seen or ticks <= 0 or row["control_transfer"] != "0":
                raise ValueError("invalid or duplicate sample")
            seen.add(identity)
            if form.startswith("carry-"):
                groups[form, op, af][key] = ticks
    if len(seen) != 16208:
        raise ValueError("incorrect operand probe sample count")
    names = ("direct", "unit-indexed", "core-indirect",
             "unit-indexed-core-indirect")
    expected = {(form, "%03o" % op, af)
                for op in range(0o270, 0o300)
                for form in (("carry-immediate",) if op % 4 == 1
                             else ("carry-ac", "carry-core"))
                for af in range(4)}
    if set(groups) != expected:
        raise ValueError("missing or unexpected ADD/SUB form")
    for (form, op, af), samples in sorted(groups.items()):
        if set(samples) != set(range(70)):
            raise ValueError("incomplete ADD/SUB sample group")
        base = samples[0]
        if samples[37] != base + 705:
            raise ValueError("full carry-chain verification failed")
        # A unit index applied to an 18-bit Y can generate up to
        # 18 carry stages. Other EA values are fixed in the fixture.
        ea_max = 345 if form == "carry-immediate" and af == 1 else 0
        if any(not base <= t <= base + 705 + ea_max
               for t in samples.values()):
            raise ValueError("sample outside nominal formula envelope")
        yield (op, form.removeprefix("carry-"), names[af], base,
               705, ea_max, base + 705 + ea_max)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", type=Path)
    args = parser.parse_args()
    try:
        rows = list(derive(args.samples))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, str(exc) + "\n")
    writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    writer.writerow(("opcode_octal", "operand", "addressing",
                     "base_ticks", "arithmetic_extra_max_ticks",
                     "ea_extra_max_ticks", "nominal_upper_ticks"))
    writer.writerows(rows)


if __name__ == "__main__":
    main()
