#!/usr/bin/env python3
"""Exercise the actual PCjs execution observer and nominal KA10 model."""
import argparse
import os
from pathlib import Path
from p10perf_js_testlib import backend_env, read_profile
from p10perf_ka10_fixtures import (indexed_fixture, indirect_fixture, chain_fixture,
                                  scalar_fixture, pause_fixture, stack_fixture,
                                  transfer_boolean_fixtures, compare_test_fixtures)
import subprocess


def transfer_boolean_matrix(reg, env, profile):
    for tag, fixture, checks, times in transfer_boolean_fixtures(reg):
        sim = reg.run(tag + "-simh", "ka10", "simh", fixture, tuple(checks),
                      extra=("--step-limit", "600"), env=env)
        # The SIMH report uses its console HALT marker, whereas the
        # PCjs adapter reports termination=HALT explicitly.
        assert "HALT instruction" in (sim / "guest.report.txt").read_text()
        guest = reg.run(tag, "ka10", "pcjs", fixture, tuple(checks),
                        stop="HALT", extra=("--step-limit", "600"), env=env)
        assert (sim / "guest.dxr").read_bytes() == (guest / "guest.dxr").read_bytes()
        p = profile(guest)
        assert p["complete"] and p["intervals"] == 448, p
        for op, ns in times.items():
            row = p["opcodes"][op]
            assert row["intervals"] == 1 and row["nominal_ns"] == ns, (tag, op, ns, row)



def compare_test_matrix(reg, env, profile):
    for tag, fixture, checks, times in compare_test_fixtures(reg):
        sim = reg.run(tag + "-simh", "ka10", "simh", fixture, tuple(checks),
                      extra=("--step-limit", "600"), env=env)
        assert "HALT instruction" in (sim / "guest.report.txt").read_text()
        guest = reg.run(tag, "ka10", "pcjs", fixture, tuple(checks),
                        stop="HALT", extra=("--step-limit", "600"), env=env)
        assert (sim / "guest.dxr").read_bytes() == (guest / "guest.dxr").read_bytes()
        p = profile(guest)
        assert p["complete"], p
        for op, ns in times.items():
            row = p["opcodes"][op]
            assert row["intervals"] == 1 and row["nominal_ns"] == ns, (tag, op, ns, row)



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    prefix = Path(os.environ["PDP10_PREFIX"])
    parser.add_argument("--backend", default=str(prefix / "bin/p10run-js"))
    parser.add_argument("--analyzer", default=str(prefix / "bin/p10perf"))
    parser.add_argument("--pcjs-root", type=Path,
                        help="Use an explicit PCjs source tree for qualification.")
    args = parser.parse_args()
    reg, env = backend_env(args.backend, P10PERF_KA_V1="1")
    if args.pcjs_root:
        env["P10RUN_PCJS"] = str(args.pcjs_root.resolve())

    def profile(out):
        return read_profile(args.analyzer, out)

    source = reg.fixture("p10perf-ka10-direct", """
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
    src = reg.fixture("p10perf-ka10-multiplier", """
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
    fast = reg.fixture("p10perf-ka10-fast", """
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
    indexed, indexed_checks = indexed_fixture(reg)
    g = reg.run("ka10-perf-indexed", "ka10", "pcjs", indexed,
                indexed_checks, stop="HALT", env=env)
    gp = profile(g)
    # C4: add 280 ns for a fast-register index.
    assert gp["complete"] and gp["unpriced_intervals"] == 0, gp
    assert gp["indirect_decode_steps"] == 0 and gp["nominal_ns"] == 6320, gp
    unknown, unknown_checks = indirect_fixture(reg)
    c = reg.run("ka10-perf-indirect", "ka10", "pcjs", unknown,
                unknown_checks, stop="HALT", env=env)
    r = profile(c)
    # C4/C5: the 980 ns core indirect fetch interval incurs a 20 ns
    # wait for the same MA10 memory module. MOVE=3210, MOVEM=2470.
    assert r["complete"] and r["unpriced_intervals"] == 0, r
    assert r["indirect_decode_steps"] == 1 and r["nominal_ns"] == 5680, r
    chain, chain_checks = chain_fixture(reg)
    ch = reg.run("ka10-perf-chain", "ka10", "pcjs", chain,
                 chain_checks, stop="HALT", env=env)
    cp = profile(ch)
    # First index adds 280 ns, then core indirect fetch 980 ns
    # (no wait), then fast-register indirect fetch 640 ns.
    assert cp["complete"] and cp["indirect_decode_steps"] == 2, cp
    assert cp["opcodes"]["200"]["nominal_ns"] == 4110, cp
    assert cp["nominal_ns"] == 9300, cp
    scalar, scalar_checks = scalar_fixture(reg)
    sr = reg.run("ka10-perf-ma10-scalar", "ka10", "pcjs", scalar,
                 scalar_checks, stop="HALT", env=env)
    sc = profile(sr)
    # DEC chapter 2: core and fast E timings for each ordinary
    # MOVE-family and ADD/SUB form now derived from C4/C5 stages.
    expected = {"200": 4080, "201": 2720, "202": 6950,
                "204": 4080, "205": 1360, "206": 4480,
                "210": 4440, "211": 1540, "212": 4840,
                "214": 4440, "215": 1540, "216": 4840,
                "270": 4720, "271": 1680, "274": 4720,
                "275": 1680}
    assert sc["complete"] and sc["intervals"] == 28, sc
    assert {op: row["nominal_ns"] for op, row in sc["opcodes"].items()} == expected, sc
    assert sc["nominal_ns"] == sum(expected.values()), sc
    # Each read/pause opcode with both MA10 and KM10 operands. Check
    # the actual E and AC results and the skip outcome, not only time.
    rmw, checks, paused = pause_fixture(reg)
    pr = profile(reg.run("ka10-perf-ma10-pause", "ka10", "pcjs", rmw,
                         tuple(checks), stop="HALT", extra=("--step-limit", "600"), env=env))
    assert pr["complete"], pr
    for op, name, ac_result, e_result, core_ns in paused:
        row = pr["opcodes"]["%03o" % op]
        assert row["intervals"] == 2 and row["nominal_ns"] == 2 * core_ns - 540, (name, row)

    transfer_boolean_matrix(reg, env, profile)
    compare_test_matrix(reg, env, profile)

    stack, stack_checks = stack_fixture(reg)
    st = reg.run("ka10-perf-stack", "ka10", "pcjs", stack,
                 stack_checks, stop="HALT", env=env)
    sp = profile(st)
    assert sp["complete"] and sp["intervals"] == 10, sp
    assert sp["nominal_ns"] == 23950, sp
    assert sp["opcodes"]["505"]["nominal_ns"] == 1850, sp
    assert sp["opcodes"]["261"]["nominal_ns"] == 3510, sp
    assert sp["opcodes"]["262"]["nominal_ns"] == 3470, sp
    unsupported = reg.fixture("p10perf-ka10-unsupported", """
.text
.globl __start
.globl got
__start:
    movei 1,6
    idivi 1,0
    movem 1,got
    jrst 4,0
.data
got: .word 0
""")
    u = reg.run("ka10-perf-unsupported", "ka10", "pcjs", unsupported,
                ("got=6",), stop="HALT", env=env)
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
    path = reg.WORK / "p10perf-ka10-malformed.txt"
    original = (a / "guest.report.txt").read_text()
    path.write_text(original.replace("11 11 24870 0", "11 10 24870 0"))
    assert path.read_text() != original
    bad = subprocess.run([args.analyzer, "report", str(path)],
                         capture_output=True, text=True)
    assert bad.returncode == 2, bad
    print("p10perf-ka10-core: PASS")


if __name__ == "__main__":
    main()
