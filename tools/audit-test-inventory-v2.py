#!/usr/bin/env python3
"""Validate testkit test ownership and upstream semantic classifications.

This is a static inventory check, not execution evidence.  Source existence,
one-owner registration, and upstream classification/matrix consistency are
checked without modifying any test or running a compiler.
"""

import argparse
import ast
import collections
import csv
import hashlib
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "COMPILER_MATRIX.tsv"
SPECIAL = ROOT / "SPECIAL_TESTS.tsv"
CLASSIFIED = (ROOT / "manifests" /
              "SEMANTIC-UPSTREAM-CLASSIFICATION-20261201-v27.tsv")
GCC_TARGET_FEASIBILITY = (ROOT / "manifests" /
                          "GCC-PDP10-TARGET-FEASIBILITY-20261116-v1.tsv")
GCC_TARGET_REVIEW = (ROOT / "manifests" /
                     "GCC-PDP10-TARGET-OWNERSHIP-20261121-v3.tsv")
# These are companion translation units or standalone assembler fixtures
# executed by an owning registered script/source; they must not be scheduled
# as independent main programs.  Keep this map strict so new orphans fail.
SUPPORT_SOURCE_OWNERS = {
    "tests/semantic/regression/modular-multiply-subtract.c":
        "tools/test-native-modular-multiply.py",
    "tests/semantic/regression/paired-division-signed.c":
        "tools/test-native-paired-division.py",
    "tests/semantic/regression/paired-division-unsigned.c":
        "tools/test-native-paired-division.py",
    "tests/semantic/regression/paired-division-unsigned-constant.c":
        "tools/test-native-paired-division.py",
    "tests/semantic/regression/gcc-pdp6-crossword-observer-v1540.c":
        "tools/test-native-physical-access.py",
    "tests/semantic/regression/gcc-pdp6-mixed-grid-observer-v1186.c":
        "tools/test-native-physical-access.py",
    "tests/semantic/regression/gcc-pdp6-volatile-halfword-origin-v1930.c":
        "tools/test-native-physical-access.py",
    "tests/semantic/regression/gcc-wide-bitfield-watch-v1467.c":
        "tools/test-native-physical-access.py",
    "tests/semantic/regression/gcc-pdp6-frame-native9-v1675.c":
        "tools/test-native-frame-address.py",
    "tests/semantic/regression/gcc-pdp6-frame-native9-v1701.c":
        "tools/test-native-frame-address.py",
    "tests/semantic/regression/gcc-pdp6-frame-native9-v1708.c":
        "tools/test-native-frame-address.py",
    "tests/semantic/regression/gcc-pdp6-frame-native9-v1769.c":
        "tools/test-native-frame-address.py",
    "tests/semantic/regression/gcc-pdp6-known-native-fixed-wrap-v1062.c":
        "tools/test-native-pointer-wrap.py",
    "tests/semantic/regression/gcc-pdp6-native-slot-wrap-v1005.c":
        "tools/test-native-pointer-wrap.py",
    "tests/semantic/regression/gcc-pdp6-runtime-native-selector-wrap-v1111.c":
        "tools/test-native-pointer-wrap.py",
    "tests/semantic/regression/gcc-pdp6-symbolic-native9-v1615.c":
        "tools/test-native-pointer-wrap.py",
    "tests/semantic/regression/gcc-pdp6-symbolic-native9-v1627.c":
        "tools/test-native-pointer-wrap.py",
    "tests/semantic/regression/gcc-pdp6-symbolic-native9-v1635.c":
        "tools/test-native-pointer-wrap.py",
    "tests/semantic/regression/gcc-pdp6-symbolic-native9-v1700.c":
        "tools/test-native-pointer-wrap.py",
    "tests/semantic/regression/gcc-pdp6-symbolic-native9-v1755.c":
        "tools/test-native-pointer-wrap.py",
    "tests/semantic/regression/gcc-pdp6-symbolic-native9-v1768.c":
        "tools/test-native-pointer-wrap.py",
    "tests/semantic/regression/gcc-pdp6-symbolic-native9-v1819.c":
        "tools/test-native-pointer-wrap.py",
    "tests/semantic/regression/gcc-pdp6-alias-storage-units-v190.c":
        "tools/test-gcc-pdp6-alias-storage-units-v190.py",
    "tests/semantic/regression/gcc-pdp6-alias-storage-units-peer-v190.c":
        "tools/test-gcc-pdp6-alias-storage-units-v190.py",
    "tests/semantic/regression/gcc-pdp6-boolean-volatile-v256.c":
        "tools/test-gcc-pdp6-boolean-producer-v261.py",
    "tests/semantic/regression/gcc-pdp6-dfsc-guard-v399.c":
        "tools/audit-gcc-pdp6-residual-host-v436.py",
    "tests/semantic/regression/gcc-pdp6-g5-control-v581.c":
        "tools/test-gcc-pdp6-g5-control-v581.py",
    "tests/semantic/regression/gcc-pdp6-g6-layout-v585.c":
        "tools/test-gcc-pdp6-g6-layout-v585.py",
    "tests/semantic/regression/gcc-pdp6-halfword-signed-pointer-v262.c":
        "tools/test-gcc-pdp6-halfword-signed-pointer-v262.py",
    "tests/semantic/regression/gcc-pdp6-lowering-residual-v372.c":
        "tools/test-gcc-pdp6-lowering-residual-v372.py",
    "tests/semantic/regression/gcc-pdp6-lowering-residual-v373.c":
        "tools/test-gcc-pdp6-candidate-wide-signed-v440.py",
    "tests/semantic/regression/gcc-pdp6-narrow-conversion-v260.c":
        "tools/test-gcc-pdp6-narrow-conversion-r3-v260.py",
    "tests/semantic/regression/gcc-pdp6-narrow-ice-v260.c":
        "tools/test-gcc-pdp6-narrow-ice-v260.py",
    "tests/semantic/regression/gcc-pdp6-narrow-pointer-v260.c":
        "tools/test-gcc-pdp6-narrow-pointer-r3-v260.py",
    "tests/semantic/regression/gcc-pdp6-residual-host-v397.c":
        "tools/audit-gcc-pdp6-residual-host-v436.py",
    "tests/semantic/regression/gcc-pdp6-scalar-precision-v258.c":
        "tools/test-gcc-pdp6-scalar-precision-recheck-v260.py",
    "tests/semantic/regression/gcc-pdp6-stack-save-v402.c":
        "tools/test-gcc-pdp6-untyped-v404.py",
    "tests/semantic/regression/gcc-pdp6-subreg-fields-v264.c":
        "tools/audit-gcc-pdp6-loadhi-subreg-final-v264.py",
    "tests/semantic/regression/gcc-pdp6-udivmod-optab-v416.c":
        "tools/test-gcc-pdp6-udivmod-optab-v546.py",
    "tests/semantic/regression/gcc-pdp6-untyped-aggregate-v404.c":
        "tools/test-gcc-pdp6-untyped-v404.py",
    "tests/semantic/regression/gcc-pdp6-untyped-dynamic-v395.c":
        "tools/test-gcc-pdp6-untyped-v395.py",
    "tests/semantic/regression/gcc-pdp6-untyped-extra-v402.c":
        "tools/test-gcc-pdp6-untyped-v404.py",
    "tests/semantic/regression/gcc-pdp6-untyped-varargs-v402.c":
        "tools/test-gcc-pdp6-untyped-v404.py",
    "tests/semantic/p10-ash-boundaries.s":
        "tools/test-arithmetic-shifts.py",
    "tests/semantic/p10-ash-trap.s":
        "tools/test-arithmetic-shifts.py",
    "tests/semantic/regression/gcc-pdp6-large-local-offset-v207.c":
        "tools/test-gcc-pdp6-large-local-offset-v207.py",
    "tests/semantic/regression/gcc-pdp6-packed-di-roots-v199.c":
        "tools/test-gcc-pdp6-packed-di-v199.py",
    "tests/semantic/regression/gcc-pdp6-packed-di-v199.c":
        "tools/test-gcc-pdp6-packed-di-v199.py",
    "tests/semantic/regression/gcc-pdp6-packed-element-address-v204.c":
        "tools/test-gcc-pdp6-packed-element-v204.py",
    "tests/semantic/regression/gcc-pdp6-packed-pair-access-v198.c":
        "tools/test-gcc-pdp6-packed-pair-access-v198.py",
    "tests/semantic/regression/gcc-pdp6-packed-sf-param-v197.c":
        "tools/test-gcc-pdp6-packed-sf-v197.py",
    "tests/semantic/regression/gcc-pdp6-packed-sf-v197.c":
        "tools/test-gcc-pdp6-packed-sf-v197.py",
    "tests/semantic/regression/gcc-pdp6-packed-sf-volatile-v197.c":
        "tools/test-gcc-pdp6-packed-sf-v197.py",
    "tests/semantic/regression/gcc-pdp6-packed-transactions-v202.c":
        "tools/test-gcc-pdp6-packed-transactions-v202.py",
    "tests/semantic/regression/gcc-pdp6-packed-wide-field-v203.c":
        "tools/test-gcc-pdp6-packed-wide-v203.py",
    "tests/semantic/regression/gcc-pdp6-packed-wide-grid-v203.c":
        "tools/test-gcc-pdp6-packed-wide-v203.py",
    "tests/semantic/regression/gcc-pdp6-packed-wide-transactions-v203.c":
        "tools/test-gcc-pdp6-packed-wide-transactions-v203.py",

    "tests/semantic/regression/gcc-pdp6-packed-volatile-pair-v196.c":
        "tools/test-gcc-pdp6-packed-volatile-pair-v196a.py",
    "tests/semantic/regression/gcc-pdp6-packed-param-pair-v196.c":
        "tools/test-gcc-pdp6-packed-volatile-pair-v196a.py",

    "tests/semantic/regression/gcc-pdp6-packed-mixed-pair-v195.c":
        "tools/test-gcc-pdp6-packed-mixed-pair-v195b.py",
    "tests/semantic/regression/gcc-pdp6-packed-mixed-pair-words-v195.c":
        "tools/test-gcc-pdp6-packed-mixed-pair-v195b.py",

    "tests/semantic/regression/gcc-pdp6-packed-mixed-grid-v194.c":
        "tools/test-gcc-pdp6-packed-mixed-grid-v194.py",
    "tests/semantic/regression/gcc-pdp6-packed-mixed-byte-v194.c":
        "tools/test-gcc-pdp6-packed-mixed-grid-v194.py",

    "tests/semantic/regression/gcc-pdp6-packed-mixed-stride-v193.c":
        "tools/test-gcc-pdp6-packed-mixed-stride-v193a.py",
    "tests/semantic/regression/gcc-pdp6-packed-union-root-v192.c":
        "tools/test-gcc-pdp6-packed-union-v192.py",
    "tests/semantic/regression/gcc-pdp6-packed-union-width-v192.c":
        "tools/test-gcc-pdp6-packed-union-v192.py",

    "tests/semantic/regression/gcc-pdp6-packed-indirect-root-v191.c":
        "tools/test-gcc-pdp6-packed-indirect-root-v191a.py",
    "tests/semantic/regression/gcc-pdp6-packed-word-stride-v191.c":
        "tools/test-gcc-pdp6-packed-indirect-root-v191a.py",

    "tests/semantic/regression/gcc-pdp6-packed-nested-root-v190.c":
        "tools/test-gcc-pdp6-packed-nested-root-v190a.py",
    "tests/semantic/regression/gcc-pdp6-packed-param-array-v189.c":
        "tools/test-gcc-pdp6-packed-param-array-v189a.py",
    "tests/semantic/regression/gcc-pdp6-packed-volatile-array-v188.c":
        "tools/test-gcc-pdp6-packed-volatile-array-v188a.py",
    "tests/semantic/regression/gcc-pdp6-packed-volatile-param-v188.c":
        "tools/test-gcc-pdp6-packed-volatile-array-v188a.py",
    "tests/semantic/regression/gcc-pdp6-packed-volatile-grid-v188.c":
        "tools/test-gcc-pdp6-packed-volatile-array-v188a.py",

    "tests/semantic/regression/gcc-pdp6-packed-named-v187.c":
        "tools/test-gcc-pdp6-packed-named-v187c.py",
    "tests/semantic/regression/gcc-pdp6-packed-volatile-result-v187c.c":
        "tools/test-gcc-pdp6-packed-named-v187c.py",
    "tests/semantic/regression/gcc-pdp6-ac0-crossword-v186.c":
        "tools/test-gcc-pdp6-ac0-packed-v186.py",
    "tests/semantic/regression/gcc-pdp6-frame-slots-v176a.c":
        "tools/test-gcc-pdp6-scalar-frame-v176a.py",
    "tests/semantic/regression/gcc-pdp6-scalar-fields-v175a.c":
        "tools/test-gcc-pdp6-scalar-fields-v175a.py",
    "tests/semantic/regression/gcc-pdp6-halfword-member-array-v172a.c":
        "tools/test-gcc-pdp6-scalar-domain-v172a.py",
    "tests/semantic/regression/gcc-pdp6-scalar-domain-v172.c":
        "tools/test-gcc-pdp6-scalar-domain-v172a.py",
    "tests/semantic/regression/gcc-pdp6-typed-wrap-v142.c":
        "tools/test-gcc-pdp6-typed-wrap-v142.py",
    "tests/semantic/regression/gcc-pdp6-typed-wrap-v142b.c":
        "tools/test-gcc-pdp6-typed-wrap-v142b.py",
    "tests/semantic/regression/gcc-pdp6-pop-frame-v132.c":
        "tools/test-gcc-pdp6-pop-frame-v132.py",
    "tests/semantic/regression/gcc-pdp6-aggregate-copy-v133.c":
        "tools/test-gcc-pdp6-repack-removal-v133.py",
    "tests/semantic/regression/gcc-pdp6-aos-clamp-v134.c":
        "tools/test-gcc-pdp6-aos-shift-v134.py",
    "tests/semantic/upstream/support/920428-1.s": "tools/test-p1-920428-kl10-toolchain-prereqs-v1.py",
    "tests/semantic/upstream/extensions/builtin-prefetch-1.c": "tests/semantic/regression/pdp10-prefetch-original-forms-v1.c",
    "tests/semantic/upstream/extensions/builtin-prefetch-2.c": "tests/semantic/regression/pdp10-prefetch-global-local-original-v1.c",
    "tests/semantic/upstream/extensions/builtin-prefetch-3.c": "tests/semantic/regression/pdp10-prefetch-volatile-original-v1.c",
    "tests/diagnostic/gcc-historical-v1/cpp-19990413-1.c": "tools/test-diagnostic-oracles-v1.py",
    "tests/diagnostic/gcc-historical-v1/return-type-1.c": "tools/test-diagnostic-oracles-v1.py",
    "tests/diagnostic/gcc-historical-v1/unused-1.c": "tools/test-diagnostic-oracles-v1.py",
    "tests/validation/gcc-soja-label-v67g/cindfiles.c":
        "misc/validation/test-gcc-soja-label-v67g.sh",
    "tests/semantic/regression/gcc-return-pc-local-v60o.c":
        "tools/test-gcc-return-pc-local-v60o.py",
    "tests/semantic/regression/gcc-return-pc-local-caller-v60o.s":
        "tools/test-gcc-return-pc-local-v60o.py",
    "tests/semantic/regression/gcc-trampoline-preserve-v60r.c":
        "tools/test-gcc-trampoline-preserve-v60r.py",
    "tests/semantic/regression/gcc-trampoline-preserve-caller-v60r.s":
        "tools/test-gcc-trampoline-preserve-v60r.py",
    "tests/codegen/kl10/gcc-global-native-boundary-v57s.c":
        "tools/test-gcc-global-native-boundary-v57s.py",
    "tests/codegen/kl10/gcc-global-exact-range-v57o.c":
        "tools/test-gcc-global-exact-range-v57o.py",
    "tests/codegen/kl10/gcc-global-exact-boundary-v57o.c":
        "tools/test-gcc-global-exact-boundary-v57o.py",
    "tests/codegen/kl10/gcc-global-void-cast-v57j.c":
        "tools/test-gcc-global-void-cast-v57j.py",
    "tests/codegen/kl10/gcc-global-exact16-v57e.c":
        "tools/test-gcc-global-exact16-v57e.py",
    "tests/codegen/kl10/gcc-global-exact32-v56z.c":
        "tools/test-gcc-global-exact32-v56z.py",
    "tests/codegen/kl10/gcc-global-exact-pointer-model-v56y.c":
        "tools/test-gcc-global-exact-model-v56y.py",
    "tests/codegen/kl10/gcc-global-packed-direct-v56t.c":
        "tools/test-gcc-global-wide-v56u.py",
    "tests/codegen/kl10/gcc-wide-truncation-v56u.c":
        "tools/test-gcc-global-wide-v56u.py",
    "tests/codegen/kl10/gcc-global-narrow-pointer-v56r.c":
        "tools/test-gcc-global-narrow-v56r.py",
    "tests/codegen/kl10/gcc-global-record-pointer-v56p.c":
        "tools/test-gcc-global-record-v56p.py",
    "tests/codegen/kl10/gcc-global-execution-v56m.c":
        "tools/test-kl10b-extended-link-v56m.py",
    "tests/codegen/kl10/gcc-global-static-pointer-v56h.c":
        "tools/test-gcc-global-static-pointer-v56i.py",
    "tests/diagnostic/kcc-fp-range-960405-1-v35b.c":
        "misc/validation/test-kcc-fp-range-diagnostics-v1.sh",
    "tests/semantic/kcc-pdp6-fp-hardware-case9-v1.c":
        "misc/validation/test-kcc-pdp6-fp-hardware-case9-v1.sh",
    "tests/semantic/kcc-pdp6-negative-halfway-aap-v3.c":
        "misc/validation/test-kcc-aap-dimode-float-pdp6-v1.py",
    "tests/semantic/kcc-pdp6-rounded-fp-boundaries-v2.c":
        "misc/validation/test-kcc-pdp6-rounded-fp-boundaries-v2.sh",
    "tests/semantic/kcc-pdp6-negative-fp-runtime-v1.c":
        "misc/validation/test-kcc-pdp6-negative-fp-runtime-v1.sh",
    "tests/semantic/kcc-pdp6-float-fold-v1.c":
        "misc/validation/test-kcc-pdp6-float-fold-v1.sh",
    "tests/semantic/kcc-pdp6-dimode-nativefloat-v1.c":
        "misc/validation/test-kcc-pdp6-dimode-nativefloat-v1.sh",
    "tests/semantic/kcc-pdp6-float-literal-v1.c":
        "misc/validation/test-kcc-pdp6-float-literal-v1.sh",
    "tests/semantic/kcc-dimode-float-pdp6-v1.c":
        "misc/validation/test-kcc-dimode-float-pdp6-v1.sh",
    "tests/semantic/kcc-dimode-local-load-v1.c":
        "misc/validation/test-kcc-dimode-storage-v1.sh",
    "tests/semantic/kcc-dformat-negative-v1.c":
        "misc/validation/test-kcc-dimode-storage-v1.sh",
    "tests/semantic/freestanding-search-benchmark-v1.c":
        "tools/benchmark-freestanding-search-v1.py",
    "tests/semantic/validation-gcc/gcc-addressof-pdp6-ice-v1.c":
        "misc/validation/test-gcc-addressof-pdp6-ice-v1.sh",
    "tests/semantic/validation-gcc/gcc-packed-block-bytepointer-v1.c":
        "misc/validation/test-gcc-packed-block-bytepointer-v1.sh",
    "tests/semantic/validation-gcc/gcc-packed-halfword-readback-v1.c":
        "misc/validation/test-gcc-packed-halfword-readback-v1.sh",
    "tests/semantic/freestanding-search-v1.c":
        "misc/compat/test-freestanding-search-v1.sh",
    "tests/semantic/freestanding-search-reference-v1.c":
        "misc/compat/test-freestanding-search-v1.sh",
    "tests/semantic/validation-gcc/pdp10-9bit-data-section-v1.c":
        "misc/validation/test-gcc-9bit-data-section-v1.sh",
    "tests/semantic/p10-byte-pointer-widths-v2.s":
        "misc/compat/test-p10byte-widths-v2.sh",
    "tests/semantic/p10-byte-blt-v3.s":
        "misc/compat/test-p10byte-blt-v3.sh",
    "tests/semantic/p10-byte-blt-fill-v3.s":
        "misc/compat/test-p10byte-blt-v3.sh",
    "tests/isa/das-port/920428-1-das-v1.s":
        "misc/das/check-920428-port-v1.sh",
    "tests/isa/das-port/pdp10-macro10-byte-directive-v1.s":
        "tools/test-p1-920428-kl10-toolchain-prereqs-v1.py",
    "tests/isa/das-port/pdp10-das-byte-equivalent-v1.s":
        "tools/test-p1-920428-kl10-toolchain-prereqs-v1.py",
    "tests/isa/das-port/pdp10-unused-extern-link-v1.s":
        "tools/test-p1-920428-kl10-toolchain-prereqs-v1.py",
    "tests/isa/das-port/pdp10-used-extern-negative-v1.s":
        "tools/test-p1-920428-kl10-toolchain-prereqs-v1.py",
    "tests/semantic/utf9-codec-pdp6-v1.c":
        "misc/compat/test-utf9-pdp6-runtime-v1.sh",
    "tests/semantic/utf9-codec-pdp6-v2.c":
        "misc/compat/test-utf9-pdp6-runtime-v1.sh",
    "tests/semantic/validation-gcc/bare-runtime/badl-tables.c":
        "misc/validation/test-badl-tables-v2.sh",
    "tests/semantic/validation-gcc/byteptr2/no-xkl2-byte-extend.c":
        "misc/validation/test-no-xkl2-byte-extend.sh",
    "tests/semantic/imported/gcc/pdp10-gcc-multidim-char-20261012.c":
        "tests/semantic/imported/gcc/pdp10-gcc-multidim-char-20261012.sh",
}
for _test in ("daimos-kcc-indexed-call-pdp6",
              "daimos-kcc-local-word-array-pdp6",
              "daimos-kcc-loop-return-pdp6",
              "daimos-kcc-pointer-scan-pdp6-20261009",
              "daimos-kcc-sixarg-char-pdp6"):
    _folder = "tests/semantic/imported/target/" + _test + "/"
    SUPPORT_SOURCE_OWNERS[_folder + "test.c"] = _folder + "matrix-semantic.c"


def rows(path, comments=False):
    with path.open(encoding="utf-8", newline="") as stream:
        lines = (line for line in stream
                 if line.strip() and (not comments or
                                      not line.startswith("#")))
        yield from csv.DictReader(lines, delimiter="\t")


def duplicates(values):
    return sorted(key for key, count in collections.Counter(values).items()
                  if count > 1)


def audit_gcc_target_ownership(special, problems):
    """Verify all 19 original PDP-10 GCC cases have one real oracle owner.

    Read the static CASES tuple from the already-registered test runner.
    This is a source/dispatch audit, not a claim that compilation passed.
    """
    previous = list(rows(GCC_TARGET_FEASIBILITY))
    current = list(rows(GCC_TARGET_REVIEW))
    if len(previous) != 19 or len(current) != 19:
        problems.append("GCC target review must retain exactly 19 original sources")
    original_fields = ("source", "kind", "decision", "target_scope",
                       "original_assertion", "pdp10_feasibility",
                       "adaptation_or_gate", "central_overlap")
    registered = {r["path"]: r for r in special if r["enabled"] == "yes"}
    codegen = "misc/validation/test-gcc-target-codegen-v2.py"
    source = (ROOT / codegen).read_text(encoding="utf8")
    tree = ast.parse(source, filename=codegen)
    cases = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == "CASES"
                for t in node.targets):
            cases = ast.literal_eval(node.value)
    if cases is None or len(cases) != 12:
        problems.append("GCC target codegen must retain 12 independent oracle cases")
        case_names = set()
    else:
        case_names = {row[0] for row in cases}
        for name, options, required, forbidden in cases:
            original_path = ROOT / "refs/gcc-pdp10-target-v2" / name
            if not original_path.is_file():
                problems.append("GCC target codegen original is missing: " + name)
                continue
            original_text = original_path.read_text(encoding="latin1")
            historical_options = re.findall(r'dg-options\s+"([^"]+)"',
                                           original_text)
            expected_options = historical_options[0] if historical_options else ""
            if len(historical_options) != 1 or options != expected_options:
                problems.append("GCC target compiler options changed: " + name)
            positives = len(re.findall(r'\bscan-assembler\s+"', original_text))
            negatives = len(re.findall(r'\bscan-assembler-not\s+"', original_text))
            if len(required) != positives:
                problems.append("GCC target lost positive assembler scans: " + name)
            if name == "das-octal-immediate-1.c":
                # The original three negatives are one equivalent alternation.
                if (negatives != 3 or len(forbidden) != 1 or
                        not all(token in forbidden[0] for token in ("42", "43", "53"))):
                    problems.append("GCC target octal forbidden alternatives lost")
            elif len(forbidden) != negatives:
                problems.append("GCC target lost forbidden assembler scans: " + name)
        if len(case_names) != len(cases):
            problems.append("duplicate GCC target source in codegen CASES")
        if any(not required and not forbidden and name != "wide-convert-71.c"
               for name, _options, required, forbidden in cases):
            problems.append("GCC target source has vacuous compile-only oracle")
    wrappers = {
        "bare-dlink-libgcc.sh": "misc/validation/test-badl-tables-v2.sh",
        "libgcc-badptr-octal.sh": "misc/validation/test-gcc-target-badptr-octal-v3.sh",
        "libgcc-empty-static-members.sh": "misc/validation/test-gcc-target-static-members-v3.sh",
        "wide-int-mode-options.sh": "misc/validation/test-gcc-target-wide-macros-v3.sh",
    }
    companions = {"bare-dlink-libgcc-1.c": "bare-dlink-libgcc.sh",
                  "wide-int-mode-macros.c": "wide-int-mode-options.sh"}
    direct_count = shell_count = companion_count = removed_count = 0
    for original, review in zip(previous, current):
        name = review["source"]
        if any(original.get(field) != review.get(field)
               for field in original_fields):
            problems.append("GCC target v2 rewrote feasibility evidence: " + name)
        retained = ROOT / "refs/gcc-pdp10-target-v2" / name
        if name == "its-circ-1.c":
            removed_count += 1
            if (retained.exists() or review["resolution"] != "inapplicable-its-only"
                    or review["canonical_runner"]):
                problems.append("original ITS CIRC must not become a generic test")
        elif name in ("bare-dlink-libgcc.sh", "bare-dlink-libgcc-1.c"):
            if retained.exists():
                problems.append("retired BADL probe still present: " + name)
            if review["canonical_runner"] not in registered:
                problems.append("live BADL replacement is missing: " + name)
            if name.endswith(".sh"):
                shell_count += 1
            else:
                companion_count += 1
        else:
            if (not retained.is_file() or
                    (retained.is_file() and hashlib.sha256(retained.read_bytes()).hexdigest()
                     != review["source_sha256"])):
                problems.append("GCC target original missing or hash changed: " + name)
            owner = review["canonical_runner"]
            if owner not in registered:
                problems.append("GCC target original lacks enabled owner: " + name)
            if name in companions:
                companion_count += 1
                if (review["resolution"] != "original-companion-not-independent" or
                        owner != wrappers[companions[name]]):
                    problems.append("GCC target companion wrongly scheduled: " + name)
            elif name.endswith(".sh"):
                shell_count += 1
                if (review["resolution"] != "original-shell-oracle-delegated" or
                        owner != wrappers.get(name)):
                    problems.append("GCC target original shell misowned: " + name)
                if name != "bare-dlink-libgcc.sh" and owner in registered:
                    wrapper = (ROOT / owner).read_text(encoding="utf8")
                    if name not in wrapper:
                        problems.append("GCC target wrapper loses original shell: " + name)
            else:
                direct_count += 1
                if (name not in case_names or owner != codegen or
                        review["resolution"] != "direct-codegen-oracle"):
                    problems.append("GCC target codegen source has no real oracle: " + name)
        for field in ("original_assertion", "adaptation_or_gate",
                      "independence_check", "duplicate_policy"):
            if not review.get(field, "").strip():
                problems.append("GCC target review lacks assertion: %s %s" % (name, field))
    if (direct_count, shell_count, companion_count, removed_count) != (12, 4, 2, 1):
        problems.append("GCC target classification is not 12/4/2/1")
    if direct_count != len(case_names):
        problems.append("GCC target codegen case not in 19 original review")
    print("gcc_target_originals=%d codegen=%d shell=%d companions=%d its_excluded=%d" %
          (len(current), direct_count, shell_count, companion_count, removed_count))


def audit():
    problems = []
    matrix = list(rows(MATRIX, comments=True))
    special = list(rows(SPECIAL))
    upstream = list(rows(CLASSIFIED))
    matrix_paths = set(row["test"] for row in matrix)
    special_paths = set(row["path"] for row in special)

    # DAS suites are dispatched from profile-ordered registry entries.
    # A nested checker is owned by its enclosing fast/native script and
    # must not run a second time as an independent suite entry.
    das_profiles = collections.Counter()
    for row in special:
        if row["group"] != "das":
            continue
        profile = row["profile"]
        enabled = row["enabled"]
        das_profiles[profile] += 1
        if profile not in ("fast", "full", "native", "nested", "manual"):
            problems.append("unknown DAS execution profile: %s" % row["id"])
        elif enabled != ("manual" if profile == "manual" else "yes"):
            problems.append("inconsistent DAS registration: %s" % row["id"])
    for profile in ("fast", "full", "native"):
        if not das_profiles[profile]:
            problems.append("missing DAS execution group: " + profile)

    # The independent tools build is prepared exactly once outside the
    # registry; each entry owns a single assertion suite, never a second
    # source build or a nested aggregate rerun.
    tool_rows = [row for row in special if row["group"] == "tools"]
    if not tool_rows:
        problems.append("missing independent PDP10-TOOLS test cases")
    for row in tool_rows:
        if (row["runner"] != "sh" or row["profile"] != "repository" or
                row["enabled"] != "yes" or
                not row["path"].startswith("misc/tools/cases/")):
            problems.append("invalid independent tool-case ownership: " +
                            row["id"])

    for label, keys in (("matrix source", [r["test"] for r in matrix]),
                        ("special ID", [r["id"] for r in special]),
                        ("special script", [r["path"] for r in special]),
                        ("upstream original", [r["previous_path"]
                                               for r in upstream]),
                        ("upstream destination", [r["classified_path"]
                                                  for r in upstream])):
        for key in duplicates(keys):
            problems.append("duplicate %s: %s" % (label, key))

    for label, paths in (("matrix", matrix_paths),
                         ("special", special_paths)):
        for rel in sorted(paths):
            # Refuse paths leaving the testkit, including traversal.
            full = (ROOT / rel).resolve()
            if not full.is_relative_to(ROOT) or not full.is_file():
                problems.append("invalid %s source: %s" % (label, rel))

    for rel in sorted(matrix_paths & special_paths):
        problems.append("matrix/special double ownership: %s" % rel)

    counts = collections.Counter(row["activation"] for row in upstream)
    for row in upstream:
        rel = row["classified_path"]
        if row["activation"] != "active" or rel not in matrix_paths:
            problems.append("upstream source is not an active matrix entry: " + rel)
    source_files = set(str(path.relative_to(ROOT)) for path in
                       (ROOT / "tests").rglob("*")
                       if path.is_file() and path.suffix in (".c", ".s", ".S"))
    unowned = (source_files - matrix_paths - special_paths -
               set(SUPPORT_SOURCE_OWNERS))
    # No disabled-only rows, and no archived observation suites.
    import importlib.util
    spec = importlib.util.spec_from_file_location("matrix_runner", ROOT / "tools/run-tests.py")
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    semantic, other, missing, ignored = runner.build_cells(matrix, runner.all_profiles())
    active = {name for name, _ in semantic + other}
    for path in sorted(matrix_paths - active):
        problems.append("matrix source has no active cells: " + path)
    for row in special:
        if row["profile"] == "historical":
            problems.append("historical special suite: " + row["id"])
    if missing or ignored:
        problems.append("invalid active matrix selection")
    for source, owner in sorted(SUPPORT_SOURCE_OWNERS.items()):
        if source not in source_files:
            problems.append("missing declared companion: " + source)
        if owner not in matrix_paths and owner not in special_paths:
            problems.append("unregistered companion owner: %s (%s)" %
                            (source, owner))
    for source in sorted(unowned):
        problems.append("unowned test source: " + source)
    audit_gcc_target_ownership(special, problems)
    # ISO C99 language obligations must remain runnable even when a
    # compiler fails. In particular, do not hide failures as unsupported.
    c99 = list(rows(ROOT / "manifests/PDP10-C99-DUAL-COMPILER-20261201-v9.tsv"))
    by_path = {r["test"]: r for r in matrix}
    for path in duplicates([r["source"] for r in c99]):
        problems.append("duplicate dual C99 source: " + path)
    for entry in c99:
        path, kind = entry["source"], entry["kind"]
        row = by_path.get(path)
        if row is None or kind not in ("semantic", "negative"):
            problems.append("invalid dual C99 admission: " + path)
            continue
        for column, state in row.items():
            if column in ("test", "group", "name", "pdp6_pdp10") or column.startswith("pdp6_gcc_pdp10_"):
                continue
            if state != kind:
                problems.append("inactive dual C99 profile: %s (%s)" % (path, column))
    if not any(r["id"] == "c99-dual-linkage-v1" and r["enabled"] == "yes" for r in special):
        problems.append("missing enabled dual C99 multi-unit suite")
    print("dual_c99_sources=%d dual_c99_matrix_cells=%d" % (len(c99), len(c99)*66))
    print("matrix_sources=%d special_entries=%d special_unique_ids=%d" %
          (len(matrix), len(special), len(set(r["id"] for r in special))))
    print("upstream_classified=%d %s" %
          (len(upstream), " ".join("%s=%d" % (key, counts[key])
                                   for key in sorted(counts))))
    print("owned_companion_sources=%d unowned_test_sources=%d" %
          (len(SUPPORT_SOURCE_OWNERS), len(unowned)))

    for problem in problems:
        print("ERROR: " + problem, file=sys.stderr)
    print("inventory: %s (%d error(s))" %
          ("FAIL" if problems else "PASS", len(problems)))
    return int(bool(problems))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.parse_args()
    sys.exit(audit())
