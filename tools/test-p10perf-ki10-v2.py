#!/usr/bin/env python3
"""Exercise KI10 multi-operand timing through the production report CLI."""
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

    def probe(name, body, data, expected, costs, complete=True):
        src = reg.fixture("p10perf-ki10-" + name + "-v2",
                          ".text\n.globl __start\n.globl got\n__start:\n" +
                          body + "\n    jrst 4,0\n.data\n" + data +
                          "\ngot: .word 0\n")
        out = reg.run("ki10-perf-" + name + "-v2", "ki10", "pdp10-js", src,
                      ("got=" + expected,), stop="HALT", env=env)
        p = json.loads(subprocess.check_output(
            [args.analyzer, "report", "--json", str(out / "guest.report.txt")],
            text=True))
        assert p["complete"] == complete, p
        for op, ns in costs.items():
            r = p["opcodes"][op]
            assert (r["execution_ns_min"], r["execution_ns_max"]) == ns, (op,p)
        return p

    probe("byte", """
    movei 1,101
    idpb 1,ptr
    ldb 2,ptr
    dpb 1,ptr
    ildb 3,ptr
    ibp ptr
    movem 2,got
""", "ptr: .word 0440700000000+packed\npacked: .word 0",
          "101", {"136": (3800,5670), "135": (2870,6720),
                  "137": (3120,4990), "134": (3540,7390), "133": (1900,1900)})
    probe("blt", """
    movei 1,dst
    hrli 1,src
    blt 1,got
""", "src: .word 1\n.word 2\n.word 3\ndst: .word 0\n.word 0",
          "3", {"251": (6120,6120)})
    probe("blt-ac", """
    movei 2,7
    movei 3,11
    movei 1,dst
    hrli 1,2
    blt 1,got
""", "dst: .word 0", "11", {"251": (3770,3770)})
    probe("division", """
    movei 1,0
    movei 2,22
    divi 1,3
    movem 1,got
""", "", "6", {"235": (7290,7700)})
    probe("float", """
    move 1,one
    fad 1,one
    fmp 1,two
    fdv 1,two
    fsb 1,one
    fix 1,one
    movem 1,got
""", "one: .word 0201400000000\ntwo: .word 0202400000000",
          "1", {"140": (2450,6200), "160": (3650,4830),
                 "170": (7120,7750), "150": (2620,6370),
                 "122": (1720,3310)})
    probe("double", """
    dmove 1,one
    dfad 1,one
    dfmp 1,one
    dfdv 1,one
    dfsb 1,one
    dmovem 1,got
""", "one: .word 0201400000000\n.word 0",
          "201400000000", {"120": (1730,1730), "110": (2590,7000),
                            "112": (6890,10590), "113": (14880,15240),
                            "111": (2590,7190), "124": (1850,1850)})
    probe("float-modes", """
    move 1,one
    fadri 1,201400
    fadm 1,one
    fadb 1,one
    movem 1,got
""", "one: .word 0201400000000",
          "203500000000", {"145": (1750,5560),
                           "142": (2800,6550), "143": (2800,6550)})
    probe("float-long", """
    move 1,one
    fadl 1,one
    fsc 1,1
    movem 1,got
""", "one: .word 0201400000000",
          "203400000000", {"141": (2790,6540), "132": (1020,1190)})
    probe("conversions", """
    movei 1,3
    movem 1,integer
    fltr 1,integer
    movem 1,floating
    fixr 2,floating
    movem 2,got
""", "integer: .word 0\nfloating: .word 0",
          "3", {"127": (2100,6070), "126": (1720,3310)})
    probe("legacy-float", """
    move 1,one
    move 2,one
    ufa 1,2
    movei 2,0
    dfn 1,2
    movem 1,got
""", "one: .word 0201400000000",
          "576400000000", {"130": (1910,3860), "131": (1500,1500)})
    probe("jra", """
    movei 5,123
    jsa 5,subr
    movem 5,got
    jrst 4,0
subr: .word 0
    jra 5,(5)
""", "", "123", {"267": (1770,1770)})
    probe("unsupported-byte", """
    move 4,p
    ldb 1,4
    movem 1,got
""", "p: .word 0350700000000+packed\npacked: .word 0410000000000",
          "102", {"135": (0,0)}, complete=False)
    print("KI10 multi-operand timing PASS", reg.WORK)


if __name__ == "__main__":
    main()
