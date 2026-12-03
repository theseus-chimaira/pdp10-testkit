#!/usr/bin/env python3
"""Check GCC's compact cost helpers against independent host models."""
import argparse
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "transfer", Path(__file__).with_name("derive-pdp6-transfer-price-v1.py"))
transfer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(transfer)


def operand_time(t, m, kind):
    if kind == 0:
        return m.read(t, 0o1200)
    if kind == 1:
        return m.read(m.read(t, 1) + 100, 0o1200)
    return m.write(m.read(t, 1) + 401, 0o1200)


def expected(index, ind, kind):
    m = transfer.Memory()
    t = 3150 + index
    if ind:
        t = m.read(t, 0 if ind == 1 else 0o1260) + 200
    return operand_time(t, m, kind) - operand_time(3150, transfer.Memory(), kind)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gcc-root", type=Path, default=ROOT.parent / "pdp10-gcc")
    args = parser.parse_args()
    tmp = Path(os.environ.get("TMPDIR") or Path.home() / "tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="gcc-pdp6-cost-model-v7.", dir=tmp) as work:
        exe = Path(work) / "check-v7"
        subprocess.run(["cc", "-std=c99", "-O2", "-iquote", str(args.gcc_root / "gcc/config/pdp10"),
                        str(ROOT / "misc/compat/test-gcc-pdp6-cost-model-v7.c"),
                        "-o", str(exe)], check=True)
        rows = subprocess.check_output([str(exe)], text=True).splitlines()
    seen = set()
    for row in rows:
        index, ind, kind, actual = map(int, row.split("\t"))
        key = index, ind, kind
        if key in seen or not (0 <= index <= 1350 and 0 <= ind < 3 and 0 <= kind < 3):
            raise ValueError("bad cost helper case: %r" % (key,))
        if actual != expected(*key):
            raise ValueError("cost helper mismatch: %r" % (key,))
        seen.add(key)
    if len(seen) != 1351 * 9:
        raise ValueError("incomplete cost helper matrix")
    print("GCC Type 166 v7: 262144 carry witnesses, 1048576 additional carry checks,")
    print("%d memory schedule cases: PASS" % len(seen))


if __name__ == "__main__":
    main()
