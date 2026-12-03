#!/usr/bin/env python3
"""Check count-conditioned KI10 shift ranges and early fetch overlap."""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess


def main():
    prefix = Path(os.environ["PDP10_PREFIX"])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", default=str(prefix / "bin/p10run-js-v1"))
    parser.add_argument("--cpu-root", default=str(prefix / "share/pdp10-js"))
    parser.add_argument("--analyzer", default=str(prefix / "bin/p10perf"))
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location(
        "reg", Path(__file__).with_name("test-p10run-backends-v1.py"))
    reg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reg)
    env = dict(reg.ENV, P10RUN_JS_RUNNER=args.backend,
               P10RUN_PDP10_JS=args.cpu_root, P10PERF_KI_V1="1")

    def probe(name, body, expected, costs, fetch=None, complete=True):
        src = reg.fixture("p10perf-ki10-" + name + "-v4",
                          ".text\n.globl __start\n.globl got\n__start:\n" +
                          body + "\n    jrst 4,0\n.data\ngot: .word 0\n")
        out = reg.run("ki10-perf-" + name + "-v4", "ki10", "pdp10-js", src,
                      ("got=" + expected,), stop="HALT", env=env)
        p = json.loads(subprocess.check_output(
            [args.analyzer, "report", "--json", str(out / "guest.report.txt")],
            text=True))
        assert p["complete"] == complete, p
        for op, ns in costs.items():
            r = p["opcodes"][op]
            assert (r["execution_ns_min"], r["execution_ns_max"]) == ns, (op,p)
        if fetch is not None:
            assert (p["fetch_ns_min"], p["fetch_ns_max"]) == (fetch,fetch), p

    # D-8/D-9: left shifts increment once per place; right shifts
    # increment once per two places, rounding odd counts up.
    probe("shift", """
    movei 1,1
    lsh 1,1
    lsh 1,7
    lsh 1,-3
    lsh 1,-1
    movem 1,got
""", "20", {"242": (1140+1800+1300+1190,1360+2020+1580+1470)}, 1578)
    probe("combined-shift", """
    movei 1,0
    movei 2,40
    lshc 1,1
    lshc 1,-3
    movem 2,got
""", "10", {"246": (1140+1300,1580+1800)}, 2266)
    # The long arithmetic instructions retain their published execution
    # ranges but can hide the entire following fetch on the D-8 path.
    probe("mul-idiv", """
    movei 1,2
    imuli 1,3
    idivi 1,2
    movem 1,got
""", "3", {"221": (2660,5570), "231": (7350,7640)}, 1578)
    probe("div", """
    movei 1,0
    movei 2,7
    divi 1,2
    movem 1,got
""", "3", {"235": (7290,7700)}, 2266)
    # Correct CPU semantics need not imply timing coverage for a
    # noncanonical address encoding. Leave that timing path explicit.
    probe("noncanonical", """
    movei 1,1
    lsh 1,400
    movem 1,got
""", "1", {"242": (0,0)}, complete=False)
    print("KI10 count-conditioned timing v4 PASS", reg.WORK)


if __name__ == "__main__":
    main()
