#!/usr/bin/env python3
"""Actual KI10 headless execution and nominal timing profile checks."""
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
    env = dict(reg.ENV, P10RUN_JS_RUNNER=args.backend, P10PERF_KI_V1="1")

    def profile(out):
        return json.loads(subprocess.check_output(
            [args.analyzer, "report", "--json", str(out / "guest.report.txt")],
            text=True))

    def probe(name, body, data, expected, **kwargs):
        src = reg.fixture("p10perf-ki10-" + name + "-v1",
                          ".text\n.globl __start\n.globl got\n__start:\n" +
                          body + "\n    jrst 4,0\n.data\n" + data +
                          "\ngot: .word 0\n")
        return reg.run("ki10-perf-" + name, "ki10", "pdp10-js", src,
                       ("got=" + expected,), stop="HALT", env=kwargs.get("env", env))

    a = probe("direct", "    movei 1,3\n    addi 1,4\n    movem 1,got", "", "7")
    p = profile(a)
    assert p["complete"] and p["intervals"] == 3, p
    # D-6/D-7: 450+510+1060; D-8 fetch trigger 138+110.
    # Initial fetch 890, residuals 688 and 628; no terminal fetch.
    assert (p["execution_ns_min"], p["execution_ns_max"]) == (2020, 2020), p
    assert (p["fetch_ns_min"], p["fetch_ns_max"]) == (2206, 2206), p
    assert p["nominal_ns_min"] == p["nominal_ns_max"] == 4226, p
    b = probe("repeat", "    movei 1,3\n    addi 1,4\n    movem 1,got", "", "7")
    assert profile(b) == p
    off = probe("off", "    movei 1,3\n    addi 1,4\n    movem 1,got", "", "7",
                env=dict(env, P10PERF_KI_V1="0"))
    assert "P10PERF_" not in (off / "guest.report.txt").read_text()
    assert (a / "guest.dxr").read_bytes() == (off / "guest.dxr").read_bytes()

    x = probe("address", """
    movei 2,0
    move 1,value(2)
    add 1,@ptr
    movem 1,got
""", "value: .word 3\nptr: .word value", "6")
    q = profile(x)
    assert q["complete"], q
    assert q["opcodes"]["200"]["execution_ns_min"] == 1320, q
    assert q["opcodes"]["270"]["execution_ns_min"] == 2340, q
    assert q["execution_ns_min"] == q["execution_ns_max"] == 5170, q

    f = probe("fast", """
    movei 2,3
    move 1,2
    add 1,2
    movem 1,3
    movem 3,got
""", "", "6")
    fp = profile(f)
    assert fp["complete"], fp
    assert fp["opcodes"]["200"]["execution_ns_min"] == 885, fp
    assert fp["opcodes"]["270"]["execution_ns_min"] == 945, fp
    assert fp["opcodes"]["202"]["execution_ns_min"] == 2040, fp

    chain = probe("chain", """
    movei 2,0
    movei 3,value
    move 1,@ptr(2)
    movem 1,got
""", "ptr: .word 000020000003\nvalue: .word 7", "7")
    cp = profile(chain)
    assert cp["complete"], cp
    assert cp["opcodes"]["200"]["execution_ns_min"] == 2985, cp
    # 1260 + 1080 (indexed indirect) + 645 (fast indirect).
    assert cp["execution_ns_min"] == 4945, cp

    j = probe("jffo", """
    movei 1,1
    jffo 1,found
    movei 2,0
found:
    movem 2,got
""", "", "43")
    jp = profile(j)
    assert jp["complete"] and jp["opcodes"]["243"]["execution_ns_min"] == 2660, jp

    st = probe("stack", """
    movei 17,stack-1
    hrli 17,-020
    movei 1,7
    pushj 17,subr
    jrst done
subr:
    push 17,1
    andi 1,3
    pop 17,2
    trne 2,7
    popj 17,0
    movei 2,0
    popj 17,0
done:
    movem 2,got
""", "stack: .block 020", "7")
    sp = profile(st)
    assert sp["complete"], sp
    assert sp["opcodes"]["505"]["execution_ns_min"] == 450, sp
    assert sp["opcodes"]["261"]["execution_ns_min"] == 1565, sp
    assert sp["opcodes"]["262"]["execution_ns_min"] == 2080, sp
    assert sp["opcodes"]["602"]["execution_ns_min"] == 510, sp

    m = probe("mul-range", "    movei 1,2\n    imuli 1,3\n    movem 1,got", "", "6")
    mp = profile(m)
    assert mp["complete"], mp
    assert (mp["opcodes"]["221"]["execution_ns_min"],
            mp["opcodes"]["221"]["execution_ns_max"]) == (2660, 5570), mp
    d = probe("divide-zero", "    movei 1,7\n    idivi 1,0\n    movem 1,got", "", "7")
    dp = profile(d)
    assert (dp["opcodes"]["231"]["execution_ns_min"],
            dp["opcodes"]["231"]["execution_ns_max"]) == (900, 1080), dp

    # Canonical zero is now priced. A canonical count of 36 is still
    # outside the timing model; the architecturally correct result is 0.
    u = probe("unpriced", "    movei 1,1\n    lsh 1,44\n    movem 1,got", "", "0")
    up = profile(u)
    assert not up["complete"] and up["unpriced_intervals"] == 1, up
    assert "nominal_ns_min" not in up

    def compare(x, y):
        return subprocess.run([args.analyzer, "compare", "--same-workload",
                               str(x / "guest.report.txt"),
                               str(y / "guest.report.txt")],
                              capture_output=True, text=True)
    assert compare(a, b).returncode == 0
    assert compare(a, u).returncode == 2
    assert compare(m, m).returncode == 2
    bad = reg.WORK / "p10perf-ki10-bad-v1.txt"
    original = (a / "guest.report.txt").read_text()
    bad.write_text(original.replace("3 3 2020 2020", "3 2 2020 2020"))
    assert bad.read_text() != original
    assert subprocess.run([args.analyzer, "report", str(bad)],
                          capture_output=True).returncode == 2
    print("p10perf-ki10-v1: PASS")


if __name__ == "__main__":
    main()
