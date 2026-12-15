#!/usr/bin/env python3
"""Replay existing frame-object regressions and their lowering reachability.

The equivalent renamed variants are compiled too. Reuse an execution
only if the complete emitted assembly agrees after the explicit symbol
renames and removal of compiler annotation comments. Otherwise execute
the distinct result. No historical compiler-pair result is overwritten.
"""
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = Path(os.environ["PDP10_PREFIX"])
TMP = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
TMP.mkdir(parents=True, exist_ok=True)
WORK = Path(tempfile.mkdtemp(prefix="native-frame-address.", dir=TMP))
H = runpy.run_path(str(ROOT / "tools/test-gcc-pdp6-typed-wrap-v142b.py"))
VERSIONS = (1675, 1701, 1708, 1769, 1820)
SOURCES = {v: ROOT / ("tests/semantic/regression/gcc-pdp6-frame-native9-v%d.c" % v)
           for v in VERSIONS}


def normalized_source(text):
    return re.sub(r"_v(?:1708|1769|1820)\b", "_frame", text)


def normalized_assembly(text):
    # These numeric-only fixtures contain no strings or quoted semicolons.
    # Annotation comments emitted by -dP are not assembler instructions.
    lines = [line.split(";", 1)[0].strip() for line in text.splitlines()]
    return normalized_source("\n".join(line for line in lines if line))


def run(profile):
    arch, bits, opt = profile
    d = WORK / ("%s-%d-%s" % profile)
    d.mkdir()
    results = []
    executed = {}
    for version, source in SOURCES.items():
        cell = d / source.stem
        cell.mkdir()
        asm = cell / "frame.s"
        row = dict(source=source.name, profile=profile, runs=[])
        try:
            with (cell / "compile.log").open("w") as log:
                subprocess.run([PREFIX / "bin/pdp10-dec-none-gcc",
                    "-march=" + arch, "-mlong-long-%dbit" % bits, "-" + opt,
                    "-std=c99", "-fno-builtin", "-fno-common", "-ffreestanding",
                    "-S", "-dP", source, "-o", asm],
                    stdout=log, stderr=subprocess.STDOUT, check=True, timeout=60)
            body = asm.read_text()
            row["assembly_sha256"] = H["sha"](asm)
            row["frame_patterns"] = sum(body.count("{" + p + "}")
                for p in ("pdp10_frame_native9", "pdp10_frame_native9_v1666"))
            row["dead_patterns"] = sum(body.count("{" + p + "}")
                for p in ("pdp10_frame_native9_dead",
                          "pdp10_frame_native9_dead_v1892"))
            if not row["frame_patterns"] + row["dead_patterns"]:
                raise ValueError("frame lowering not reached")
            if version == 1820 and not row["dead_patterns"]:
                raise ValueError("latest destructive frame lowering not reached")
            # Only the three explicitly compared equivalent source
            # variants may reuse a previous execution.
            key = normalized_assembly(body)
            if version in (1708, 1769, 1820) and key in executed:
                row["same_assembly_as"] = executed[key]
            else:
                for emu in ("aap", "simh"):
                    with (cell / (emu + ".log")).open("w") as log:
                        H["guest"](PREFIX, cell, arch, bits, emu, [asm], log)
                    report = (cell / emu / "typed-wrap-v142.report.txt").read_text()
                    halted = ("termination=HALT\n" in report if emu == "aap"
                              else "HALT instruction" in report)
                    if not halted or "result=PASS\n" not in report:
                        raise ValueError("missing successful HALT: " + emu)
                    row["runs"].append(emu)
                if version in (1708, 1769, 1820):
                    executed[key] = source.name
            row["pass"] = True
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            row["error"] = str(exc)
            row["pass"] = False
        results.append(row)
        print(d.name, source.name,
              "PASS" if row["pass"] else "FAIL",
              row.get("same_assembly_as", row.get("error", "")), flush=True)
    return results


def main():
    print("Evidence:", WORK, flush=True)
    latest = normalized_source(SOURCES[1820].read_text())
    for version in (1708, 1769):
        if normalized_source(SOURCES[version].read_text()) != latest:
            raise ValueError("previously equivalent frame source changed")
    profiles = list(itertools.product(("base", "pdp6"), (71, 72), ("O2", "Os")))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = [row for group in pool.map(run, profiles) for row in group]
    (WORK / "report.json").write_text(json.dumps(dict(
        sources={p.name: H["sha"](p) for p in SOURCES.values()},
        rows=results), indent=2) + "\n")
    print("%d/%d source/profile cells PASS; %d guest executions; "
          "%d equivalent assembly cells reused" %
          (sum(r["pass"] for r in results), len(results),
           sum(len(r["runs"]) for r in results),
           sum("same_assembly_as" in r for r in results)))
    return int(not all(r["pass"] for r in results))


if __name__ == "__main__":
    raise SystemExit(main())
