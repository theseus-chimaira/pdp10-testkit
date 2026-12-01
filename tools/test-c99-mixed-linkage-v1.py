#!/usr/bin/env python3
"""Exercise real GCC/KCC links in both directions with C99 source identity.

Reuse the existing independent same-compiler linkage oracles.  In each
mixed cell, compile each translation unit with its assigned compiler;
do not rename symbols, insert adapters or share compiler-private IR.
"""
import argparse
import concurrent.futures
import csv
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parents[1]
PREFIX = Path(os.environ["PDP10_PREFIX"])
SUPPORT = ROOT / "support"
TOOLS = ROOT / "tools"
UCN = run_path(str(TOOLS / "test-c99-ucn-linkage-v1.py"))
ASCII = run_path(str(TOOLS / "test-c99-identifier-linkage-v1.py"))
INLINE = run_path(str(TOOLS / "test-c99-dual-linkage-v1.py"))
# Every unit can act as caller or provider; both homogeneous-provider
# directions and both heterogeneous-provider directions are required.
MIXES = (("gcc", "kcc", "kcc"), ("kcc", "gcc", "gcc"),
         ("gcc", "gcc", "kcc"), ("kcc", "kcc", "gcc"))
# Both KCC optimization levels and every GCC level are represented.
# This is a paired profile matrix, not a Cartesian product of all flags.
PAIRS = (("-O0", "-n"), ("-O1", "-O"), ("-O2", "-O"), ("-Os", "-n"))
MACHINES = ("pdp6", "ka10", "ki10", "ks10")
PROFILES = ([(m, m) for m in MACHINES] + [(m, "base") for m in MACHINES]
            + [(m, "pdp10") for m in MACHINES[1:]])


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(work, tag, args):
    path = work / (tag + ".log")
    with path.open("w") as log:
        log.write("$ " + " ".join(map(str, args)) + "\n")
        log.flush()
        try:
            result = subprocess.run(list(map(str, args)), cwd=work,
                                    stdout=log, stderr=subprocess.STDOUT,
                                    timeout=60)
            return result.returncode, path
        except subprocess.TimeoutExpired:
            return 124, path
        except OSError as exc:
            log.write(str(exc) + "\n")
            return 127, path


def compile_unit(work, name, compiler, arch, go, ko):
    if compiler == "gcc":
        args = [PREFIX / "bin/pdp10-dec-none-gcc", "-std=c99",
                "-pedantic-errors", "-ffreestanding", go, "-march=" + arch]
    else:
        args = [PREFIX / "bin/kcc", "-Pc99", ko, "-x=" + arch,
                "-m=gas", "-I./"]
    return run(work, name, args + ["-S", name + ".c", "-o", name + ".s"])


def link(work, machine, names, tag):
    return run(work, tag, [
        PREFIX / "bin/p10run", "--machine", machine, "--mode", "deposit",
        "--exec-mode", "step", "--step-limit", "100000000", "--timeout", "18",
        "--workdir", work / tag, "--name", tag, "--expect", "__test_exit=0",
        SUPPORT / "crt0-upstream-v1.s",
        *[work / (name + ".s") for name in names],
        SUPPORT / "exit-v1.s", SUPPORT / "abort-v1.s"])


def cell(base, family, machine, arch, go, ko, mix):
    # Source strings remain identical to the existing linkage suites.
    suite = {"ucn": UCN, "identifier": ASCII, "inline": INLINE}[family]
    units = ("caller", "other", "provider") if family == "inline" else (
        "caller", "left", "right")
    name = "-".join((family, machine, arch, go[1:], ko[1:], *mix))
    work = base / name
    work.mkdir()
    status, negative, log = "pass", "not_applicable", ""
    if family == "inline":
        (work / "inline.h").write_text(suite["HEADER"], encoding="ascii")
    for unit, compiler in zip(units, mix):
        (work / (unit + ".c")).write_text(suite["SOURCES"][unit], encoding="ascii")
        rc, path = compile_unit(work, unit, compiler, arch, go, ko)
        if rc:
            status = "timeout" if rc == 124 else "compile_fail"
            log = str(path)
            break
    if status == "pass":
        rc, path = link(work, machine, units, "valid")
        if rc:
            status = "link_fail" if "link failed" in path.read_text(
                errors="replace") else "run_fail"
            log = str(path)
    if status == "pass" and family == "inline":
        # The duplicate is supplied by the opposite compiler from the
        # real provider, and the missing-provider link retains address use.
        duplicate_compiler = "gcc" if mix[2] == "kcc" else "kcc"
        (work / "duplicate.c").write_text(suite["SOURCES"]["duplicate"],
                                          encoding="ascii")
        rc, path = compile_unit(work, "duplicate", duplicate_compiler, arch, go, ko)
        if rc:
            status, log = "duplicate_compile_fail", str(path)
        else:
            negative = "pass"
            for names, tag, diagnostic in (
                (units[:2], "missing", "undefined symbol: shared"),
                (units + ("duplicate",), "duplicate", "duplicate global: shared"),
            ):
                rc, path = link(work, machine, names, tag)
                output = path.read_text(errors="replace")
                if not (0 < rc < 124 and "link failed" in output and diagnostic in output):
                    status, negative, log = tag + "_not_rejected", "fail", str(path)
                    break
    sources = [digest(work / (u + ".c")) if (work / (u + ".c")).is_file()
               else "" for u in units]
    assembly = [digest(work / (u + ".s")) if (work / (u + ".s")).is_file()
                else "" for u in units]
    return (family, machine, arch, go, ko, *mix, status, negative,
            *sources, *assembly, log)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path)
    parser.add_argument("--jobs", type=int, default=8)
    parser.add_argument("--family", choices=("all", "ucn", "identifier", "inline"),
                        default="all")
    args = parser.parse_args()
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    base = args.out_dir or Path(tempfile.mkdtemp(prefix="c99-mixed-linkage-v1.", dir=tmp))
    base.mkdir(parents=True, exist_ok=True)
    families = ("ucn", "identifier", "inline") if args.family == "all" else (args.family,)
    jobs = [(base, f, m, a, g, k, mix) for f in families for m, a in PROFILES
            for g, k in (PAIRS if f == "ucn" else (PAIRS[0], PAIRS[2]))
            for mix in MIXES]
    with (base / "results.tsv").open("x") as out, concurrent.futures.ThreadPoolExecutor(
            max_workers=args.jobs) as pool:
        wr = csv.writer(out, delimiter="\t", lineterminator="\n")
        wr.writerow(("family", "machine", "arch", "gcc_opt", "kcc_opt",
                     "caller_compiler", "second_compiler", "provider_compiler",
                     "status", "negative", "caller_source_sha256",
                     "second_source_sha256", "provider_source_sha256",
                     "caller_asm_sha256", "second_asm_sha256",
                     "provider_asm_sha256", "failure_log"))
        passed = 0
        for row in pool.map(lambda x: cell(*x), jobs):
            wr.writerow(row)
            out.flush()
            passed += row[8] == "pass"
            if row[8] != "pass":
                print("FAIL", *row[:10], row[-1], flush=True)
        print("%d/%d mixed linkage profiles passed; evidence: %s" %
              (passed, len(jobs), base), flush=True)
    return int(passed != len(jobs))


if __name__ == "__main__":
    raise SystemExit(main())
