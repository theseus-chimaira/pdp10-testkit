#!/usr/bin/env python3
"""Extend the fixed-domain PDP-6 gate with static stack/BLT timing.

This verifies the transfer fixtures, not arbitrary memory systems,
operand aliases, all source reachability, or GCC cost consumption.
"""
import argparse
import collections
import importlib.util
import json
from pathlib import Path
import sys


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


v2 = load("price_audit_v2", "audit-pdp6-gcc-price-forms-v2.py")
transfer = load("transfer_price_v1", "derive-pdp6-transfer-price-v1.py")
EXTENDED = v2.v1.DATA / "PDP6-PRICE-TRANSFER-20261203-V2.tsv"


def audit(inventory, root, review_path=None):
    result = v2.audit(inventory, root, review_path)
    old_count = transfer.check(transfer.OLD)
    new_count = transfer.check(EXTENDED, True)
    counts = collections.Counter()
    for extended in (False, True):
        counts.update(key[1] for key, _ in transfer.expected(extended))
    for name in ("BLT", "PUSHJ", "POPJ"):
        entry = result["special_domains"][name]
        op = int(entry["opcode_octal"], 8)
        if entry["status"] != "sample-only" or not counts[op]:
            raise ValueError("unexpected transfer audit state: " + name)
        entry.update(status="fixed-domain-formula", samples=counts[op])
    result["schema"] = "pdp6-gcc-price-form-audit-v3"
    result["special_formula_count"] = sum(
        x["status"] == "fixed-domain-formula" for x in result["special_domains"].values())
    result["special_sample_only_count"] = sum(
        x["status"] == "sample-only" for x in result["special_domains"].values())
    result["transfer_formula_rows"] = old_count + new_count
    result["transfer_model_sha256"] = v2.v1.digest(Path(transfer.__file__))
    result["special_scope"] = result["special_scope"].replace(
        "Transfer timing still sample-only.",
        "Stack carries and BLT transfer timing validated for both transfer "
        "fixtures, including fast/core crossings, overlap, and lengths up to 100. "
        "No stack/address wrap, interrupts, arbitrary E or other memory systems.")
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
    print("Deployment gate: NOT READY")
    return 0 if args.report_only else 1


if __name__ == "__main__":
    sys.exit(main())
