#!/usr/bin/env python3
"""Unix directory components must not be interpreted as KCC extensions."""
import os
from pathlib import Path
import subprocess
import tempfile

prefix = Path(os.environ["PDP10_PREFIX"])
compiler = prefix / "bin/kcc"
old = os.environ.get("KCC_PATH_BASELINE")
tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
tmp.mkdir(parents=True, exist_ok=True)

with tempfile.TemporaryDirectory(prefix="kcc-path-v65e.", dir=tmp) as path:
    root = Path(path)
    for name in ("plain", ".hidden", "with.dot"):
        (root / name).mkdir()
        (root / name / "probe.c").write_text(
            "int main(void) { return 7; }\n", encoding="ascii")
    cases = (
        "plain/probe.c", ".hidden/probe.c", "with.dot/probe.c",
        "./plain/probe.c", "plain/../plain/probe.c",
        str(root / ".hidden/probe.c"), str(root / "plain/probe.c"),
        "plain/probe", ".hidden/probe", "with.dot/probe",
    )
    rejected = []
    reference = None
    for case in cases:
        out = root / "probe-out.s"
        args = ["-Pgnu99", "-S", "-v=nostats", "-x=pdp6", "-m=gas",
                "-o", out.name, case]
        if old:
            out.unlink(missing_ok=True)
            result = subprocess.run([old, *args], cwd=root,
                                    capture_output=True, timeout=30)
            if result.returncode or not out.is_file():
                rejected.append(case)
        out.unlink(missing_ok=True)
        result = subprocess.run([str(compiler), *args], cwd=root,
                                capture_output=True, timeout=30)
        assert result.returncode == 0 and out.is_file(), (case, result.stderr)
        assembly = out.read_bytes()
        assert b"main:" in assembly and b"movei\t1,7" in assembly, case
        if reference is None:
            reference = assembly
        assert assembly == reference, case
    for case in ("plain/", ".hidden/", "./"):
        out.unlink(missing_ok=True)
        result = subprocess.run([str(compiler), *args[:-1], case],
                                cwd=root, capture_output=True, timeout=30)
        assert result.returncode != 0 and not out.exists(), case
    if old:
        assert rejected, "baseline failed to reproduce the pathname defect"
        print("Baseline rejected or failed to produce output:", rejected)
    print("PASS: 10 Unix source path forms, 3 missing-module guards")
