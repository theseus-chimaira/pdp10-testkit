#!/usr/bin/env python3
"""Extend the fail-closed source-form audit with finite special-domain checks.

Formula validation means equality on the fixed Type 161C/162 fixture,
not a bound for untested addresses, flags, interrupts or memory systems.
"""
import argparse
import collections
import csv
import importlib.util
import json
from pathlib import Path
import sys


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


v1 = load("price_audit_v1", "audit-pdp6-gcc-price-forms-v1.py")
byte = load("byte_price_v1", "derive-pdp6-byte-price-v1.py")
WORD = (1 << 36) - 1
HALF = (1 << 18) - 1


def carry(a, b, sub=False):
    if sub:
        a = ~a & WORD
    run = longest = 0
    for bit in range(36):
        x, y = (a >> bit) & 1, (b >> bit) & 1
        run = 1 if x and y else run + 1 if x != y and run else 0
        longest = max(run, longest)
    return max(0, 20*longest-15)


def ea_ticks(ea, form):
    if form & 2:
        return 4700
    if form & 1:
        return 645 + carry((ea-1) & HALF, 1)
    return 0


def predicate(code, value):
    relation = 0 if not value else -1 if value & (1 << 35) else 1
    return (False, relation < 0, relation == 0, relation <= 0,
            True, relation >= 0, relation != 0, relation > 0)[code]


def expected_special():
    """Enumerate every required fixture key and independent timing rule."""
    for op in (0o240, 0o241, 0o242, 0o244, 0o245, 0o246):
        for n in range(-256, 256):
            for k in range(2):
                for af in range(4):
                    yield ("shift-full", op, 4*(2*(n+256)+k)+af,
                           0, (5550 if op >= 0o244 else 4650)
                           + 75*abs(n) + ea_ticks(n & HALF, af))
    for af in range(4):
        yield ("jrst-plain", 0o254, af, 1, 4150+ea_ticks(0o1100, af))
        yield ("jfcl-zero", 0o255, af, 0, 3451+ea_ticks(0o1100, af))
    for mask in range(16):
        for flags in range(16):
            for af in range(4):
                taken = int(bool(mask & flags))
                yield ("jfcl-mask", 0o255, 4*(16*mask+flags)+af,
                       taken, (4150 if taken else 3451)+ea_ticks(0o1100, af))
    for k in range(6):
        for n in range(-256, 256):
            for af in range(4):
                yield ("fsc-full", 0o132, 4*(512*k+n+256)+af,
                       0, 4851+ea_ticks(n & HALF, af))
    for family, form, base in ((0o320, "jump-full", 5150),
                                (0o340, "aoj-full", 5215),
                                (0o360, "soj-full", 5415)):
        for c in range(8):
            for k in range(76):
                a = ((1 << k)-1 if k < 37 else
                     WORD ^ ((1 << (k-37))-1) if k < 74 else
                     0o123456701234 if k == 74 else 0o654321076543)
                r = (a + (0 if family == 0o320 else
                          1 if family == 0o340 else -1)) & WORD
                extra = 0 if family == 0o320 else carry(a, 1, family == 0o360)
                for af in range(4):
                    yield (form, family+c, 4*k+af, int(predicate(c, r)),
                           base+extra+ea_ticks(0o1100, af))


def special_evidence():
    path = v1.DATA / "PDP6-PRICE-SPECIAL-20261203-V1.tsv"
    expected = {(form, op, key): (taken, ticks)
                for form, op, key, taken, ticks in expected_special()}
    counts = collections.Counter()
    with path.open(encoding="ascii", newline="") as src:
        for row in csv.DictReader(src, delimiter="\t"):
            key = row["form"], int(row["opcode_octal"], 8), int(row["parameter"])
            actual = int(row["control_transfer"]), int(row["ticks"])
            if expected.pop(key, None) != actual:
                raise ValueError("unexpected or mismatching special timing: %r" % (key,))
            counts[key[1]] += 1
    if expected or sum(counts.values()) != 45192:
        raise ValueError("incomplete special timing domain")

    model = v1.DATA / "PDP6-PRICE-BYTE-DOMAIN-MODEL-20261203-V1.tsv"
    components = list(byte.derive())
    with model.open(encoding="ascii", newline="") as src:
        reader = csv.reader(src, delimiter="\t")
        if tuple(next(reader)) != byte.FIELDS:
            raise ValueError("unexpected byte component fields")
        if list(reader) != [list(map(str, row)) for row in components]:
            raise ValueError("stale byte timing components")
    counts.update({0o133:10656, 0o134:85248, 0o135:42624,
                   0o136:85248, 0o137:42624})
    return counts, v1.digest(model)


def audit(inventory, root, review_path=None):
    review_path = review_path or v1.REVIEW
    result = v1.audit(inventory, root, json.loads(review_path.read_text(encoding="ascii")), review_path)
    counts, digest = special_evidence()
    special = {}
    pending = {"BLT", "PUSHJ", "POPJ"}
    transfer = collections.Counter()
    path = v1.DATA / "PDP6-PRICE-TRANSFER-20261203-V1.tsv"
    with path.open(encoding="ascii", newline="") as src:
        for r in csv.DictReader(src, delimiter="\t"):
            if r["form"] in ("blt-transfer", "pushj-form", "popj-form"):
                transfer[int(r["opcode_octal"], 8)] += 1
    for name, op in result["special_review"].items():
        n = int(op, 8)
        if name in pending:
            if not transfer[n]:
                raise ValueError("missing transfer samples: " + name)
            special[name] = {"opcode_octal":op, "status":"sample-only",
                             "samples":transfer[n]}
        elif counts[n]:
            special[name] = {"opcode_octal":op, "status":"fixed-domain-formula",
                             "samples":counts[n]}
        else:
            raise ValueError("unreviewed special mnemonic: " + name)
    result["schema"] = "pdp6-gcc-price-form-audit-v2"
    result["special_domains"] = special
    result["special_formula_count"] = sum(x["status"] == "fixed-domain-formula"
                                          for x in special.values())
    result["special_sample_only_count"] = sum(x["status"] == "sample-only"
                                              for x in special.values())
    result["byte_model_sha256"] = digest
    result["special_scope"] = (
        "Effective shift/scale counts -256..255; two shift word pairs, six "
        "normalized scale inputs, all JFCL flag/mask combinations, representative "
        "counted-jump carry chains, all valid byte sizes/positions, and fixed "
        "unit-index/one-level-indirect fixture. No arbitrary address, alias, "
        "exceptional flag or interrupt coverage. Transfer timing still sample-only.")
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
        parser.exit(2, str(exc)+"\n")
    print("Ordinary fixed forms: %d/%d sampled" %
          (result["ordinary_sampled"], result["ordinary_form_count"]))
    print("Special mnemonic cases: %d formula-validated, %d sample-only" %
          (result["special_formula_count"], result["special_sample_only_count"]))
    print("Deployment gate: NOT READY")
    return 0 if args.report_only else 1


if __name__ == "__main__":
    sys.exit(main())
