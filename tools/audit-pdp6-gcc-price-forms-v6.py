#!/usr/bin/env python3
"""Extend PDP-6 fixed-domain validation to floating ADD/SUB.

Rebuild the standalone reference without emulator code and verify
the complete expected manifest. The separate enabled regression
checks the predictions and architectural results against AAP.
The audit remains fail-closed for source coverage and deployment.
"""
import argparse
import csv
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


v5 = load("price_audit_v5", "audit-pdp6-gcc-price-forms-v5.py")
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "misc/compat/test-aap-price-fpadd-v1.c"
MANIFEST = ROOT / "manifests/PDP6-FPADD-PRICE-20261203-V1.tsv"
HEADERS = ("pdp6-fp-addsub-price-v1.h", "pdp6-fp-price-v1.h",
           "pdp6-divide-price-v1.h")


def check_fpadd(path):
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pdp6-fpadd-audit-v6.", dir=tmp) as work:
        exe = Path(work) / "predict-v1"
        subprocess.run(["cc", "-std=c99", "-O2", "-DFPADD_PREDICT_ONLY",
                        str(SRC), "-o", str(exe)], check=True)
        predicted = subprocess.check_output([str(exe)])
    if path.read_bytes() != predicted:
        raise ValueError("floating ADD/SUB manifest differs from standalone prediction")
    seen = set()
    ops = set()
    with io.StringIO(predicted.decode("ascii")) as src:
        reader = csv.DictReader(src, delimiter="\t")
        for row in reader:
            key = row["form"], row["opcode_octal"], row["parameter"]
            if key in seen or int(row["ticks"]) <= 0 or row["control_transfer"] != "0":
                raise ValueError("invalid or duplicate floating ADD/SUB key")
            seen.add(key)
            ops.add(int(row["opcode_octal"], 8))
    if len(seen) != 85536 or ops != {op for op in range(0o140, 0o160) if op & 3 != 1}:
        raise ValueError("incomplete floating ADD/SUB matrix")
    return len(seen), sorted("%03o" % op for op in ops)


def audit(inventory, root, review_path=None):
    result = v5.audit(inventory, root, review_path)
    count, ops = check_fpadd(MANIFEST)
    digest = v5.v4.v3.v2.v1.digest
    result.update(schema="pdp6-gcc-price-form-audit-v6",
                  fpadd_formula_intervals=count,
                  fpadd_formula_opcodes=ops,
                  fpadd_manifest_sha256=digest(MANIFEST),
                  fpadd_model_sha256={p.name: digest(p) for p in
                                     [SRC] + [SRC.with_name(h) for h in HEADERS]},
                  fpadd_scope="Normalized nonzero inputs, nonexceptional exponents, "
                  "rounded/unrounded FAD/FSB register, memory and both-result variants. "
                  "Exponent separations 0..254, carry and near cancellation cases, "
                  "fast/core operands and four fixed outer EA paths. "
                  "Historical normalization, not IEEE rounding. "
                  "No exceptional operand, immediate/long form or flag coverage claim.")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("--git-root", type=Path, default=Path.home() / "git")
    parser.add_argument("--json", type=Path, required=True)
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()
    try:
        result = audit(json.loads(args.inventory.read_text(encoding="ascii")), args.git_root)
        with args.json.open("x", encoding="ascii") as out:
            json.dump(result, out, sort_keys=True, indent=2)
            out.write("\n")
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        parser.exit(2, str(exc) + "\n")
    print("Ordinary fixed forms: %d/%d sampled" %
          (result["ordinary_sampled"], result["ordinary_form_count"]))
    print("Special mnemonic cases: %d formula-validated, %d sample-only" %
          (result["special_formula_count"], result["special_sample_only_count"]))
    print("Word formula rows: %d existing + %d extended" %
          (result["word_formula_original_rows"], result["word_formula_extended_rows"]))
    print("Floating ADD/SUB formula intervals: %d; %d opcodes" %
          (result["fpadd_formula_intervals"], len(result["fpadd_formula_opcodes"])))
    print("Deployment gate: NOT READY")
    return 0 if args.report_only else 1


if __name__ == "__main__":
    sys.exit(main())
