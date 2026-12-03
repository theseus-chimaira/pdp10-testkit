#!/usr/bin/env python3
"""Validate KI10 fast/indexed bytes, indexed BLT, signed DIV and zero shifts."""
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

    def probe(name, body, data, expected, costs):
        src = reg.fixture("p10perf-ki10-" + name + "-v3",
                          ".text\n.globl __start\n.globl got\n__start:\n" +
                          body + "\n    jrst 4,0\n.data\n" + data +
                          "\ngot: .word 0\n")
        out = reg.run("ki10-perf-" + name + "-v3", "ki10", "pdp10-js", src,
                      ("got=" + expected,), stop="HALT", env=env)
        p = json.loads(subprocess.check_output(
            [args.analyzer, "report", "--json", str(out / "guest.report.txt")],
            text=True))
        assert p["complete"], p
        for op, ns in costs.items():
            r = p["opcodes"][op]
            assert (r["execution_ns_min"], r["execution_ns_max"]) == ns, (op,p)
        return p

    # Fast pointer and core data. Increment at a word boundary as well.
    probe("fast-pointer", """
    move 4,p
    movei 1,101
    idpb 1,4
    ldb 2,4
    dpb 1,4
    ibp 4
    ildb 3,4
    movem 2,got
""", "p: .word 0440700000000+packed\npacked: .word 0\n.word 0",
          "101", {"136": (3345,5215), "135": (2495,6345),
                  "137": (2745,4615), "133": (1445,1445),
                  "134": (3085,6935)})
    # Both the pointer address and the pointer's data address are indexed.
    probe("indexed-pointer", """
    movei 3,p
    movei 4,packed
    movei 1,123
    dpb 1,(3)
    ldb 2,(3)
    movem 2,got
""", "p: .word 0350704000000\npacked: .word 0", "123",
          {"137": (3240,5110), "135": (2990,6840)})
    # Fast data as the memory operand in the second byte phase.
    probe("fast-data", """
    movei 1,101
    dpb 1,p
    ldb 2,p
    movem 2,got
""", "p: .word 0350700000005", "101",
          {"137": (2665,4535), "135": (2495,6345)})
    probe("indexed-blt", """
    movei 1,dst
    hrli 1,src
    movei 3,got
    blt 1,(3)
""", "src: .word 1\n.word 2\n.word 3\ndst: .word 0\n.word 0",
          "3", {"251": (6180,6180)})
    # -7 / 3 -> -2 remainder -1; the low word carries its redundant sign.
    probe("signed-div", """
    seto 1,
    movni 2,7
    movei 4,3
    div 1,4
    movem 1,got
""", "", "777777777776", {"234": (7725,8135)})
    # Indexed immediate division: the immediate index adds 60+110 ns.
    probe("indexed-divi", """
    seto 1,
    movni 2,7
    movei 4,3
    divi 1,(4)
    movem 2,got
""", "", "777777777777", {"235": (7460,7870)})
    probe("zero-shifts", """
    movei 1,123
    movei 2,456
    ash 1,0
    rot 1,0
    lsh 1,0
    ashc 1,0
    rotc 1,0
    lshc 1,0
    movei 3,1
    lsh 1,-1(3)
    movem 1,got
""", "", "123", {"240": (1140,1140), "241": (1140,1140),
                  "242": (2450,2450), "244": (1140,1140),
                  "245": (1140,1140), "246": (1140,1140)})
    print("KI10 timing v3 PASS", reg.WORK)


if __name__ == "__main__":
    main()
