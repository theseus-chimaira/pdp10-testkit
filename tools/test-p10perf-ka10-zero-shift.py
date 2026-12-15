#!/usr/bin/env python3
"""Check canonical zero-count KA10 shifts and rotates in PCjs."""

import argparse
import os
from pathlib import Path
from p10perf_js_testlib import backend_env, read_profile




def main():
    parser = argparse.ArgumentParser(description=__doc__)
    prefix = Path(os.environ["PDP10_PREFIX"])
    parser.add_argument("--backend", default=str(prefix / "bin/p10run-js"))
    parser.add_argument("--analyzer", default=str(prefix / "bin/p10perf"))
    args = parser.parse_args()
    reg, env = backend_env(args.backend, P10PERF_KA_V1="1")

    def profile(name, source, expected):
        src = reg.fixture(name, source)
        out = reg.run(name, "ka10", "pcjs", src, expected,
                      stop="HALT", env=env)
        return read_profile(args.analyzer, out)

    p = profile("ka10-perf-zero-shift", """
.text
.globl __start
.globl got
.globl got2
__start:
    movei 1,123
    move 2,[0400000000456]
    ash 1,0
    rot 1,0
    lsh 1,0
    ashc 1,0
    rotc 1,0
    lshc 1,0
    movei 3,1
    lsh 1,-1(3)
    lsh 1,1
    lsh 1,-1
    movem 1,got
    movem 2,got2
    jrst 4,0
.data
got: .word 0
got2: .word 0
""", ("got=123", "got2=400000000456"))
    assert p["complete"], p
    for op in ("240", "241", "244", "245", "246"):
        assert p["opcodes"][op] == {
            "intervals": 1, "priced_intervals": 1,
            "nominal_ns": 1620 if op < "244" else 2000}, p
    # Direct and indexed zero, then one left and one right iteration.
    assert p["opcodes"]["242"] == {
        "intervals": 4, "priced_intervals": 4,
        "nominal_ns": 1620 + 1900 + 1770 + 1610}, p

    q = profile("ka10-perf-noncanonical-shift", """
.text
.globl __start
.globl got
__start:
    movei 1,123
    lsh 1,400
    movem 1,got
    jrst 4,0
.data
got: .word 0
""", ("got=123",))
    assert not q["complete"] and q["unpriced_intervals"] == 1, q
    assert q["opcodes"]["242"]["priced_intervals"] == 0, q
    print("KA10 canonical zero shift PASS")


if __name__ == "__main__":
    main()
