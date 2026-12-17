#!/usr/bin/env python3
"""Verify division, byte phases and BLT accounting on PCjs."""
import argparse
import os
from pathlib import Path
from p10perf_js_testlib import backend_env, read_profile
from p10perf_ka10_fixtures import (BYTE_SOURCE, BYTE_CHECKS,
                                  BYTE_FAST_SOURCE, BYTE_FAST_CHECKS,
                                  DIVIDE_MODES_SOURCE, DIVIDE_MODES_CHECKS,
                                  integer_mode_fixtures, double_shift_fixtures)



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    prefix = Path(os.environ["PDP10_PREFIX"])
    parser.add_argument("--backend", default=str(prefix / "bin/p10run-js"))
    parser.add_argument("--analyzer", default=str(prefix / "bin/p10perf"))
    args = parser.parse_args()
    reg, env = backend_env(args.backend, P10PERF_KA_V1="1")

    def profile(name, source, expected):
        src = reg.fixture(name, source)
        out = reg.run(name, "ka10", "pcjs", src, expected, stop="HALT", env=env)
        p = read_profile(args.analyzer, out)
        assert p["schema"] == "p10perf-ka10-v2", p
        assert p["backend_extra_steps"] == (
            p["indirect_decode_steps"] + p["byte_phase_steps"] +
            p["blt_repeat_steps"]), p
        return p

    d = profile("ka10-perf-division", DIVIDE_MODES_SOURCE, DIVIDE_MODES_CHECKS)
    assert d["complete"] and d["intervals"] == 12, d
    for op, ns in [("231", 15700), ("230", 16200), ("235", 15400)]:
        assert d["opcodes"][op]["nominal_ns"] == ns, d
    assert d["nominal_ns"] == 63980, d

    # Start with P=36 and S=7, then increment to P=29.
    # A pointer at P=1 wraps to the next word at P=29.
    b = profile("ka10-perf-bytes", BYTE_SOURCE, BYTE_CHECKS)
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

    fast = profile("ka10-perf-byte-fast", BYTE_FAST_SOURCE, BYTE_FAST_CHECKS)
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
    semantic_env = dict(env, P10PERF_KA_V1="0")
    for name, source, checks in (*integer_mode_fixtures(reg), *double_shift_fixtures(reg)):
        for backend in ("simh", "pcjs"):
            reg.run(name + "-" + backend, "ka10", backend, source, checks,
                    extra=("--step-limit", "600"),
                    stop="HALT" if backend == "pcjs" else None, env=semantic_env)
    print("p10perf-ka10-division-byte-blt: PASS")


if __name__ == "__main__":
    main()
