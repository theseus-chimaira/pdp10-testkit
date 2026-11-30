#!/usr/bin/env python3
"""Check finalized TRNA elimination on real KOPT output and guest execution."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "misc/kcc-regression"
SOURCES = "cckopt.c cckpread.c ccout.c ccoututil.c ccdata.c ccerr.c ccasmb.c".split()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=int, action="append", choices=range(11))
    args = parser.parse_args()
    source = Path(os.environ.get("KCC_SOURCE", Path.home() / "git/kcc")).resolve()
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    cc = os.environ.get("HOSTCC", "cc")
    p10run = Path(os.environ["PDP10_PREFIX"]) / "bin/p10run"
    flags = [cc, "-std=c99", "-O2", "-funsigned-char", "-DHOST_DAIMOS=1",
             "-DHOST_UNIX=0", "-I" + str(source)]
    with tempfile.TemporaryDirectory(prefix="kcc-trna-test-v65m.", dir=tmp) as name:
        work = Path(name)
        writer = work / "writer"
        opt = work / "kopt"
        subprocess.run(flags + [str(FIX / "kcc-trna-v65m.c"),
                       str(source / "cckpwrite.c"), "-o", str(writer)], check=True)
        subprocess.run(flags + ["-DKCC_PHASE_OPT=1", "-DMAXCODE=64",
                       *[str(source / s) for s in SOURCES],
                       str(FIX / "host-daimos-path-v1.c"), "-o", str(opt)], check=True)
        for test in args.case if args.case is not None else range(11):
            for optimize in (0, 1):
                tag = "%d-%d" % (test, optimize)
                kp = work / (tag + ".kp")
                asm = work / (tag + ".s")
                subprocess.run([str(writer), str(kp), str(test), str(optimize)], check=True)
                subprocess.run([str(opt), str(kp), "-o", str(asm)], check=True)
                output = asm.read_text()
                trna = len(re.findall(r"(?im)^\s*trna\s", output))
                # v26 retains enough of a capacity-only drain to prove
                # the previously split TRNA/target (and skipped SKIPA).
                version = int.from_bytes(kp.read_bytes()[7:12], "big")
                eliminated = test < 3 or (version >= 26 and test in (6, 7))
                assert trna == (0 if optimize and eliminated else 1), (tag, output)
                for cpu in ("pdp6", "ka10", "ki10", "ks10"):
                    subprocess.run([str(p10run), "--machine", cpu, "--mode", "deposit",
                                    "--start", "1000", "--exec-mode", "step", "--step-limit", "18000000",
                                    "--timeout", "30", "--workdir", str(work / (tag + "-" + cpu)),
                                    "--name", "probe", "--expect", "__test_exit=0",
                                    str(FIX / "semantic-crt0.s"), str(asm)],
                                   check=True, timeout=45)
            print("PASS case %d: optimized/unoptimized, four CPUs" % test, flush=True)


if __name__ == "__main__":
    main()
