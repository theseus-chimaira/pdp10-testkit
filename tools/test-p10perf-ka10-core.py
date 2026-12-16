#!/usr/bin/env python3
"""Exercise the actual PCjs execution observer and nominal KA10 model."""
import argparse
import os
from pathlib import Path
from p10perf_js_testlib import backend_env, read_profile
import subprocess


def halfword_result(op, ac, e, immediate):
    """Independent 18-bit halfword transfer oracle (DEC 2-3--2-9)."""
    mask = (1 << 18) - 1
    mode = op & 3
    src = ac if mode == 2 else immediate if mode == 1 else e
    dst = ac if mode < 2 else e
    left = not (op & 0o40)
    source_left = left != bool(op & 4)
    value = (src >> 18 if source_left else src) & mask
    fill = (op >> 3) & 3
    other = ((dst if left else dst >> 18) & mask) if fill == 0 else (
        0 if fill == 1 else mask if fill == 2 or value & (1 << 17) else 0)
    result = (value << 18 | other) if left else (other << 18 | value)
    return (result if mode != 2 else ac, result if mode >= 2 else e)


def boolean_result(op, ac, e, immediate):
    """Independent Boolean truth functions (DEC 2-18--2-23)."""
    mode = op & 3
    a, b = ac, immediate if mode == 1 else e
    values = (0, a & b, ~a & b, b, a & ~b, a, a ^ b, a | b,
              ~(a | b), ~(a ^ b), ~a, ~a | b, ~b, a | ~b, ~(a & b), -1)
    result = values[(op - 0o400) >> 2] & ((1 << 36) - 1)
    return (result if mode != 2 else ac, result if mode >= 2 else e)


def transfer_boolean_matrix(reg, env, profile):
    """Run each opcode with core and fast E; compare DEC interval values."""
    half_names = []
    for pair in (("hll", "hrl"), ("hrr", "hlr")):
        for fill in ("", "z", "o", "e"):
            half_names.extend(name + fill for name in pair)
    bool_names = ("setz", "and", "andca", "setm", "andcm", "seta", "xor", "ior",
                  "andcb", "eqv", "setca", "orca", "setcm", "orcm", "orcb", "seto")
    for family, base, names, suffixes, oracle in (
            ("halfword", 0o500, half_names, ("", "i", "m", "s"), halfword_result),
            ("boolean", 0o400, bool_names, ("", "i", "m", "b"), boolean_result)):
        for fast in (False, True):
            # Opposite halfword signs exercise both sign-extension outcomes.
            a, b = (0o654321123456, 0o123456654321) if fast else (
                0o234567765432, 0o765432234567)
            immediate = 0o654321 if fast else 5
            code = [".text", ".globl __start", "__start:"]
            data = [".data", "aval: .word 0%o" % a,
                    "bval: .word 0%o" % b, "cell: .word 0"]
            checks, times = [], {}
            for group, name in enumerate(names):
                for mode, suffix in enumerate(suffixes):
                    op = base + 4 * group + mode
                    target = "2" if fast else "cell"
                    operand = "0%o" % immediate if mode == 1 else target
                    code.extend(("move 1,aval", "move 2,bval", "movem 2,cell",
                                 "%s%s 1,%s" % (name, suffix, operand),
                                 "move 3," + target))
                    ac_result, e_result = oracle(op, a, b, immediate)
                    for field, regnum, value in (("a", 1, ac_result), ("e", 3, e_result)):
                        symbol = "p%03o%s" % (op, field)
                        code.append("movem %d,%s" % (regnum, symbol))
                        data.extend((".globl " + symbol, symbol + ": .word 0"))
                        checks.append("%s=%o" % (symbol, value))
                    # Chapter 2 reference intervals, not a second stage model.
                    if family == "halfword":
                        preserve = group % 8 < 2
                        if preserve:
                            core = (2700, 1850, 2900, 2760) if group & 1 else (2350, 1500, 2900, 2760)
                            savings = (340, 0, 540, 540)
                        else:
                            core, savings = (2210, 1360, 2470, 2760), (340, 0, 460, 540)
                    elif group in (0, 15):
                        core, savings = (1360, 1360, 2330, 2330), (0, 0, 460, 460)
                    elif group in (5, 10):
                        core, savings = (1500, 1500, 2470, 2470), (0, 0, 460, 460)
                    elif group in (3, 12):
                        core, savings = (2210, 1360, 2760, 2760), (340, 0, 540, 540)
                    elif group in (2, 8, 11, 14):
                        core, savings = (2700, 1850, 3520, 3520), (340, 0, 540, 540)
                    else:
                        core, savings = (2350, 1500, 2900, 2900), (340, 0, 540, 540)
                    times["%03o" % op] = core[mode] - (savings[mode] if fast else 0)
            code.append("jrst 4,0")
            tag = "ka10-perf-ma10-%s-%s" % (family, "fast" if fast else "core")
            fixture = reg.fixture(tag, "\n".join(code + data) + "\n")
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


def condition(mode, delta):
    """DEC arithmetic condition field, independent of CPU implementation."""
    return (False, delta < 0, delta == 0, delta <= 0, True,
            delta >= 0, delta != 0, delta > 0)[mode]


def compare_test_matrix(reg, env, profile):
    """Check every arithmetic and bit-test condition against both CPUs."""
    wordmask = (1 << 36) - 1
    halfmask = (1 << 18) - 1
    suffixes = ("", "l", "e", "le", "a", "ge", "n", "g")
    for family, scenarios in (("compare", (-1, 0, 1)), ("test", (0, 1))):
        for fast in (False, True):
            target = "2" if fast else "cell"
            for scenario in scenarios:
                cases = []
                if family == "compare":
                    for base, name, a, b, delta, result, jump, operand in (
                            (0o300, "cai", 2 + scenario, 2, scenario,
                             2 + scenario, False, "2"),
                            (0o310, "cam", 2 + scenario, 2, scenario,
                             2 + scenario, False, target),
                            (0o320, "jump", scenario, 2, scenario,
                             scenario, True, None),
                            (0o330, "skip", 7, scenario, scenario,
                             scenario, False, target),
                            (0o340, "aoj", scenario - 1, 2, scenario,
                             scenario, True, None),
                            (0o360, "soj", scenario + 1, 2, scenario,
                             scenario, True, None)):
                        ns = (2530 if base == 0o310 else 2390 if base == 0o330
                              else 1680)
                        if fast and base in (0o310, 0o330):
                            ns -= 340
                        for mode, suffix in enumerate(suffixes):
                            cases.append((base + mode, name + suffix, a, b,
                                          result, condition(mode, delta), jump,
                                          operand, ns))
                    # The 36-bit addition includes carry from the right half.
                    a = {-1: (0o777776 << 18) | 5,
                         0: (0o777776 << 18) | halfmask, 1: 5}[scenario]
                    result = (a + 0o1000001) & wordmask
                    for op, name, taken in ((0o252, "aobjp", result < (1 << 35)),
                                            (0o253, "aobjn", result >= (1 << 35))):
                        cases.append((op, name, a, 2, result, taken, True, None, 1680))
                else:
                    a = 0o000006000006 if scenario else 0
                    b = 0o000004000002
                    for group, change in enumerate(("n", "z", "c", "o")):
                        for masktype, stem in enumerate(("tr", "tl", "td", "ts")):
                            mask = (2, 2 << 18, b,
                                    ((b & halfmask) << 18) | (b >> 18))[masktype]
                            result = (a, a & ~mask, a ^ mask, a | mask)[group]
                            zero = (a & mask) == 0
                            ns = 1850 if masktype < 2 else 2700 - (340 if fast else 0)
                            for mode, suffix in enumerate(("", "e", "a", "n")):
                                op = (0o600 + group * 0o20 +
                                      (masktype // 2) * 0o10 + masktype % 2 + mode * 2)
                                taken = (False, zero, True, not zero)[mode]
                                cases.append((op, stem + change + suffix, a, b,
                                              result, taken, False,
                                              "2" if masktype < 2 else target, ns))
                code = [".text", ".globl __start", "__start:"]
                data = [".data", "cell: .word 0"]
                checks, times = [], {}
                for op, name, a, b, result, taken, jump, operand, ns in cases:
                    tag = "p%03o" % op
                    code.extend(("move 1," + tag + "in", "move 2," + tag + "mask",
                                 "movem 2,cell", "movei 4,0",
                                 "%s 1,%s" % (name, tag + "done" if jump else operand),
                                 "movei 4,1", tag + "done:"))
                    data.extend((tag + "in: .word 0%o" % (a & wordmask),
                                 tag + "mask: .word 0%o" % (b & wordmask)))
                    for field, regnum, value in (("a", 1, result), ("s", 4, int(not taken))):
                        symbol = tag + field
                        code.append("movem %d,%s" % (regnum, symbol))
                        data.extend((".globl " + symbol, symbol + ": .word 0"))
                        checks.append("%s=%o" % (symbol, value & wordmask))
                    times["%03o" % op] = ns
                code.append("jrst 4,0")
                tag = "ka10-perf-ma10-%s-%s-%d" % (family, "fast" if fast else "core", scenario)
                fixture = reg.fixture(tag, "\n".join(code + data) + "\n")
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
    indexed = reg.fixture("p10perf-ka10-indexed", """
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
    unknown = reg.fixture("p10perf-ka10-indirect", """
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
    chain = reg.fixture("p10perf-ka10-chain", """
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
    scalar = reg.fixture("p10perf-ka10-ma10-scalar", """
.text
.globl __start
.globl got
.globl out0
.globl out1
.globl out2
.globl out3
__start:
    movei 2,5
    move 1,value
    move 1,2
    movei 1,5
    movs 1,value
    movs 1,2
    movsi 1,5
    movn 1,value
    movn 1,2
    movni 1,5
    movm 1,negative
    movm 1,2
    movmi 1,5
    movem 1,out0
    movem 1,3
    movsm 1,out1
    movsm 1,3
    movnm 1,out2
    movnm 1,3
    movmm 1,out3
    movmm 1,3
    add 1,value
    add 1,2
    addi 1,5
    sub 1,value
    sub 1,2
    subi 1,5
    movem 1,got
    jrst 4,0
.data
value: .word 5
negative: .word 0777777777773
out0: .word 0
out1: .word 0
out2: .word 0
out3: .word 0
got: .word 0
""")
    sr = reg.run("ka10-perf-ma10-scalar", "ka10", "pcjs", scalar,
                 ("got=5", "out0=5", "out1=5000000",
                  "out2=777777777773", "out3=5"), stop="HALT", env=env)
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
    paused = [
        (0o203, "moves", 5, 5, 2760),
        (0o207, "movss", 5 << 18, 5 << 18, 2760),
        (0o213, "movns", -5, -5, 2940),
        (0o217, "movms", 5, 5, 2940),
        (0o272, "addm", 3, 8, 3080),
        (0o273, "addb", 8, 8, 3080),
        (0o276, "subm", 3, -2, 3080),
        (0o277, "subb", -2, -2, 3080),
        (0o250, "exch", 5, 3, 2900),
    ]
    for base, name, result in ((0o350, "aos", 6), (0o370, "sos", 4)):
        for i, suffix in enumerate(("", "l", "e", "le", "a", "ge", "n", "g")):
            paused.append((base + i, name + suffix, result, result, 2940))
    code = [".text", ".globl __start", "__start:"]
    data = [".data", "cell: .word 0"]
    checks = []
    for op, name, ac_result, e_result, core_ns in paused:
        for fast in (False, True):
            tag = "p%03o%d" % (op, fast)
            e = "2" if fast else "cell"
            code.extend(("movei 1,3", "movei 2,5", "movem 2,cell",
                         "movei 4,0", "%s 1,%s" % (name, e),
                         "movei 4,1", "move 3," + e))
            skip = 0o350 <= op <= 0o377 and (op & 7) >= 4
            for suffix, regnum, value in (("a", 1, ac_result),
                                          ("e", 3, e_result),
                                          ("s", 4, int(not skip))):
                symbol = tag + suffix
                code.append("movem %d,%s" % (regnum, symbol))
                data.extend((".globl " + symbol, symbol + ": .word 0"))
                checks.append("%s=%o" % (symbol, value & ((1 << 36) - 1)))
    code.append("jrst 4,0")
    rmw = reg.fixture("p10perf-ka10-ma10-pause", "\n".join(code + data) + "\n")
    pr = profile(reg.run("ka10-perf-ma10-pause", "ka10", "pcjs", rmw,
                         tuple(checks), stop="HALT", extra=("--step-limit", "600"), env=env))
    assert pr["complete"], pr
    for op, name, ac_result, e_result, core_ns in paused:
        row = pr["opcodes"]["%03o" % op]
        assert row["intervals"] == 2 and row["nominal_ns"] == 2 * core_ns - 540, (name, row)

    transfer_boolean_matrix(reg, env, profile)
    compare_test_matrix(reg, env, profile)

    stack = reg.fixture("p10perf-ka10-stack", """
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
