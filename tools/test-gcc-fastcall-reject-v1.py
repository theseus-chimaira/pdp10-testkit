#!/usr/bin/env python3
"""Reject the unimplemented fastcall ABI, never emit placeholder assembly."""
import os
from pathlib import Path
import subprocess
import tempfile

from compiler_negative_policy_v1 import check_gcc_rejection


def main():
    prefix = Path(os.environ["PDP10_PREFIX"])
    gcc = prefix / "bin/pdp10-dec-none-gcc"
    tmp = Path(os.environ.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    cases = (
        "int __attribute__((fastcall)) f(int x) { return x+1; }",
        "extern int __attribute__((fastcall)) f(int); int g(int x) { return f(x); }",
        "typedef int __attribute__((fastcall)) F(int); F *p;",
    )
    count = 0
    with tempfile.TemporaryDirectory(prefix="gcc-fastcall-v1.", dir=tmp) as d:
        src = Path(d) / "probe.c"
        asm = Path(d) / "probe.s"
        for cpu in ("pdp6", "base", "ka10", "ki10", "ks10", "kl10"):
            for opt in ("O0", "O2", "Os"):
                args = [str(gcc), "-march=" + cpu, "-" + opt,
                        "-S", str(src), "-o", str(asm)]
                for case in cases:
                    src.write_text(case + "\n", encoding="ascii")
                    if asm.exists():
                        asm.unlink()
                    result = subprocess.run(args, text=True, capture_output=True,
                                            timeout=30)
                    log = result.stdout + result.stderr
                    assert check_gcc_rejection(result.returncode, log) is None, log
                    assert "fastcall calling convention is not implemented" in log, log
                    assert not asm.exists(), str(asm)
                    count += 1
                src.write_text("int f(int x) { return x+1; }\n", encoding="ascii")
                subprocess.run(args, check=True, timeout=30)
                assert "popj" in asm.read_text(encoding="ascii").lower()
    print("GCC unsupported fastcall: PASS (%d rejections, 18 controls)" % count)


if __name__ == "__main__":
    main()
