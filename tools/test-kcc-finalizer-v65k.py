#!/usr/bin/env python3
"""Exercise the actual KGEN ring and PCODE serializer, including overflow."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "misc/kcc-regression"
SOURCES = ("ccasmb cccreg cccse ccdata ccdbug ccerr cceval ccgen ccgen1 "
           "ccgen2 ccgswi ccjskp ccnode ccreg ccsym cctype ccopt ccoututil "
           "cckpwrite cckpout cckirread ccvla cckpread").split()


def main():
    source = Path(os.environ.get("KCC_SOURCE", Path.home() / "git/kcc")).resolve()
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    cc = os.environ.get("HOSTCC", "cc")
    with tempfile.TemporaryDirectory(prefix="kcc-finalizer-test-v65k.", dir=tmp) as name:
        work = Path(name)
        for ring in (64, 16):
            flags = [cc, "-std=c99", "-O0", "-funsigned-char", "-DHOST_DAIMOS=1",
                     "-DHOST_UNIX=0", "-DKCC_PHASE_GEN=1", "-DMAXCODE=%d" % ring,
                     "-I" + str(source)]
            driver = work / "driver.o"
            subprocess.run(flags + ["-O2", "-Dmain=kcc_unused_main", "-c", str(source / "cc.c"),
                                    "-o", str(driver)], check=True)
            exe = work / "finalizer"
            subprocess.run(flags + [str(FIX / "kcc-finalizer-v65k.c"),
                                    str(FIX / "kcc-finalizer-ring-v65k.c"), str(driver),
                                    *[str(source / (s + ".c")) for s in SOURCES],
                                    str(FIX / "host-daimos-path-v1.c"), "-o", str(exe)], check=True)
            subprocess.run([str(exe), str(work / "stream.kp")], cwd=work, check=True, timeout=30)
            print("PASS ring %d" % ring, flush=True)


if __name__ == "__main__":
    main()
