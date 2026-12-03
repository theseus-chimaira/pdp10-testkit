#!/usr/bin/env python3
"""Fail-closed PDP-6 GCC source-form review and fixed-address sample audit.

The required ordinary matrix is a conservative envelope, not an exact
reachability proof. A sample is not a universally valid execution price.
No numeric opcode match can override an excluded mnemonic or terminal form.
"""
import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "manifests"
REVIEW = DATA / "PDP6-GCC-REACHABILITY-20261203-V1.json"
ADDRESS = ("direct", "unit-indexed", "core-indirect",
           "unit-indexed-core-indirect")
BASE = "PDP6-PRICE-"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ordinary_operands(op):
    """Candidate classes for the ordinary, word-operand instruction families."""
    n = int(op, 8)
    if 0o140 <= n <= 0o177:
        # Rounded immediate FP words have a special representation;
        # use separate review rather than invent a word-immediate price.
        return ("ac", "core") if n % 4 != 1 else ()
    if 0o200 <= n <= 0o237 or 0o270 <= n <= 0o277 or 0o400 <= n <= 0o577:
        return ("immediate",) if n % 4 == 1 else ("ac", "core")
    if 0o300 <= n <= 0o317:
        return ("immediate",) if n < 0o310 else ("ac", "core")
    if 0o330 <= n <= 0o337 or 0o350 <= n <= 0o357 or 0o370 <= n <= 0o377:
        return ("ac", "core")
    if 0o600 <= n <= 0o677:
        return ("ac", "core") if n & 0o10 else ("immediate",)
    if n in (0o250, 0o261, 0o262):
        return ("ac", "core")
    return ()


def evidence():
    samples = collections.defaultdict(list)
    sampled_ops = set()
    hashes = {}
    addressed = {"OPERANDS", "MULDIV", "DIVIDE-WIDE", "FLOAT",
                 "FP166", "ROUND-ADDSUB", "TRANSFER", "LOGIC-ADDRESS",
                 "WORD-ADDRESS"}
    special = {"SPECIAL", "BYTE-DOMAIN"}
    for path in sorted(DATA.glob(BASE + "*.tsv")):
        name = path.name[len(BASE):].split("-20261203-", 1)[0]
        if name.endswith("-MODEL"):
            continue
        if name not in addressed | special | {"CONTROL", "FORMS"}:
            raise ValueError("unreviewed sample encoding: " + name)
        hashes[path.name] = digest(path)
        with path.open(encoding="ascii", newline="") as src:
            for row in csv.DictReader(src, delimiter="\t"):
                op, form, ticks = row["opcode_octal"], row["form"], int(row["ticks"])
                if ticks <= 0 or not 0 <= int(op, 8) <= 0o777:
                    raise ValueError("invalid direct price sample")
                sampled_ops.add(op)
                if name in special:
                    continue
                af = int(row["parameter"]) % 4 if name in addressed else 0
                operand = None
                if name == "FORMS":
                    operand = form.split("-", 1)[0]
                    af = 1 if form.endswith("-indexed") else 2 if form.endswith("-indirect") else 0
                elif form == "cai":
                    operand = "immediate"
                elif form not in ("byte-address", "blt-transfer", "shift-immediate",
                                  "shift-indexed", "pushj-form", "popj-form"):
                    for loc in ("ac", "core", "immediate"):
                        if form.endswith("-" + loc):
                            operand = loc
                            break
                if operand in ordinary_operands(op):
                    # Aggregate by exact finite sample class, not by
                    # arbitrary effective-address or operand range.
                    samples[op, operand, ADDRESS[af]].append((ticks, path.name))
    return sampled_ops, samples, hashes


def audit(inventory, root, review, review_path=REVIEW):
    if inventory.get("schema") != "p10perf-source-candidates-v2":
        raise ValueError("unexpected lexical inventory schema")
    if review.get("schema") != "pdp6-gcc-reachability-review-v1":
        raise ValueError("unexpected reachability schema")
    if inventory.get("generated_missing_from_candidates"):
        raise ValueError("generated name missing from lexical inventory")
    for path, sha in inventory["source_sha256"].items():
        if path.startswith("pdp10-gcc/") or path == "das/das.c":
            if digest(root / path) != sha:
                raise ValueError("stale lexical inventory: " + path)
    for path, sha in review["source_sha256"].items():
        if digest(root / path) != sha:
            raise ValueError("stale source review: " + path)
    gcc = {k:v for k,v in inventory["source_candidates"].items()
           if any(p.startswith("pdp10-gcc/") for p in v["sources"])}
    emitted = inventory["generated_mnemonics"]
    excluded, terminal = review["excluded"], review["terminal"]
    outside = sorted(set(emitted) - set(gcc))
    if set(excluded) & set(emitted):
        raise ValueError("excluded mnemonic emitted: " + str(sorted(set(excluded) & set(emitted))))
    for group in (excluded, terminal):
        for name, row in group.items():
            if name not in gcc or gcc[name]["opcode_octal"] != row["opcode_octal"]:
                raise ValueError("review no longer matches lexical candidate: " + name)
    ops, samples, hashes = evidence()
    eligible = {k:v["opcode_octal"] for k,v in gcc.items()
                if k not in excluded and k not in terminal}
    # Observed dynamic names must not disappear merely because the
    # lexical scan did not see their assembled spelling in GCC.
    for name in outside:
        if name not in terminal:
            eligible[name] = emitted[name]["opcode_octal"]
    for name in set(emitted) & set(gcc):
        if emitted[name]["opcode_octal"] != gcc[name]["opcode_octal"]:
            raise ValueError("inconsistent mnemonic encoding: " + name)
    unknown = {k:v for k,v in eligible.items() if v not in ops}
    special = {k:v for k,v in eligible.items() if not ordinary_operands(v)}
    forms = []
    for op in sorted(set(eligible.values())):
        for loc in ordinary_operands(op):
            for address in ADDRESS:
                values = samples.get((op, loc, address), ())
                forms.append({"opcode_octal":op, "operand":loc, "addressing":address,
                              "samples":len(values),
                              "sample_min":min((t for t,_ in values), default=None),
                              "sample_max":max((t for t,_ in values), default=None),
                              "manifests":sorted({p for _,p in values}),
                              "status":"sampled" if values else "missing"})
    missing = sum(f["status"] == "missing" for f in forms)
    return {"schema":"pdp6-gcc-price-form-audit-v1", "source_complete":False,
            "deployment_ready":False, "scope":review["scope"],
            "review_sha256":digest(review_path), "sample_sha256":hashes,
            "gcc_candidates":len(gcc), "generated_names":len(emitted),
            "generated_outside_gcc_lexical":outside,
            "excluded":excluded, "terminal":terminal, "eligible":eligible,
            "eligible_unsampled_opcodes":unknown, "special_review":special,
            "ordinary_form_count":len(forms), "ordinary_missing":missing,
            "fixed_address_complete":not missing,
            "ordinary_sampled":len(forms)-missing, "ordinary_forms":forms,
            "open_review":review["open_review"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    parser.add_argument("--git-root", type=Path, default=Path.home() / "git")
    parser.add_argument("--json", required=True, type=Path)
    parser.add_argument("--report-only", action="store_true",
                        help="report incomplete evidence without passing deployment gate")
    args = parser.parse_args()
    try:
        result = audit(json.loads(args.inventory.read_text(encoding="ascii")),
                       args.git_root, json.loads(REVIEW.read_text(encoding="ascii")))
        with args.json.open("x", encoding="ascii") as out:
            json.dump(result, out, indent=2, sort_keys=True)
            out.write("\n")
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, str(exc) + "\n")
    print("GCC candidates %d; excluded %d; terminal %d; eligible %d" %
          (result["gcc_candidates"], len(result["excluded"]),
           len(result["terminal"]), len(result["eligible"])))
    print("Eligible unsampled opcodes:", result["eligible_unsampled_opcodes"])
    print("Generated outside GCC lexical inventory:", result["generated_outside_gcc_lexical"])
    print("Ordinary fixed forms: %d/%d sampled; %d missing" %
          (result["ordinary_sampled"], result["ordinary_form_count"],
           result["ordinary_missing"]))
    print("Special mnemonic review:", len(result["special_review"]))
    print("Deployment gate: NOT READY")
    return 0 if args.report_only else 1


if __name__ == "__main__":
    sys.exit(main())
