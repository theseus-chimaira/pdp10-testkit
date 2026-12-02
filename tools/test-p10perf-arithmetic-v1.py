#!/usr/bin/env python3
"""Check signed divide and floating-point timing paths on the PDP-6.

The timing values are exact scheduler regression baselines, not physical
instruction-time measurements. See DEC F-67, vol. 2, figures 6-22--6-27.
"""
import argparse
import importlib.util
from importlib.machinery import SourceFileLoader
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
MASK = (1 << 36) - 1


def load(name, path):
    spec = importlib.util.spec_from_loader(name, SourceFileLoader(name, str(path)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    prefix = Path(os.environ["PDP10_PREFIX"])
    parser.add_argument("--backend", default=str(prefix / "bin/pdp6-aap-batch-v1"))
    parser.add_argument("--analyzer", default=str(prefix / "bin/p10perf"))
    args = parser.parse_args()
    reg = load("reg", HERE / "test-p10run-backends-v1.py")
    perf = load("perf", args.analyzer)
    env = dict(reg.ENV, P10RUN_NATIVE_RUNNER=args.backend, P10PERF_AAP_V2="1")
    env.pop("P10PERF_AAP_V1", None)

    # DST19 -> DST19B adds 50 ns for the negative-dividend path.
    # Preserve the pre-correction baseline explicitly for verification.
    for a, b, old in (
        (17, 3, 19870), (-17, 3, 20470),
        (17, -3, 26470), (-17, -3, 26670),
        (18, 3, 20220), (-18, 3, 20820),
        (1, 3, 19820), (-1, 3, 20420),
    ):
        q = abs(a) // abs(b) * (-1 if (a < 0) != (b < 0) else 1)
        remainder = a - q * b
        tag = "idiv-%d-%d" % (a, b)
        source = reg.fixture(tag + "-timing-v1", """
.text
.globl __start
.globl quot
.globl rem
__start:
    move 1,dividend
    idiv 1,divisor
    movem 1,quot
    movem 2,rem
    jrst 4,0
.data
dividend: .word 0%o
divisor: .word 0%o
quot: .word 0
rem: .word 0
""" % (a & MASK, b & MASK))
        out = reg.run(tag, "pdp6", "aap", source,
                      ("quot=%o" % (q & MASK), "rem=%o" % (remainder & MASK)),
                      stop="HALT", env=env)
        profile = perf.read_report(out / "guest.report.txt")
        assert profile["opcodes"]["230"] == {
            "intervals": 1, "ticks": old + (50 if a < 0 else 0)
        }, (tag, profile)

    # Exactly representable operands, including normalization to zero
    # and the same divide correction path in FDV.
    for i, (op, opcode, a, b, expected, ticks) in enumerate((
        ("fad", "140", 0o201400000000, 0o202400000000, 0o202600000000, 11226),
        ("fsb", "150", 0o202400000000, 0o201400000000, 0o201400000000, 11975),
        ("fmp", "160", 0o201600000000, 0o202400000000, 0o202600000000, 15801),
        ("fdv", "170", 0o202600000000, 0o202400000000, 0o201600000000, 20101),
        ("fdv", "170", -0o202600000000, 0o202400000000, -0o201600000000, 20701 + 50),
        ("fad", "140", 0o201400000000, 0o200400000000, 0o201600000000, 11426),
        ("fsb", "150", 0o201400000000, 0o201400000000, 0, 11200),
    )):
        tag = "float-%s-%d" % (op, i)
        source = reg.fixture(tag + "-timing-v1", """
.text
.globl __start
.globl got
__start:
    move 1,left
    %s 1,right
    movem 1,got
    jrst 4,0
.data
left: .word 0%o
right: .word 0%o
got: .word 0
""" % (op, a & MASK, b & MASK))
        out = reg.run(tag, "pdp6", "aap", source, ("got=%o" % (expected & MASK),),
                      stop="HALT", env=env)
        profile = perf.read_report(out / "guest.report.txt")
        assert profile["opcodes"][opcode] == {
            "intervals": 1, "ticks": ticks
        }, (tag, profile)
    print("PDP-6 arithmetic timing regression: PASS")
    print("Evidence:", reg.WORK)


if __name__ == "__main__":
    main()
