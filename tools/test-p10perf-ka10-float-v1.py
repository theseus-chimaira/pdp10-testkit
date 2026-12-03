#!/usr/bin/env python3
"""Verify operand-dependent KA10 floating timing against executed words."""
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

    def run(name, source, expected):
        path = reg.fixture(name + "-v1", source)
        out = reg.run(name, "ka10", "pcjs", path, expected, stop="HALT", env=env)
        return json.loads(subprocess.check_output(
            [args.analyzer, "report", "--json", str(out / "guest.report.txt")],
            text=True))

    p = run("ka10-perf-float", """
.text
.globl __start
.globl sum
.globl diff
.globl round
.globl product
.globl quotient
.globl scaled
.globl immediate
__start:
    move 1,one
    fad 1,quarter
    movem 1,sum
    fsb 1,one
    movem 1,diff
    move 1,one
    fadr 1,tiny
    movem 1,round
    move 1,onehalf
    fmp 1,onehalf
    movem 1,product
    move 1,onehalf
    fdv 1,one
    movem 1,quotient
    movei 1,1
    fsc 1,233
    movem 1,scaled
    move 1,one
    fadri 1,200400
    movem 1,immediate
    jrst 4,0
.data
one: .word 0201400000000
quarter: .word 0177400000000
tiny: .word 0146400000000
onehalf: .word 0201600000000
sum: .word 0
diff: .word 0
round: .word 0
product: .word 0
quotient: .word 0
scaled: .word 0
immediate: .word 0
""", ("sum=201500000000", "diff=177400000000",
      "round=201400000001", "product=202440000000",
      "quotient=201600000000", "scaled=201400000000",
      "immediate=201600000000"))
    assert p["complete"] and p["intervals"] == 20, p
    # FAD: D=2; FSB: D=0, N=2; FADR: D=27, round;
    # FMP: two multiplier transitions, no normalization;
    # FDV: normalized; FSC: 26 left shifts; FADRI: D=1.
    for op, ns in [("140",4760), ("150",5140), ("144",9470),
                   ("160",8730), ("170",14100), ("132",9250), ("145",3850)]:
        assert p["opcodes"][op] == {
            "intervals": 1, "priced_intervals": 1, "nominal_ns": ns}, p

    q = run("ka10-perf-float-unpriced", """
.text
.globl __start
.globl got
.globl got2
.globl got3
__start:
    move 1,one
    fmpr 1,one
    movem 1,got
    move 1,onehalf
    fsbr 1,one
    movem 1,got2
    move 1,one
    fdv 1,zero
    movem 1,got3
    jrst 4,0
.data
one: .word 0201400000000
onehalf: .word 0201600000000
zero: .word 0
got: .word 0
got2: .word 0
got3: .word 0
""", ("got=201400000000", "got2=200400000000", "got3=201400000000"))
    # Float v2 includes the normal single product normalization step.
    # Rounded subtraction with left normalization and divide by zero
    # still require their own timing evidence.
    assert not q["complete"] and q["unpriced_intervals"] == 2, q
    assert q["opcodes"]["164"]["nominal_ns"] == 8730, q
    print("p10perf-ka10-float-v1: PASS")


if __name__ == "__main__":
    main()
