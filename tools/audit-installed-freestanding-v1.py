#!/usr/bin/env python3
"""Audit the semantic selector against the installed freestanding sources.

This is a static prerequisite check. Archive extraction and executable
behavior are covered separately by the registered production-link test.
"""

import os
from pathlib import Path
import re
import sys

from freestanding_selection_v1 import (DEPENDENCIES, MEMBERS, REFERENCES,
                                        select_freestanding)


EXPORT = re.compile(r"(?mi)^\s*\.glob(?:l|al)\s+([A-Za-z_][\w]*)\b")
LABEL = re.compile(r"(?m)^\s*([A-Za-z_][\w]*):")


def normalized_assembly(source):
    """Ignore layout-only whitespace, not operands or instruction spelling."""
    return tuple(line.rstrip().strip() for line in source.splitlines()
                 if line.strip())


def audit(prefix):
    kcc = prefix / "lib/kcc/freestanding"
    gcc = prefix / "lib/gcc-lib/pdp10-dec-none/3.2/freestanding"
    problems = []
    # All public ABI-neutral archives are now built and installed by the
    # same canonical source tree. ABI-dependent math/formatters are not
    # compared here. Heap is deliberately outside the core archive.
    for name in ("libp10c-v2.a", "libp10ctype-c-locale-v1.a",
                 "libp10fp36-pdp6-v1.a", "libp10fp36-signed-df-pdp6-v1.a",
                 "libp10heap-arena-v1.a", "p10heap-arena-v1.s"):
        paths = [d / name for d in (kcc, gcc)]
        valid = True
        for path in paths:
            if not path.is_file() or path.is_symlink() or path.stat().st_size == 0:
                problems.append("missing, empty or linked common member: " + str(path))
                valid = False
        if valid and paths[0].read_bytes() != paths[1].read_bytes():
            problems.append("installed KCC/GCC common member differs: " + name)

    members = sorted(set(MEMBERS.values()))
    actual = {}
    for member in members:
        for directory in (kcc, gcc):
            path = directory / member
            if not path.is_file():
                problems.append("missing installed member: " + str(path))
                continue
            source = path.read_text(encoding="ascii")
            exports = set(EXPORT.findall(source))
            definitions = set(LABEL.findall(source))
            if not exports <= definitions:
                problems.append("undefined exported label in " + str(path))
            if directory == kcc:
                actual[member] = (exports, definitions, source)
            elif (member in actual and
                  normalized_assembly(source) !=
                  normalized_assembly(actual[member][2])):
                problems.append("KCC/GCC installed member differs: " + member)

    for symbol, member in sorted(MEMBERS.items()):
        if member in actual and symbol not in actual[member][0]:
            problems.append("selector claims missing export: " + symbol)
    all_exports = {}
    for member, (exports, _, _) in actual.items():
        for symbol in exports:
            if symbol in all_exports:
                problems.append("duplicate installed export: " + symbol)
            all_exports[symbol] = member
            if MEMBERS.get(symbol) != member:
                problems.append("unmapped installed export: " + symbol)

    for member, (_, labels, source) in actual.items():
        # A call to a label in this same source is not a member dependency.
        external = set(REFERENCES.findall(source)) - labels
        # Only references to known freestanding exports belong in this
        # dependency graph. Runtime helpers remain owned by their toolchain.
        required = {symbol for symbol in external if symbol in all_exports}
        declared = set(DEPENDENCIES.get(member, ()))
        if required != declared:
            problems.append("%s dependencies: actual=%s declared=%s" %
                            (member, sorted(required), sorted(declared)))
        # A symbol that selects this member must also select its dependencies.
        for symbol in sorted(MEMBERS):
            if MEMBERS[symbol] != member:
                continue
            selected, _ = select_freestanding(
                ".extern %s\n" % symbol, "pdp6")
            for dependency in required:
                if all_exports[dependency] not in selected:
                    problems.append("missing transitive selection: " +
                                    symbol + " -> " + dependency)

    if problems:
        for problem in problems:
            print("ERROR: " + problem, file=sys.stderr)
        return 1
    print("PASS: installed freestanding selector: %d exports, %d members, "
          "KCC/GCC core, C-locale, FP36, signed-DF and heap archive parity" %
          (len(all_exports), len(members)))
    return 0


if __name__ == "__main__":
    prefix = os.environ.get("PDP10_PREFIX")
    if not prefix:
        sys.exit("PDP10_PREFIX must identify the installed toolchain")
    sys.exit(audit(Path(prefix)))
