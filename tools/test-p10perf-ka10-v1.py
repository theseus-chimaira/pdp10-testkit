#!/usr/bin/env python3
"""Exercise the actual PCjs execution observer and nominal KA10 model."""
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

    def profile(out):
        return json.loads(subprocess.check_output(
            [args.analyzer, "report", "--json", str(out / "guest.report.txt")],
            text=True))

    source = reg.fixture("p10perf-ka10-direct-v1", """
.text
.globl __start
.globl got
__start:
    movei 1,3
    movei 2,0
loop:
    addi 2,2
    sojg 1,loop
    imuli 2,3
    ash 2,1
    movem 2,got
    jrst 4,0
.data
got: .word 0
""")
    a = reg.run("ka10-perf-direct", "ka10", "pcjs", source,
                ("got=44",), stop="HALT", env=env)
    p = profile(a)
    assert p["complete"] and p["intervals"] == 11, p
    # MOVEI 2*1360, ADDI/SOJG 6*1680, IMULI 7570+2*130,
    # ASH 1620+150, MOVEM 2470.
    assert p["nominal_ns"] == 24870, p
    off = reg.run("ka10-perf-off", "ka10", "pcjs", source,
                  ("got=44",), stop="HALT",
                  env=dict(env, P10PERF_KA_V1="0"))
    assert "P10PERF_" not in (off / "guest.report.txt").read_text()
    assert (a / "guest.dxr").read_bytes() == (off / "guest.dxr").read_bytes()
    b = reg.run("ka10-perf-repeat", "ka10", "pcjs", source,
                ("got=44",), stop="HALT", env=env)
    assert profile(b) == p
    src = reg.fixture("p10perf-ka10-multiplier-v1", """
.text
.globl __start
.globl got
__start:
    movei 1,1
    imul 1,zero
    movei 1,1
    imul 1,ones
    movem 1,got
    jrst 4,0
.data
zero: .word 0
ones: .word 0777777777777
got: .word 0
""")
    mul = reg.run("ka10-perf-multiplier", "ka10", "pcjs", src,
                  ("got=777777777777",), stop="HALT", env=env)
    q = profile(mul)
    assert q["complete"] and q["opcodes"]["220"]["nominal_ns"] == 16970, q
    fast = reg.fixture("p10perf-ka10-fast-v1", """
.text
.globl __start
.globl got
.globl got2
__start:
    movei 1,3
    movei 2,5
    move 3,2
    add 3,1
    imul 3,2
    movem 3,4
    movem 4,got
    ash 4,-1
    movem 4,got2
    jrst 4,0
.data
got: .word 0
got2: .word 0
""")
    f = reg.run("ka10-perf-fast", "ka10", "pcjs", fast,
                ("got=50", "got2=24"), stop="HALT", env=env)
    fp = profile(f)
    assert fp["complete"] and fp["nominal_ns"] == 23940, fp
    assert fp["opcodes"]["220"]["nominal_ns"] == 8600, fp
    assert fp["opcodes"]["240"]["nominal_ns"] == 1610, fp
    indexed = reg.fixture("p10perf-ka10-indexed-v1", """
.text
.globl __start
.globl got
__start:
    movei 2,0
    move 1,value(2)
    movem 1,got
    jrst 4,0
.data
value: .word 7
got: .word 0
""")
    g = reg.run("ka10-perf-indexed", "ka10", "pcjs", indexed,
                ("got=7",), stop="HALT", env=env)
    gp = profile(g)
    # C4: add 280 ns for a fast-register index.
    assert gp["complete"] and gp["unpriced_intervals"] == 0, gp
    assert gp["indirect_decode_steps"] == 0 and gp["nominal_ns"] == 6320, gp
    unknown = reg.fixture("p10perf-ka10-indirect-v1", """
.text
.globl __start
.globl got
__start:
    move 1,@ptr
    movem 1,got
    jrst 4,0
.data
ptr: .word value
value: .word 7
got: .word 0
""")
    c = reg.run("ka10-perf-indirect", "ka10", "pcjs", unknown,
                ("got=7",), stop="HALT", env=env)
    r = profile(c)
    # C4/C5: the 980 ns core indirect fetch interval incurs a 20 ns
    # wait for the same MA10 memory module. MOVE=3210, MOVEM=2470.
    assert r["complete"] and r["unpriced_intervals"] == 0, r
    assert r["indirect_decode_steps"] == 1 and r["nominal_ns"] == 5680, r
    chain = reg.fixture("p10perf-ka10-chain-v1", """
.text
.globl __start
.globl got
__start:
    movei 2,0
    movei 3,value
    move 1,@ptr(2)
    movem 1,got
    jrst 4,0
.data
ptr: .word 000020000003
value: .word 7
got: .word 0
""")
    ch = reg.run("ka10-perf-chain", "ka10", "pcjs", chain,
                 ("got=7",), stop="HALT", env=env)
    cp = profile(ch)
    # First index adds 280 ns, then core indirect fetch 980 ns
    # (no wait), then fast-register indirect fetch 640 ns.
    assert cp["complete"] and cp["indirect_decode_steps"] == 2, cp
    assert cp["opcodes"]["200"]["nominal_ns"] == 4110, cp
    assert cp["nominal_ns"] == 9300, cp
    stack = reg.fixture("p10perf-ka10-stack-v1", """
.text
.globl __start
.globl got
.globl got2
__start:
    movei 17,stack-1
    hrli 17,-020
    movei 1,7
    pushj 17,subr
    movem 2,got
    movem 1,got2
    jrst 4,0
subr:
    push 17,1
    andi 1,3
    pop 17,2
    popj 17,0
.bss
stack: .block 020
got: .block 1
got2: .block 1
""")
    st = reg.run("ka10-perf-stack", "ka10", "pcjs", stack,
                 ("got=7", "got2=3"), stop="HALT", env=env)
    sp = profile(st)
    assert sp["complete"] and sp["intervals"] == 10, sp
    assert sp["nominal_ns"] == 23950, sp
    assert sp["opcodes"]["505"]["nominal_ns"] == 1850, sp
    assert sp["opcodes"]["261"]["nominal_ns"] == 3510, sp
    assert sp["opcodes"]["262"]["nominal_ns"] == 3470, sp
    unsupported = reg.fixture("p10perf-ka10-unsupported-v1", """
.text
.globl __start
.globl got
__start:
    movei 1,6
    idivi 1,2
    movem 1,got
    jrst 4,0
.data
got: .word 0
""")
    u = reg.run("ka10-perf-unsupported", "ka10", "pcjs", unsupported,
                ("got=3",), stop="HALT", env=env)
    up = profile(u)
    assert not up["complete"] and up["unpriced_intervals"] == 1, up
    assert up["nominal_ns"] == 3830, up

    def compare(x, y):
        return subprocess.run([args.analyzer, "compare", "--same-workload",
                               str(x / "guest.report.txt"),
                               str(y / "guest.report.txt")],
                              capture_output=True, text=True)
    assert compare(a, b).returncode == 0
    assert compare(a, u).returncode == 2
    # Tampering with aggregate counts must be detected.
    path = reg.WORK / "p10perf-ka10-malformed-v1.txt"
    original = (a / "guest.report.txt").read_text()
    path.write_text(original.replace("11 11 24870 0", "11 10 24870 0"))
    assert path.read_text() != original
    bad = subprocess.run([args.analyzer, "report", str(path)],
                         capture_output=True, text=True)
    assert bad.returncode == 2, bad
    print("p10perf-ka10-v1: PASS")


if __name__ == "__main__":
    main()
