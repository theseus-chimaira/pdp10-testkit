#!/usr/bin/env python3
"""Exercise the DSKFA class observer in a real KLH10 KS10 batch core."""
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
    parser.add_argument("--backend", default=str(prefix / "bin/kn10-ks-perf-v1"))
    parser.add_argument("--analyzer", default=str(prefix / "bin/p10perf"))
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location(
        "reg", HERE / "test-p10run-backends-v1.py")
    reg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reg)
    env = dict(reg.ENV, P10RUN_NATIVE_RUNNER=args.backend, P10PERF_KS_V1="1")

    def read(out):
        return json.loads(subprocess.check_output(
            [args.analyzer, "report", "--json", str(out / "guest.report.txt")],
            text=True))

    source = reg.fixture("ks10-perf-direct-v1", """
.text
.globl __start
.globl got
__start:
    movei 1,3
    move 2,1
    addi 2,4
    add 2,val
    movem 2,got
    jrst 4,0
.data
val: .word 2
got: .word 0
""")
    a = reg.run("ks10-perf-direct", "ks10", "klh10", source,
                ("got=11",), stop="HALT", env=env)
    p = read(a)
    assert p["intervals"] == p["matched_intervals"] == 5, p
    assert not p["calibrated"] and not p["unknown_opcodes"], p
    assert set(p["cases"]) == {"5", "7", "38", "39", "9"}, p
    assert p["reference_proxy_subtotal_ns"] == 8660, p
    b = reg.run("ks10-perf-repeat", "ks10", "klh10", source,
                ("got=11",), stop="HALT", env=env)
    assert read(b) == p
    off = reg.run("ks10-perf-off", "ks10", "klh10", source,
                  ("got=11",), stop="HALT",
                  env=dict(env, P10PERF_KS_V1="0"))
    assert "P10PERF_" not in (off / "guest.report.txt").read_text()
    assert (off / "guest.dxr").read_bytes() == (a / "guest.dxr").read_bytes()
    other = reg.fixture("ks10-perf-unknown-v1", """
.text
.globl __start
.globl got
__start:
    movei 2,0
    move 1,val(2)
    imuli 1,2
    movem 1,got
    jrst 4,0
.data
val: .word 3
got: .word 0
""")
    c = reg.run("ks10-perf-unknown", "ks10", "klh10", other,
                ("got=6",), stop="HALT", env=env)
    q = read(c)
    assert q["intervals"] == 4 and q["matched_intervals"] == 2, q
    assert q["unknown_opcodes"] == {"200": 1, "221": 1}, q
    assert q["reference_proxy_subtotal_ns"] == 3500, q
    # Exercise every currently mapped diagnostic class in the real core.
    # This proves the observer mapping, not equivalence to the original
    # diagnostic's cache state or timing loop.
    classes = reg.fixture("ks10-perf-classes-v1", """
.text
.globl __start
.globl got
__start:
    movei 1,1
    movsi 2,1
    move 3,1
    move 3,val
    movem 3,got
    hrr 3,val
    hrrz 3,val
    hlrz 3,val
    setz 3,
    setzm got
    setzb 3,got
    seto 3,
    setom got
    setob 3,got
    jrst .+1
    jumpa 3,.+1
    jsr slot
    jrst after
slot: .word 0
    jrst @slot
after:
    jsp 4,.+1
    aobjn 2,.+1
    addi 1,1
    add 1,val
    addm 1,got
    lsh 1,043
    lsh 1,-043
    jfcl 0,.+1
    cai 1,0
    cam 1,2
    cam 1,val
    eqv 1,2
    eqv 1,val
    exch 1,2
    exch 1,val
    jrst 4,0
.data
val: .word 2
got: .word 0
""")
    d = reg.run("ks10-perf-classes", "ks10", "klh10", classes,
                (), stop="HALT", env=env)
    r = read(d)
    supported = {5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,21,
                 24,25,26,38,39,40,64,65,95,96,99,102,117,118,119,120}
    assert set(map(int, r["cases"])) == supported, r
    assert r["intervals"] == 34 and r["matched_intervals"] == 33, r
    assert r["unknown_opcodes"] == {"254": 1}, r
    assert r["cases"]["19"]["intervals"] == 2, r
    xct = reg.fixture("ks10-perf-xct-v1", """
.text
.globl __start
__start:
    xct op
    jrst 4,0
op: movei 1,1
""")
    x = reg.run("ks10-perf-xct", "ks10", "klh10", xct,
                (), stop="HALT", env=env)
    assert "P10PERF_KS_V1 unavailable" in (x / "guest.report.txt").read_text()
    bad = subprocess.run([args.analyzer, "report", str(x / "guest.report.txt")],
                         capture_output=True)
    assert bad.returncode == 2, bad
    bad = subprocess.run([args.analyzer, "compare", "--same-workload",
                          str(a / "guest.report.txt"), str(b / "guest.report.txt")],
                         capture_output=True, text=True)
    assert bad.returncode == 2 and "not a calibrated" in bad.stderr, bad
    text = (a / "guest.report.txt").read_text()
    malformed = reg.WORK / "ks10-perf-malformed-v1.txt"
    malformed.write_text(text.replace("P10PERF_KS_CASE_V1 5 1",
                                      "P10PERF_KS_CASE_V1 55 1"))
    assert malformed.read_text() != text
    bad = subprocess.run([args.analyzer, "report", str(malformed)],
                         capture_output=True)
    assert bad.returncode == 2, bad
    print("p10perf-ks10-v1: PASS")


if __name__ == "__main__":
    main()
