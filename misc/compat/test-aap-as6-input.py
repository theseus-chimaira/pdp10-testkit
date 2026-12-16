#!/usr/bin/env python3
"""Check bounded two-pass AS6 line input and unchanged DTBOOT output."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
AAP = Path(os.environ.get("PDP6_AAP_ROOT", str(ROOT.parent / "pdp6")))
TMP = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")


def main():
    TMP.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="aap-as6-input.", dir=TMP) as directory:
        work = Path(directory)
        assembler = os.environ.get("AAP_AS6")
        if assembler is None:
            assembler = str(work / "as6")
            subprocess.run(shlex.split(os.environ.get("CC", "cc")) + [
                "-std=gnu99", "-O2", str(AAP / "tools/as6.c"),
                str(AAP / "tools/pdp6common.c"), "-o", assembler
            ], check=True)
        source = (AAP / "code/dtboot.s").read_bytes()
        fixture = work / "dtboot.s"
        obj = work / "dtboot.rel"

        def assemble(data):
            fixture.write_bytes(data)
            result = subprocess.run(
                [assembler, "-o", str(obj), str(fixture)],
                capture_output=True, check=True, timeout=30)
            return obj.read_bytes(), result.stdout + result.stderr

        reference, log = assemble(source)
        assert b"line too long" not in log, log
        # The 256-byte buffer reserves one byte for the terminating NUL.
        # Long comments exercise both passes without changing guest code.
        for length in (254, 255, 256, 1024):
            actual, log = assemble(b";" + b"X" * (length - 1) + b"\n" + source)
            assert actual == reference, length
            assert (b"line too long" in log) == (length > 255), (length, log)
            print("PASS AS6 input length", length)


if __name__ == "__main__":
    main()
