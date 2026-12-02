#!/usr/bin/env python3
"""Check the KLH10 section-zero observer against real executed instructions."""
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
    parser.add_argument("--runner", default=str(prefix / "bin/p10run"))
    parser.add_argument("--backend", default=str(prefix / "bin/kn10-kl-perf-v1"))
    parser.add_argument("--analyzer", default=str(prefix / "bin/p10perf"))
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location(
        "reg", HERE / "test-p10run-backends-v1.py")
    reg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reg)
    reg.RUNNER = Path(args.runner)
    env = dict(reg.ENV, P10RUN_NATIVE_RUNNER=args.backend, P10PERF_KL_V1="1")

    def read(out):
        return json.loads(subprocess.check_output(
            [args.analyzer, "report", "--json", str(out / "guest.report.txt")],
            text=True))

    source = reg.fixture("kl10-perf-direct-v1", """
.text
.globl __start
.globl got
__start:
    movei 1,3
    move 2,1
    add 2,val
    movem 2,got
    jrst 4,0
.data
val: .word 2
got: .word 0
""")
    a = reg.run("kl10-perf-direct", "kl10", "klh10-kl", source,
                ("got=5",), stop="HALT", env=env)
    p = read(a)
    assert p["schema"] == "p10perf-kl10-v1", p
    assert p["intervals"] == p["matched_intervals"] == 4, p
    assert not p["calibrated"] and not p["unknown_opcodes"], p
    assert set(p["cases"]) == {"5", "6", "13", "31"}, p
    assert p["reference_proxy_subtotal_ns"] == 1960, p
    b = reg.run("kl10-perf-repeat", "kl10", "klh10-kl", source,
                ("got=5",), stop="HALT", env=env)
    assert read(b) == p
    off = reg.run("kl10-perf-off", "kl10", "klh10-kl", source,
                  ("got=5",), stop="HALT",
                  env=dict(env, P10PERF_KL_V1="0"))
    assert "P10PERF_" not in (off / "guest.report.txt").read_text()
    assert (a / "guest.dxr").read_bytes() == (off / "guest.dxr").read_bytes()
    unknown = reg.fixture("kl10-perf-unknown-v1", """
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
    c = reg.run("kl10-perf-unknown", "kl10", "klh10-kl", unknown,
                ("got=6",), stop="HALT", env=env)
    q = read(c)
    assert q["intervals"] == 4 and q["matched_intervals"] == 2, q
    assert q["unknown_opcodes"] == {"200": 1, "221": 1}, q
    assert q["reference_proxy_subtotal_ns"] == 1000, q
    classes = reg.fixture("kl10-perf-classes-v1", """
.text
.globl __start
.globl got
__start:
    movei 1,1
    move 2,1
    move 3,val
    hrr 3,val
    jrst .+1
    jsr slot
    jrst after
slot: .word 0
    jrst @slot
after:
    add 3,val
    dmove 4,pair
    movem 4,got
    lsh 3,043
    lsh 3,-043
    lshc 4,0107
    lshc 4,-0107
    jfcl 0,.+1
    cai 1,0
    jump 1,.+1
    cam 1,val
    eqv 1,2
    eqv 1,val
    setob 1,got
    aos 1,got
    exch 1,2
    exch 1,val
    jrst 4,0
.data
val: .word 2
pair: .word 1
      .word 2
got: .word 0
""")
    d = reg.run("kl10-perf-classes", "kl10", "klh10-kl", classes,
                ("got=0",), stop="HALT", env=env)
    r = read(d)
    supported = {5,6,7,8,10,11,13,22,31,32,33,34,35,39,40,41,
                 42,43,44,45,46,47,48}
    assert set(map(int, r["cases"])) == supported, r
    assert r["intervals"] == 25 and r["matched_intervals"] == 24, r
    assert r["unknown_opcodes"] == {"254": 1}, r
    assert r["cases"]["10"]["intervals"] == 2, r
    xct = reg.fixture("kl10-perf-xct-v1", """
.text
.globl __start
__start:
    xct instruction
    jrst 4,0
instruction: movei 1,1
""")
    x = reg.run("kl10-perf-xct", "kl10", "klh10-kl", xct,
                (), stop="HALT", env=env)
    assert "P10PERF_KL_V1 unavailable" in (x / "guest.report.txt").read_text()
    bad = subprocess.run([args.analyzer, "report", str(x / "guest.report.txt")],
                         capture_output=True)
    assert bad.returncode == 2, bad
    malformed = reg.WORK / "kl10-perf-malformed-v1.txt"
    original = (a / "guest.report.txt").read_text()
    malformed.write_text(original.replace("P10PERF_KL_CASE_V1 5 1",
                                          "P10PERF_KL_CASE_V1 51 1"))
    assert malformed.read_text() != original
    bad = subprocess.run([args.analyzer, "report", str(malformed)],
                         capture_output=True)
    assert bad.returncode == 2, bad
    bad = subprocess.run([args.analyzer, "compare", "--same-workload",
                          str(a / "guest.report.txt"), str(b / "guest.report.txt")],
                         capture_output=True, text=True)
    assert bad.returncode == 2 and "not a calibrated" in bad.stderr, bad
    print("p10perf-kl10-v1: PASS")


if __name__ == "__main__":
    main()
