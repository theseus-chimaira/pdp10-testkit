#!/usr/bin/env python3
"""Replay existing native-slot and symbolic pointer controls on one compiler.

Reuse the typed-wrap oracle and guest runner. These synthetic pointer
values are never dereferenced; they test target lowering, not defined C
arithmetic outside a live object.
"""
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / "tests/semantic/regression"
PREFIX = Path(os.environ["PDP10_PREFIX"])
TMP = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
TMP.mkdir(parents=True, exist_ok=True)
WORK = Path(tempfile.mkdtemp(prefix="native-pointer-wrap.", dir=TMP))
H = runpy.run_path(str(ROOT / "tools/test-gcc-pdp6-typed-wrap-v142b.py"))
COUNTS = (-34359738368, -262145, -262144, -9, -5, -4, -3, -2, -1,
          0, 1, 2, 3, 4, 5, 9, 262143, 262144, 34359738367)
SYMBOL_COUNTS = (-34359738368, -34359738367, -34359738366, -34359738365,
                 -1048577, -1048576, -1048575, -262145, -262144, -262143,
                 -9, -5, -4, -3, -2, -1, 0, 1, 2, 3, 4, 5, 9,
                 262143, 262144, 262145, 1048575, 1048576, 1048577,
                 34359738364, 34359738365, 34359738366, 34359738367)


def fold_cases():
    """Original fixed-base and runtime-selector input domains."""
    rows = []
    for size, y in itertools.product((9, 16, 18), (0, 1, 262142, 262143)):
        for k in range(1, 36 // size):
            for n in COUNTS:
                row = H["case"]("fold%d_%d_%d" % (size, y, k),
                                size, 0, y, 0, n + k)
                row["count"] = n
                rows.append(row)
    return rows


def fixed_cases():
    """Original known-slot advances, including both Y boundaries."""
    rows = []
    for size in (9, 16, 18):
        for slot, y, k in itertools.product(range(36 // size),
                (0, 1, 100, 262142, 262143), range(1, 36 // size)):
            row = H["case"]("fixed%d_%d_%d" % (size, slot, k),
                            size, slot, y, 0, k)
            row["count"] = 0
            rows.append(row)
    return rows


def symbolic_caller(version, live):
    """Original relocated-symbol checks, including preservation of AC2."""
    functions = [("probe_v1614", 0), ("offset_v1614", 1)]
    if live:
        functions += [("probe_live_v%d" % version, 0),
                      ("offset_live_v%d" % version, 1)]
    rows = [H["case"](name, 9, 0, offset, 0, n)
            for name, offset in functions for n in SYMBOL_COUNTS]
    lines = [".text", ".global main", ".global fail_id",
             ".global symbol_v1614", "main:"]
    for i, row in enumerate(rows, 1):
        lines += [" movei 1,%o" % i, " movem 1,fail_id", " setz 1,",
                  " move 2,[.long 0%012o]" % (row["count"] & H["MASK"]),
                  " pushj 17," + row["function"], " movei 3,symbol_v1614",
                  " addi 3,%o" % (row["expected"] & H["Y"]),
                  " andi 3,0777777", " hrli 3,%o" % (row["expected"] >> 18),
                  " came 1,3", " jrst fail"]
        if "live_" in row["function"]:
            lines += [" move 3,[.long 0%012o]" % (row["count"] & H["MASK"]),
                      " came 3,saved_index", " jrst fail"]
    lines += [" setzm fail_id", " setz 1,", " popj 17,", "fail:",
              " movei 1,1", " popj 17,"]
    if live:
        lines += [".global hold_v%d" % version, "hold_v%d:" % version,
                  " movem 2,saved_index", " popj 17,"]
    lines += [".bss", "saved_index:", ".block 1", "fail_id:", ".block 1",
              "symbol_v1614:", ".block 010"]
    return rows, "\n".join(lines) + "\n"


def main():
    print("Evidence:", WORK, flush=True)
    jobs = []
    sources = {}
    callers = {}
    # Use the old fixture bytes; do not generate or reinterpret their C.
    for name, filename, rows in (
        ("constant", "gcc-pdp6-native-slot-wrap-v1005.c", fold_cases()),
        ("fixed", "gcc-pdp6-known-native-fixed-wrap-v1062.c", fixed_cases()),
        ("runtime", "gcc-pdp6-runtime-native-selector-wrap-v1111.c", fold_cases()),
    ):
        sources[name] = REG / filename
        callers[name] = (rows, H["assembly"](rows))
        jobs += [(name, *profile) for profile in itertools.product(
                 ("base", "pdp6"), (71, 72), ("O0", "O1", "O2", "Os"))]
    # The first four symbolic inputs have identical bytes and identical
    # caller domains. Check equality every run and compile them only once.
    original = REG / "gcc-pdp6-symbolic-native9-v1615.c"
    duplicates = [REG / ("gcc-pdp6-symbolic-native9-v%d.c" % v)
                  for v in (1627, 1635, 1700)]
    for duplicate in duplicates:
        if duplicate.read_bytes() != original.read_bytes():
            raise ValueError("symbolic duplicate changed: " + str(duplicate))
    for name, version in (("symbolic", 1615), ("live-first", 1755),
                          ("live-second", 1768), ("live", 1819)):
        sources[name] = REG / ("gcc-pdp6-symbolic-native9-v%d.c" % version)
        callers[name] = symbolic_caller(version, version != 1615)
        jobs += [(name, *profile) for profile in itertools.product(
                 ("base", "pdp6"), (71, 72), ("O2", "Os"))]
    for name, (_, body) in callers.items():
        (WORK / (name + ".s")).write_text(body, encoding="ascii")

    def run(job):
        name, arch, bits, opt = job
        d = WORK / ("%s-%s-%d-%s" % job)
        d.mkdir()
        asm = d / "probe.s"
        row = dict(fixture=name, arch=arch, bits=bits, opt=opt,
                   cases=len(callers[name][0]), runs=[])
        try:
            with (d / "compile.log").open("w") as log:
                subprocess.run([PREFIX / "bin/pdp10-dec-none-gcc",
                    "-march=" + arch, "-mlong-long-%dbit" % bits, "-" + opt,
                    "-std=c99", "-fno-builtin", "-fno-common", "-ffreestanding",
                    "-S", "-dP", sources[name], "-o", asm],
                    stdout=log, stderr=subprocess.STDOUT, check=True, timeout=60)
            body = asm.read_text()
            row["assembly_sha256"] = H["sha"](asm)
            # Retain the current native O2 reachability obligation from
            # the latest symbolic replay, including canonical MD names.
            if name in ("symbolic", "live-first", "live-second", "live"):
                row["symbolic_patterns"] = sum(body.count("{" + pattern + "}")
                    for pattern in ("pdp10_symbolic_native9_v1744",
                                    "pdp10_symbolic_native9_scratch",
                                    "pdp10_symbolic_native9_destructive"))
                if arch == "pdp6" and opt == "O2" and not row["symbolic_patterns"]:
                    raise ValueError("expected native symbolic lowering not reached")
            for emu in ("aap", "simh"):
                with (d / (emu + ".log")).open("w") as log:
                    H["guest"](PREFIX, d, arch, bits, emu,
                               [asm, WORK / (name + ".s")], log)
                report = (d / emu / "typed-wrap-v142.report.txt").read_text()
                halted = ("termination=HALT\n" in report if emu == "aap"
                          else "HALT instruction" in report)
                if not halted or "result=PASS\n" not in report:
                    raise ValueError("missing successful HALT: " + emu)
                row["runs"].append(emu)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            row["error"] = str(exc)
        print(d.name, "PASS" if len(row["runs"]) == 2 else "FAIL",
              row.get("error", ""), flush=True)
        return row

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(run, jobs))
    evidence = dict(sources={str(p.relative_to(ROOT)): H["sha"](p)
                            for p in list(sources.values()) + duplicates},
                    oracle_sha256=H["sha"](ROOT / "tools/test-gcc-pdp6-typed-wrap-v142b.py"),
                    callers={name: H["sha"](WORK / (name + ".s"))
                             for name in callers}, rows=results)
    (WORK / "report.json").write_text(json.dumps(evidence, indent=2) + "\n")
    passed = sum(len(row["runs"]) for row in results)
    print("%d/%d executions; %d pointer checks PASS" %
          (passed, 2 * len(jobs),
           sum(row["cases"] * len(row["runs"]) for row in results)))
    return int(passed != 2 * len(jobs))


if __name__ == "__main__":
    raise SystemExit(main())
