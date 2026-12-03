#!/usr/bin/env python3
"""Audit observed compiler timing coverage; never infer static prices.

Each argument is a completed run-tests.sh result directory. Use one
model identity per processor. A missing, unsuccessful or incomplete
semantic cell fails the gate; opcode evidence is not form coverage.
"""

import argparse
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import sys


def load_analyzer(path):
    loader = importlib.machinery.SourceFileLoader("p10perf_coverage", str(path))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def audit(roots, analyzer):
    cpus = {}
    errors = []
    seen = set()
    for root in roots:
        cells = sorted((root / "cells").glob("*/status"))
        try:
            summary = dict(line.split("=", 1) for line in
                           (root / "summary.txt").read_text().splitlines() if "=" in line)
            selected = int(summary["selected_cells"])
            if selected <= 0 or len(cells) != selected:
                raise ValueError("selected/checkpoint count mismatch")
        except (OSError, KeyError, ValueError) as exc:
            errors.append(str(root) + ": " + str(exc))
        for status in cells:
            fields = dict(line.split("=", 1) for line in
                          status.read_text().splitlines() if "=" in line and
                          not line.startswith("#"))
            try:
                cpu = fields["machine"]
                key = (cpu, fields["profile"], fields["test"])
                if key in seen:
                    raise ValueError("duplicate cell")
                seen.add(key)
                if fields["kind"] != "semantic" or fields["status"] != "pass":
                    raise ValueError("not a passed semantic cell")
                files = list((status.parent / "run").glob("*.report.txt"))
                if len(files) != 1:
                    raise ValueError("expected exactly one guest report")
                p = analyzer.read_report(files[0])
                schema = p["schema"]
                prefixes = {"pdp6": "p10perf-aap-", "ka10": "p10perf-ka10-",
                            "ki10": "p10perf-ki10-", "ks10": "p10perf-ks10-rtl-"}
                if not schema.startswith(prefixes[cpu]):
                    raise ValueError("wrong processor profile schema")
                row = cpus.setdefault(cpu, {"model": p["model"], "schema": schema,
                    "cells": 0, "complete_cells": 0, "intervals": 0,
                    "unpriced": 0, "opcodes": {}})
                if row["model"] != p["model"] or row["schema"] != schema:
                    raise ValueError("mixed processor timing models")
                row["cells"] += 1
                row["intervals"] += p["intervals"]
                complete = p.get("complete", True)
                row["complete_cells"] += int(complete)
                if not complete:
                    errors.append(str(status) + ": incomplete timing profile")
                for op, r in p["opcodes"].items():
                    n = r.get("intervals", r.get("count"))
                    priced = r.get("priced_intervals", n)
                    if n is None or not 0 <= priced <= n:
                        raise ValueError("invalid opcode accounting")
                    bucket = row["opcodes"].setdefault(op, {"observed": 0,
                        "priced": 0, "unpriced": 0})
                    bucket["observed"] += n
                    bucket["priced"] += priced
                    bucket["unpriced"] += n-priced
                    row["unpriced"] += n-priced
            except (OSError, ValueError, KeyError, TypeError) as exc:
                errors.append(str(status) + ": " + str(exc))
    return {"schema": "p10perf-observed-coverage-v1", "processors": cpus,
            "errors": errors, "source_complete": False,
            "scope": "observed execution only; not compiler form inventory or static prices"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roots", nargs="+", type=Path)
    parser.add_argument("--analyzer", type=Path, default=Path(os.environ["PDP10_PREFIX"])/"bin/p10perf")
    parser.add_argument("--json", type=Path, help="write a machine-readable evidence report")
    args = parser.parse_args()
    result = audit(args.roots, load_analyzer(args.analyzer))
    for cpu, row in sorted(result["processors"].items()):
        print("%s: %d/%d complete, %d intervals, %d unpriced, %d opcodes" %
              (cpu, row["complete_cells"], row["cells"], row["intervals"],
               row["unpriced"], len(row["opcodes"])))
    if args.json:
        with args.json.open("x", encoding="ascii") as out:
            json.dump(result, out, sort_keys=True, indent=2)
            out.write("\n")
    for error in result["errors"]:
        print(error, file=sys.stderr)
    return int(bool(result["errors"]) or not result["processors"] or
               any(row["unpriced"] for row in result["processors"].values()))


if __name__ == "__main__":
    raise SystemExit(main())
