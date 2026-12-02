#!/usr/bin/env python3
"""Verify division, byte phases and BLT accounting on PCjs."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    prefix = Path(os.environ["PDP10_PREFIX"])
    parser.add_argument("--backend", default=str(prefix / "bin/p10run-js-v1"))
    parser.add_argument("--analyzer", default=str(prefix / "bin/p10perf"))
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location(
        "reg", HERE / "test-p10run-backends-v1.py")
    reg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reg)
    env = dict(reg.ENV, P10RUN_JS_RUNNER=args.backend, P10PERF_KA_V1="1")

    def profile(name, source, expected):
        src = reg.fixture(name + "-v2", source)
        out = reg.run(name, "ka10", "pcjs", src, expected, stop="HALT", env=env)
        p = json.loads(subprocess.check_output(
            [args.analyzer, "report", "--json", str(out / "guest.report.txt")],
            text=True))
        assert p["schema"] == "p10perf-ka10-v2", p
        assert p["backend_extra_steps"] == (
            p["indirect_decode_steps"] + p["byte_phase_steps"] +
            p["blt_repeat_steps"]), p
        return p

    d = profile("ka10-perf-division", """
.text
.globl __start
.globl got
.globl rem
.globl got2
.globl got3
__start:
    movei 1,17
    idivi 1,4
    movem 1,got
    movem 2,rem
    movei 3,20
    movei 4,2
    idiv 3,4
    movem 3,got2
    movei 5,0
    movei 6,22
    divi 5,3
    movem 5,got3
    jrst 4,0
.data
got: .word 0
rem: .word 0
got2: .word 0
got3: .word 0
""", ("got=3", "rem=3", "got2=10", "got3=6"))
    assert d["complete"] and d["intervals"] == 12, d
    for op, ns in [("231", 15700), ("230", 16200), ("235", 15400)]:
        assert d["opcodes"][op]["nominal_ns"] == ns, d
    assert d["nominal_ns"] == 63980, d

    # Start with P=36 and S=7, then increment to P=29.
    # A pointer at P=1 wraps to the next word at P=29.
    b = profile("ka10-perf-bytes", """
.text
.globl __start
.globl got
.globl got2
.globl packed
.globl nextword
__start:
    movei 1,101
    idpb 1,ptr
    ldb 2,ptr
    movem 2,got
    movei 1,102
    dpb 1,ptr
    ildb 3,ptr
    movem 3,got2
    ibp ptr2
    movei 1,103
    dpb 1,ptr2
    jrst 4,0
.data
ptr: .word 0440700000000+packed
ptr2: .word 0010700000000+packed
packed: .word 0
nextword: .word 0
got: .word 0
got2: .word 0
""", ("got=101", "got2=0", "packed=410000000000", "nextword=414000000000"))
    assert b["complete"] and b["intervals"] == 11, b
    assert b["byte_phase_steps"] == 5 and b["indirect_decode_steps"] == 0, b
    for op, ns in [("136",10690), ("135",9420), ("137",20540),
                   ("134",8590), ("133",3130)]:
        assert b["opcodes"][op]["nominal_ns"] == ns, b

    t = profile("ka10-perf-blt", """
.text
.globl __start
.globl dst
.globl last
__start:
    movei 1,dst
    hrli 1,src
    blt 1,last
    jrst 4,0
.data
src: .word 1
    .word 2
    .word 3
dst: .word 0
    .word 0
last: .word 0
""", ("dst=1", "last=3"))
    assert t["complete"] and t["intervals"] == 3, t
    assert t["blt_repeat_steps"] == 2 and t["indirect_decode_steps"] == 0, t
    assert t["opcodes"]["251"] == {
        "intervals": 1, "priced_intervals": 1, "nominal_ns": 8800}, t

    fast = profile("ka10-perf-byte-fast", """
.text
.globl __start
.globl got
__start:
    move 4,p
    movei 1,101
    idpb 1,4
    ldb 2,4
    movem 2,got
    jrst 4,0
.data
p: .word 0440700000003
got: .word 0
""", ("got=101",))
    assert fast["complete"] and fast["byte_phase_steps"] == 2, fast
    assert fast["opcodes"]["136"]["nominal_ns"] == 9810, fast
    assert fast["opcodes"]["135"]["nominal_ns"] == 8740, fast

    mixed = profile("ka10-perf-blt-fast", """
.text
.globl __start
.globl got
.globl dst
__start:
    movei 2,7
    movei 3,10
    movei 1,dst
    hrli 1,2
    blt 1,dst+1
    movei 1,4
    hrli 1,dst
    blt 1,5
    movem 5,got
    jrst 4,0
.data
dst: .word 0
     .word 0
got: .word 0
""", ("dst=7", "got=10"))
    assert mixed["complete"] and mixed["blt_repeat_steps"] == 2, mixed
    assert mixed["opcodes"]["251"] == {
        "intervals": 2, "priced_intervals": 2, "nominal_ns": 11680}, mixed

    # Two different failed divides; sticky DCK must not hide a later success.
    e = profile("ka10-perf-divide-failure", """
.text
.globl __start
.globl got
.globl got2
__start:
    movei 1,7
    idivi 1,0
    movem 1,got
    movei 3,2
    movei 4,0
    divi 3,1
    movem 3,got2
    idivi 1,2
    jrst 4,0
.data
got: .word 0
got2: .word 0
""", ("got=7", "got2=2"))
    assert not e["complete"] and e["unpriced_intervals"] == 2, e
    assert e["opcodes"]["231"] == {
        "intervals": 2, "priced_intervals": 1, "nominal_ns": 15700}, e
    print("p10perf-ka10-v2: PASS")


if __name__ == "__main__":
    main()
