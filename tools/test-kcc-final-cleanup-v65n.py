#!/usr/bin/env python3
"""Run actual KGEN/KOPT branch and identity cases on four CPU models."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile
from importlib.machinery import SourceFileLoader

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "misc/kcc-regression"
GEN = SourceFileLoader("gen_v65k", str(ROOT / "tools/test-kcc-finalizer-v65k.py")).load_module()
OPT = SourceFileLoader("opt_v65j", str(ROOT / "tools/test-kcc-finalized-block-v65j.py")).load_module()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", action="store_true", help="reproduce old live-AC failure")
    args = parser.parse_args()
    source = Path(os.environ.get("KCC_SOURCE", Path.home() / "git/kcc")).resolve()
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    cc = os.environ.get("HOSTCC", "cc")
    p10run = Path(os.environ["PDP10_PREFIX"]) / "bin/p10run"
    flags = [cc, "-std=c99", "-funsigned-char", "-DHOST_DAIMOS=1",
             "-DHOST_UNIX=0", "-I" + str(source)]
    with tempfile.TemporaryDirectory(prefix="kcc-cleanup-test-v65n.", dir=tmp) as name:
        work = Path(name)
        opt, gen = work / "kopt", work / "kgen"
        subprocess.run(flags + ["-O2", "-DKCC_PHASE_OPT=1", "-DMAXCODE=64",
                       *[str(source / s) for s in OPT.SOURCES],
                       str(FIX / "host-daimos-path-v1.c"), "-o", str(opt)], check=True)
        gflags = flags + ["-DKCC_PHASE_GEN=1", "-DMAXCODE=64"]
        driver = work / "driver.o"
        subprocess.run(gflags + ["-O2", "-Dmain=kcc_unused_main", "-c",
                       str(source / "cc.c"), "-o", str(driver)], check=True)
        subprocess.run(gflags + ["-O0", str(FIX / "kcc-final-cleanup-v65n.c"),
                       str(FIX / "kcc-finalizer-ring-v65k.c"), str(driver),
                       *[str(source / (s + ".c")) for s in GEN.SOURCES],
                       str(FIX / "host-daimos-path-v1.c"), "-o", str(gen)], check=True)
        for case in range(3 if args.baseline else 11):
            for optimized in (0, 1):
                tag = "%d-%d" % (case, optimized)
                kp, asm = work / (tag + ".kp"), work / (tag + ".s")
                subprocess.run([str(gen), str(kp), str(case), str(optimized)], check=True)
                subprocess.run([str(opt), str(kp), "-o", str(asm)], check=True)
                output = asm.read_text()
                if optimized:
                    if case < 3:
                        assert bool(re.search(r"(?im)^\s*cam[en]\s", output)) != args.baseline, output
                    elif 3 <= case <= 8:
                        mnemonic = ("aoja", "soja", "jumpn", "jumpe", "aojn", "sojn")[case-3]
                        assert re.search(r"(?im)^\s*" + mnemonic + r"\s", output), output
                    elif case == 9:
                        assert re.search(r"(?im)^\s*move\s+0?3,0?3\s*$", output), output
                    elif case == 10:
                        assert not re.search(r"(?im)^\s*aoja\s", output), output
                for cpu in ("pdp6", "ka10", "ki10", "ks10"):
                    result = subprocess.run([str(p10run), "--machine", cpu, "--mode", "deposit",
                        "--start", "1000", "--exec-mode", "step", "--step-limit", "18000000",
                        "--timeout", "30", "--workdir", str(work / (tag + "-" + cpu)),
                        "--name", "probe", "--expect", "__test_exit=1" if args.baseline and optimized
                        else "__test_exit=0", str(FIX / "semantic-crt0.s"), str(asm)],
                        check=True, timeout=45)
            print("PASS case %d: both modes, four CPUs%s" %
                  (case, " (baseline defect reproduced)" if args.baseline else ""), flush=True)


if __name__ == "__main__":
    main()
