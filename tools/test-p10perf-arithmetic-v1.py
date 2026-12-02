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
    env["P10_AAP_INTERLEAVE_V1"] = "0"
    env.pop("P10PERF_AAP_V3", None)
    env.pop("P10PERF_AAP_V1", None)

    # Prior scheduler cost includes the corrected DST19B delay.
    # Preserve the measured change from operand-dependent carry timing.
    for a, b, old, carry_delta in (
        (17, 3, 19870, 3455),
        (-17, 3, 20520, 3355),
        (17, -3, 26470, 21830),
        (-17, -3, 26720, 21800),
        (18, 3, 20220, 3470),
        (-18, 3, 20870, 4080),
        (1, 3, 19820, 2100),
        (-1, 3, 20470, 2700),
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
            "intervals": 1, "ticks": old + carry_delta
        }, (tag, profile)

    # Exactly representable operands, including normalization to zero
    # and the same divide correction path in FDV.
    for i, (op, opcode, a, b, expected, ticks) in enumerate((
        ("fad", "140", 0o201400000000, 0o202400000000, 0o202600000000, 11241),
        ("fsb", "150", 0o202400000000, 0o201400000000, 0o201400000000, 12645),
        ("fmp", "160", 0o201600000000, 0o202400000000, 0o202600000000, 16201),
        ("fdv", "170", 0o202600000000, 0o202400000000, 0o201600000000, 21306),
        ("fdv", "170", -0o202600000000, 0o202400000000, -0o201600000000, 23566),
        ("fad", "140", 0o201400000000, 0o200400000000, 0o201600000000, 11441),
        ("fsb", "150", 0o201400000000, 0o201400000000, 0, 11870),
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
    # Same instruction and memory layout, different carry propagation.
    costs = []
    for tag, a in (("short", 0), ("long", (1 << 30) - 1)):
        source = reg.fixture("add-carry-" + tag + "-v1", """
.text
.globl __start
.globl got
__start:
    move 1,left
    move 2,right
    add 1,2
    movem 1,got
    jrst 4,0
.data
left: .word 0%o
right: .word 1
got: .word 0
""" % a)
        out = reg.run("add-carry-" + tag, "pdp6", "aap", source,
                      ("got=%o" % (a + 1),), stop="HALT", env=env)
        costs.append(perf.read_report(out / "guest.report.txt")
                     ["opcodes"]["270"]["ticks"])
    # Thirty carry stages end at 600 ns + 25 ns pulse + 25 ns
    # completion. No-carry completion is 40 + 25 ns.
    assert costs == [5925, 6510], costs
    assert costs[1] - costs[0] == 650 - 65
    print("PDP-6 arithmetic timing regression: PASS")
    print("Evidence:", reg.WORK)


if __name__ == "__main__":
    main()
