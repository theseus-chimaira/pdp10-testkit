#!/usr/bin/env python3
"""Check target pruning while retaining POSIX cross-compiler hosts."""
import os
from pathlib import Path
import subprocess

ROOT = Path(os.environ.get("PDP10_GCC_REPO", Path.home() / "git/pdp10-gcc"))
SCRIPT = r'''
srcdir=$1
gas_flag=yes
gnu_ld_flag=no
enable_threads_flag=no
for machine in "$2" "$2" "$3"; do
    . "$srcdir/config.gcc"
done
test "$tm_file" = "pdp10/gas.h pdp10/none.h pdp10/pdp10.h"
test "$build_xm_defines" = POSIX
test "$host_xm_defines" = POSIX
'''


def main():
    assert sorted(p.name for p in (ROOT / "gcc/config").iterdir()
                  if p.is_dir()) == ["pdp10"]
    hosts = ("x86_64-pc-linux-gnu", "aarch64-unknown-linux-gnu",
             "arm-unknown-linux-gnueabi", "mips64-unknown-openbsd7.8",
             "x86_64-unknown-openbsd8.0")
    for host in hosts:
        subprocess.run(["sh", "-ec", SCRIPT, "sh", str(ROOT / "gcc"),
                        host, "pdp10-dec-none"], check=True)
    for target in ("arm-none-eabi", "x86_64-pc-linux-gnu"):
        assert subprocess.run(
            ["sh", "-ec", SCRIPT, "sh", str(ROOT / "gcc"), hosts[0],
             target]).returncode != 0
    print("PASS: PDP-10-only backend, five host aliases, two rejected targets")


if __name__ == "__main__":
    main()
