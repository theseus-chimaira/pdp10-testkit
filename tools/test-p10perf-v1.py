#!/usr/bin/env python3
"""Verify the bounded-memory AAP aggregate profiling and report reader."""
import argparse
import importlib.util
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", default=str(
        Path(os.environ["PDP10_PREFIX"]) / "bin/pdp6-aap-batch-v1"))
    parser.add_argument("--analyzer", default=str(
        Path(os.environ["PDP10_PREFIX"]) / "bin/p10perf"))
    args = parser.parse_args()
    reg = load("reg", HERE / "test-p10run-backends-v1.py")
    # Installed p10perf is an extensionless Python script.
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader(
        "perf", SourceFileLoader("perf", args.analyzer))
    perf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(perf)
    env = dict(reg.ENV, P10RUN_NATIVE_RUNNER=args.backend, P10PERF_AAP_V1="1")
    env["P10_AAP_INTERLEAVE_V1"] = "0"
    env.pop("P10PERF_AAP_V3", None)
    env.pop("P10PERF_AAP_V2", None)
    plain = dict(env)
    plain.pop("P10PERF_AAP_V1")
    source = reg.fixture("p10perf-loop-v1", """
.text
.globl __start
.globl got
__start:
    movei 1,3
loop:
    addi 2,7
    sojg 1,loop
    movem 2,got
    jrst 4,0
.data
got: .word 0
""")
    def run(tag, src, expected, e=env, **kwargs):
        out = reg.run(tag, "pdp6", "aap", src, expected,
                      env=e, **kwargs)
        return out / "guest.report.txt"

    first = run("p10perf-first", source, ("got=25",), stop="HALT")
    second = run("p10perf-repeat", source, ("got=25",), stop="HALT")
    off = run("p10perf-off", source, ("got=25",), plain, stop="HALT")
    a = perf.read_report(first)
    assert a == perf.read_report(second)
    assert a["intervals"] == 8 and a["ticks"] == 40700
    assert a["opcodes"]["271"] == {"intervals": 3, "ticks": 14607}
    assert a["opcodes"]["367"]["intervals"] == 3
    assert "P10PERF_" not in off.read_text()
    assert (first.parent / "guest.dxr").read_bytes() == (
        off.parent / "guest.dxr").read_bytes()

    xct = reg.fixture("p10perf-xct-v1", """
.text
.globl __start
.globl got
__start:
    movei 2,1
    xct nested
    movem 2,got
    jrst 4,0
nested:
    xct target
target:
    addi 2,2
.data
got: .word 0
""")
    nested = perf.read_report(run("p10perf-xct", xct, ("got=3",), stop="HALT"))
    assert nested["intervals"] == 3
    assert nested["dispatches_including_halt_and_xct"] == 6
    assert nested["opcodes"]["256"]["intervals"] == 1
    assert "271" not in nested["opcodes"]

    # The fixture below uses a direct pointer construction rather than
    # depending on assembler-specific packed address relocations.
    blt = reg.fixture("p10perf-blt-v2", """
.text
.globl __start
.globl got
.globl last
__start:
    hrli 1,src
    hrri 1,got
    blt 1,last
    jrst 4,0
.data
src: .word 7
     .word 011
     .word 013
got: .word 0
     .word 0
last: .word 0
""")
    transfer = perf.read_report(run("p10perf-blt", blt,
                                    ("got=7", "last=13"), stop="HALT"))
    assert transfer["intervals"] == 3
    assert transfer["opcodes"]["251"]["intervals"] == 1

    limit = run("p10perf-limit", source, ("got=0",), result=124,
                stop="STEP_LIMIT", extra=("--step-limit", "1"))
    original = first.read_text()
    for i, bad in enumerate((
        original.replace("result=PASS", "result=FAIL"),
        original.replace("P10PERF_END_V1", ""),
        original.replace("271 3 14607", "271 4 14607"),
        original.replace("P10PERF_END_V1", "P10PERF_OP_V1 271 3 14607\nP10PERF_END_V1"),
        original.replace("P10PERF_END_V1", "P10PERF_INVALID_V1 ERROR\nP10PERF_END_V1"),
        limit.read_text(), off.read_text(),
    )):
        path = reg.WORK / ("invalid-profile-v1-%d.txt" % i)
        path.write_text(bad)
        try:
            perf.read_report(path)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid profile accepted: %d" % i)

    def cli(*argv, expected=0):
        proc = subprocess.run([sys.executable, args.analyzer, *map(str, argv)],
                              text=True, capture_output=True)
        assert proc.returncode == expected, proc
        return proc.stdout

    cli("compare", first, second, "--same-workload")
    cli("compare", first, second, expected=2)
    regressed = reg.WORK / "slower-profile-v1.txt"
    regressed.write_text(original.replace("8 40700", "8 40701")
                         .replace("201 1 3971", "201 1 3972"))
    cli("compare", first, regressed, "--same-workload", expected=1)
    cli("compare", first, regressed, "--same-workload", "--max-regression-pct", "1")
    other = reg.WORK / "other-model-v1.txt"
    other.write_text(original.replace(a["model"], "0" * 64))
    cli("compare", first, other, "--same-workload", expected=2)
    reference = cli("reference").splitlines()
    assert len(reference) == 24
    assert "block_transfer\t1.5+0.8*n\t2.4+1.2*n" in reference
    # Configuration is part of the timing model, not a comparable
    # compiler optimization. Execute the same image in both modes.
    interleave = dict(env, P10_AAP_INTERLEAVE_V1="1")
    alt = run("p10perf-interleave", source, ("got=25",), interleave,
              stop="HALT")
    again = run("p10perf-interleave-repeat", source, ("got=25",),
                interleave, stop="HALT")
    b = perf.read_report(alt)
    assert b == perf.read_report(again)
    assert b["model"] != a["model"]
    assert b["intervals"] == a["intervals"] and b["ticks"] < a["ticks"]
    assert {k: v["intervals"] for k, v in b["opcodes"].items()} == {
        k: v["intervals"] for k, v in a["opcodes"].items()}
    assert (alt.parent / "guest.dxr").read_bytes() == (
        first.parent / "guest.dxr").read_bytes()
    cli("compare", alt, again, "--same-workload")
    cli("compare", first, alt, "--same-workload", expected=2)
    run("p10perf-interleave-blt", blt, ("got=7", "last=13"),
        interleave, stop="HALT")
    invalid = subprocess.run(
        [args.backend, str(first.parent / "guest-batch-v1.txt")],
        env=dict(env, P10_AAP_INTERLEAVE_V1="invalid"),
        capture_output=True, text=True)
    assert invalid.returncode == 125 and "invalid P10_AAP_INTERLEAVE_V1" in invalid.stderr
    print("Sequential core loop, normal/interleaved ticks:",
          a["ticks"], b["ticks"])
    print("p10perf aggregate regression: PASS")
    print("Evidence:", reg.WORK)


if __name__ == "__main__":
    main()
