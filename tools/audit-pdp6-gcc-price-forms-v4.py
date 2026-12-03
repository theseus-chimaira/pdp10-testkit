#!/usr/bin/env python3
"""Extend the PDP-6 fixed-domain gate with general EA path evidence.

Internal FT0 timestamps are not additional instruction intervals.
The audit remains fail-closed for deployment and source reachability.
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


v3 = load("price_audit_v3", "audit-pdp6-gcc-price-forms-v3.py")
ea = load("ea_price_v1", "derive-pdp6-ea-price-v1.py")


def audit(inventory, root, review_path=None):
    result = v3.audit(inventory, root, review_path)
    count = ea.check(ea.MANIFEST)
    digest = v3.v2.v1.digest
    result["schema"] = "pdp6-gcc-price-form-audit-v4"
    result["ea_formula_intervals"] = count
    result["ea_formula_ft0_stages"] = count
    result["ea_manifest_sha256"] = digest(ea.MANIFEST)
    result["ea_model_sha256"] = digest(Path(ea.__file__))
    result["ea_scope"] = (
        "Executive mode, one private Type 161C bank, Type 162 fast ACs. "
        "All index carry lengths, full-width index inputs, 18-bit wrap, "
        "all fast/core pointer residence combinations at depths 0..6, "
        "three index-use patterns and four witness instructions. "
        "No operand aliases, cyclic indirection, user-mode relocation, "
        "other memory systems or full instruction pricing claim.")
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
    print("Deployment gate: NOT READY")
    return 0 if args.report_only else 1


if __name__ == "__main__":
    sys.exit(main())
