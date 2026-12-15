#!/usr/bin/env python3
"""Replay the original modular multiplication witnesses and lowering checks."""
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = Path(os.environ["PDP10_PREFIX"])
TMP = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
TMP.mkdir(parents=True, exist_ok=True)
WORK = Path(tempfile.mkdtemp(prefix="native-modular-multiply.", dir=TMP))
H = runpy.run_path(str(ROOT / "tools/test-gcc-pdp6-typed-wrap-v142b.py"))
REG = ROOT / "tests/semantic/regression"
SOURCES = (REG / "gcc-pdp6-mul-low-v1438.c",
           REG / "modular-multiply-subtract.c")
PATTERNS = ("pdp10_mul_shift_add_insn", "pdp10_mul_shift_sub_insn")


def run(job):
    source, arch, bits, opt = job
    cell = WORK / ("%s-%s-%d-%s" % (source.stem, arch, bits, opt))
    cell.mkdir()
    asm = cell / "probe.s"
    row = dict(source=source.name, arch=arch, bits=bits, opt=opt, runs=[])
    try:
        with (cell / "compile.log").open("w") as log:
            subprocess.run([PREFIX / "bin/pdp10-dec-none-gcc",
                "-march=" + arch, "-mlong-long-%dbit" % bits, "-" + opt,
                "-std=c99", "-fno-builtin", "-fno-common", "-ffreestanding",
                "-dP", "-S", source, "-o", asm], stdout=log,
                stderr=subprocess.STDOUT, check=True, timeout=60)
        row["assembly_sha256"] = H["sha"](asm)
        text = asm.read_text()
        row["patterns"] = {
            p: text.count("{" + p + "}") +
            text.count("{" + p + "_v" + suffix + "}")
            for p, suffix in zip(PATTERNS, ("1434", "1689"))
        }
        for emu in ("aap", "simh"):
            with (cell / (emu + ".log")).open("w") as log:
                H["guest"](PREFIX, cell, arch, bits, emu, [asm], log)
            report = (cell / emu / "typed-wrap-v142.report.txt").read_text()
            halted = ("termination=HALT\n" in report if emu == "aap"
                      else "HALT instruction" in report)
            if not halted or "result=PASS\n" not in report:
                raise ValueError("missing successful HALT: " + emu)
            row["runs"].append(emu)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        row["error"] = str(exc)
    print(cell.name, "PASS" if len(row["runs"]) == 2 else "FAIL",
          row.get("error", ""), flush=True)
    return row


def main():
    print("Evidence:", WORK, flush=True)
    jobs = [job for source in SOURCES for job in itertools.product(
        (source,), ("base", "pdp6"), (71, 72),
        ("O0", "O1", "O2", "Os") if source == SOURCES[0] else ("O2", "Os"))]
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(run, jobs))
    (WORK / "report.json").write_text(json.dumps(dict(
        sources={p.name:H["sha"](p) for p in SOURCES},
        rows=rows), indent=2) + "\n")
    passed = sum(len(r["runs"]) for r in rows)
    print("%d/%d guest executions PASS" % (passed, 2 * len(jobs)))
    reached = all(any(r["source"] == source.name and
                          r.get("patterns", {}).get(pattern, 0)
                          for r in rows)
                  for source, pattern in zip(SOURCES, PATTERNS))
    print("Both original lowering patterns reached:", reached)
    return int(passed != 2 * len(jobs) or not reached)


if __name__ == "__main__":
    raise SystemExit(main())
