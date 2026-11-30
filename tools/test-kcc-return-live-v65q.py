#!/usr/bin/env python3
"""Exercise normal-C return proofs, preserved/live ACs and real KOPT replay."""
import argparse
from importlib.machinery import SourceFileLoader
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "misc/kcc-regression"
GEN = SourceFileLoader("gen_v65k", str(ROOT / "tools/test-kcc-finalizer-v65k.py")).load_module()
OPT = SourceFileLoader("opt_v65j", str(ROOT / "tools/test-kcc-finalized-block-v65j.py")).load_module()


def malformed(data):
    """Corrupt the first normal-C POPJ proof, keeping record sizes valid."""
    i = 37
    while i < len(data):
        kind = int.from_bytes(data[i:i+5], "big")
        n = int.from_bytes(data[i+5:i+10], "big")
        # A PCODE record has 17 words; a proved POPJ has offset count 1.
        p = i + 10
        if kind == 6 and n == 17 and int.from_bytes(data[p+25:p+30], "big") == 1:
            # There are no other PCODE offset=1 operands in case zero.
            yield data[:p+25] + (5).to_bytes(5, "big") + data[p+30:]
            yield data[:p+10] + (6).to_bytes(5, "big") + data[p+15:]
            yield data[:p] + (2).to_bytes(5, "big") + data[p+5:]
            return
        i = p + 5*n
    raise AssertionError("return proof not found")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    source = Path(os.environ.get("KCC_SOURCE", Path.home() / "git/kcc")).resolve()
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    cc = os.environ.get("HOSTCC", "cc")
    p10run = Path(os.environ["PDP10_PREFIX"]) / "bin/p10run"
    flags = [cc, "-std=c99", "-funsigned-char", "-DHOST_DAIMOS=1",
             "-DHOST_UNIX=0", "-I" + str(source)]
    with tempfile.TemporaryDirectory(prefix="kcc-return-live-test-v65q.", dir=tmp) as name:
        work = Path(name)
        opt, gen = work / "kopt", work / "kgen"
        subprocess.run(flags + ["-O2", "-DKCC_PHASE_OPT=1", "-DMAXCODE=64",
                       *[str(source / s) for s in OPT.SOURCES],
                       str(FIX / "host-daimos-path-v1.c"), "-o", str(opt)], check=True)
        gflags = flags + ["-DKCC_PHASE_GEN=1", "-DMAXCODE=64"]
        driver = work / "driver.o"
        subprocess.run(gflags + ["-O2", "-Dmain=kcc_unused_main", "-c",
                       str(source / "cc.c"), "-o", str(driver)], check=True)
        subprocess.run(gflags + ["-O0", str(FIX / "kcc-return-live-v65q.c"),
                       str(FIX / "kcc-finalizer-ring-v65k.c"), str(driver),
                       *[str(source / (s + ".c")) for s in GEN.SOURCES],
                       str(FIX / "host-daimos-path-v1.c"), "-o", str(gen)], check=True)
        cases = (2, 3, 4, 5, 6, 8) if args.baseline else range(16)
        for case in cases:
            for optimized in (0, 1):
                tag = "%d-%d" % (case, optimized)
                kp, asm = work / (tag + ".kp"), work / (tag + ".s")
                subprocess.run([str(gen), str(kp), str(case), str(optimized)], check=True)
                subprocess.run([str(opt), str(kp), "-o", str(asm)], check=True)
                output = asm.read_text().split("probe:")[1]
                if not args.baseline and optimized:
                    if case in (0, 1, 12, 13, 14, 15):
                        assert not re.search(r"(?im)^\s*move\s+0?1,0?[23]\s*$", output), output
                    elif case in (2, 4, 5, 6, 7, 8):
                        assert re.search(r"(?im)^\s*move\s+0?1,0?2\s*$", output), output
                    if case == 10:
                        assert re.search(r"(?im)^\s*addi\s+0?3,0?5\s*$", output), output
                    if case == 11:
                        assert re.search(r"(?im)^\s*add\s+0?3,0?2\s*$", output), output
                for cpu in ("pdp6", "ka10", "ki10", "ks10"):
                    result = subprocess.run([str(p10run), "--machine", cpu, "--mode", "deposit",
                        "--start", "1000", "--exec-mode", "step", "--step-limit", "18000000",
                        "--timeout", "30", "--workdir", str(work / (tag + "-" + cpu)),
                        "--name", "probe", "--expect",
                        "__test_exit=1" if args.baseline and optimized else "__test_exit=0",
                        str(FIX / "semantic-crt0.s"), str(asm)],
                        capture_output=True, text=True, timeout=45)
                    assert result.returncode == 0, (tag, cpu, result.stdout, result.stderr, output)
                if case == 0 and optimized and not args.baseline:
                    for j, data in enumerate(malformed(kp.read_bytes())):
                        bad = work / ("bad%d.kp" % j)
                        bad.write_bytes(data)
                        r = subprocess.run([str(opt), str(bad), "-o", str(work / "bad.s")],
                                           capture_output=True, timeout=30)
                        assert r.returncode != 0, j
            print("PASS case %d: both modes, four CPUs%s" %
                  (case, " (baseline defect reproduced)" if args.baseline else ""), flush=True)


if __name__ == "__main__":
    main()
