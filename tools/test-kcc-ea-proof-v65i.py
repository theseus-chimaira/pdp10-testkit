#!/usr/bin/env python3
"""Execute full-word address arithmetic and defined word-pointer controls."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "misc/kcc-regression"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path)
    parser.add_argument("--borrow-only", action="store_true")
    args = parser.parse_args()
    bin_dir = Path(os.environ["PDP10_PREFIX"]) / "bin"
    compiler = (args.compiler or bin_dir / "kcc").resolve()
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    failures = 0
    passed = 0
    with tempfile.TemporaryDirectory(prefix="kcc-ea-proof-test-v65i.", dir=tmp) as name:
        work = Path(name)
        for borrow_only in ((True,) if args.borrow_only else (False, True)):
            for cpu in ("pdp6", "ka10", "ki10", "ks10"):
                for opt in ("-O", "-n"):
                    for mode in ("gnu89", "gnu99"):
                        tag = ("borrow-" if borrow_only else "full-") + cpu + "-" + mode + "-" + opt[1:]
                        asm = work / (tag + ".s")
                        subprocess.run([str(compiler), "-S", "-v=nostats", "-m=gas",
                                        "-x=" + cpu, "-P" + mode, opt,
                                        *(["-DEA_BORROW_ONLY=1"] if borrow_only else []),
                                        "-o", str(asm),
                                        str(FIX / "kcc-ea-proof-v65i.c")],
                                       cwd=work, check=True, timeout=30)
                        run = subprocess.run([str(bin_dir / "p10run"), "--machine", cpu,
                            "--mode", "deposit", "--start", "1000", "--exec-mode", "step",
                            "--step-limit", "18000000", "--timeout", "30", "--workdir",
                            str(work / tag), "--name", "probe", "--expect", "__test_exit=0",
                            str(FIX / "semantic-crt0.s"), str(asm)], cwd=work,
                            capture_output=True, text=True, timeout=45)
                        if run.returncode:
                            failures += 1
                            print(tag + ": FAIL\n" + run.stdout + run.stderr, flush=True)
                        else:
                            passed += 1
                            print(tag + ": PASS", flush=True)
    print("%d passed, %d failed" % (passed, failures))
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
