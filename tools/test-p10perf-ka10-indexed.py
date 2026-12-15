#!/usr/bin/env python3
"""Verify compiler-style indexed KA10 byte pointers in real PCjs runs."""

import argparse
import os
from pathlib import Path
from p10perf_js_testlib import backend_env, read_profile
import subprocess




def main():
    parser = argparse.ArgumentParser(description=__doc__)
    prefix = Path(os.environ["PDP10_PREFIX"])
    parser.add_argument("--backend", default=str(prefix / "bin/p10run-js"))
    parser.add_argument("--analyzer", default=str(prefix / "bin/p10perf"))
    args = parser.parse_args()
    reg, env = backend_env(args.backend, P10PERF_KA_V1="1")

    src = reg.fixture("p10perf-ka10-indexed", """
.text
.globl __start
.globl got_index
.globl got_direct
__start:
    movei 15,byteword
    movei 1,011
    dpb 1,[POINT 9,0(15),8]
    ldb 2,[POINT 9,0(15),8]
    movem 2,got_index
    movei 1,022
    dpb 1,[POINT 9,byteword,8]
    ldb 2,[POINT 9,byteword,8]
    movem 2,got_direct
    jrst 4,0
.data
byteword: .word 0
got_index: .word 0
got_direct: .word 0
""")
    out = reg.run("ka10-perf-indexed", "ka10", "pcjs", src,
                  ("got_index=11", "got_direct=22"), stop="HALT", env=env)
    p = read_profile(args.analyzer, out)
    assert p["complete"] and p["intervals"] == p["priced_intervals"], p
    assert p["opcodes"]["135"]["intervals"] == 2, p
    assert p["opcodes"]["137"]["intervals"] == 2, p
    # Indexed inner byte pointers incur 280 ns beyond direct pointers.
    assert p["opcodes"]["135"]["nominal_ns"] == 2 * 9420 + 280, p
    assert p["opcodes"]["137"]["nominal_ns"] == 2 * 10270 + 280, p

    blt_src = reg.fixture("p10perf-ka10-indexed-blt", """
.text
.globl __start
.globl dst
.globl dst2
.globl last
__start:
    movei 15,dst
    movei 1,dst
    hrli 1,src
    blt 1,2(15)
    jrst 4,0
.data
src: .word 011
     .word 022
     .word 033
dst: .word 0
dst2: .word 0
last: .word 0
""")
    bout = reg.run("ka10-perf-indexed-blt", "ka10", "pcjs",
                   blt_src, ("dst=11", "dst2=22", "last=33"),
                   stop="HALT", env=env)
    b = read_profile(args.analyzer, bout)
    assert b["complete"] and b["opcodes"]["251"] == {
        "intervals": 1, "priced_intervals": 1, "nominal_ns": 9080}, b
    assert b["blt_repeat_steps"] == 2, b

    # A bad index witness, missing witness, and indirect pointer must not
    # be priced. These are unit-level guards, not substitute guest tests.
    module = str(Path(args.backend).resolve().parent / "p10perf-ka10-indexed-byte.cjs")
    check = """
const m = require(process.argv[1]);
const half = 2 ** 18;
const ptr = 27 * 2 ** 30 + 9 * 2 ** 24 + half + 20;
if (m.byteCost(0o137, 40, ptr, ptr, 30, 10) !== 10550 ||
    m.byteCost(0o137, 40, ptr, ptr, 31, 10) !== null ||
    m.byteCost(0o137, 40, ptr, ptr, 30) !== null ||
    m.byteCost(0o137, 40, ptr + 16 * half, ptr + 16 * half, 30, 10) !== null)
    process.exit(1);
"""
    subprocess.run(["node", "-e", check, module], check=True)
    print("KA10 indexed byte-pointer and BLT PASS", out, bout)


if __name__ == "__main__":
    main()
