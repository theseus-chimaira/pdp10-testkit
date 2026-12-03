#!/usr/bin/env python3
"""Extend PDP-6 fixed-domain validation to ordinary word instructions.

No general source reachability, physical hardware calibration, or
GCC cost consumer coverage is implied by these host references.
"""
import argparse
import importlib.util
import json
from pathlib import Path
import sys


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


v4 = load("price_audit_v4", "audit-pdp6-gcc-price-forms-v4.py")
word = load("word_price_v1", "derive-pdp6-word-price-v1.py")


def audit(inventory, root, review_path=None):
    result = v4.audit(inventory, root, review_path)
    original = word.check_old()
    extended = word.check_extended(word.MANIFEST)
    ops = sorted({key[1] for key, _ in word.extended_cases()})
    digest = v4.v3.v2.v1.digest
    result.update(schema="pdp6-gcc-price-form-audit-v5",
                  word_formula_original_rows=original,
                  word_formula_extended_rows=extended,
                  word_formula_opcodes=["%03o" % op for op in ops],
                  word_manifest_sha256=digest(word.MANIFEST),
                  word_model_sha256=digest(Path(word.__file__)),
                  word_scope="Executive mode, single private Type 161C bank, Type 162 fast ACs. "
                  "MOVE/MOVS/MOVN/MOVM, EXCH, ADD/SUB, CAI/CAM, SKIP/AOS/SOS, "
                  "Boolean, halfword and bit-test encodings. Carry sweeps, fast/core "
                  "operands and six EA paths including mixed indirect chains. "
                  "No general aliasing, arithmetic flag validation or other memory systems.")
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
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, str(exc) + "\n")
    print("Ordinary fixed forms: %d/%d sampled" %
          (result["ordinary_sampled"], result["ordinary_form_count"]))
    print("Special mnemonic cases: %d formula-validated, %d sample-only" %
          (result["special_formula_count"], result["special_sample_only_count"]))
    print("Transfer formula rows: %d" % result["transfer_formula_rows"])
    print("EA formula intervals: %d; FT0 stages: %d" %
          (result["ea_formula_intervals"], result["ea_formula_ft0_stages"]))
    print("Word formula rows: %d existing + %d extended; %d opcodes" %
          (result["word_formula_original_rows"], result["word_formula_extended_rows"],
           len(result["word_formula_opcodes"])))
    print("Deployment gate: NOT READY")
    return 0 if args.report_only else 1


if __name__ == "__main__":
    sys.exit(main())
