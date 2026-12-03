#!/usr/bin/env python3
"""Check KI10 late fetch, core storage, and byte-load fetch overlap."""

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

    def probe(name, body, data, expected, fetch, intervals):
        src = reg.fixture("p10perf-ki10-" + name + "-v5",
                          ".text\n.globl __start\n.globl got\n__start:\n" +
                          body + "\n    jrst 4,0\n.data\n" + data +
                          "\ngot: .word 0\n")
        out = reg.run("ki10-perf-" + name + "-v5", "ki10", "pdp10-js", src,
                      ("got=" + expected,), stop="HALT", env=env)
        p = json.loads(subprocess.check_output(
            [args.analyzer, "report", "--json", str(out / "guest.report.txt")],
            text=True))
        assert p["complete"] and p["intervals"] == intervals, p
        assert (p["fetch_ns_min"], p["fetch_ns_max"]) == fetch, (name,p)

    # Initial fetch 890, MOVEI residual 688, then D-9 late trigger.
    probe("compare-skip", """
    movei 1,1
    caie 1,1
    setz 1,
    movem 1,got
""", "", "1", (2381,2381), 3)
    probe("jump", """
    movei 1,1
    jumpn 1,done
    setz 1,
done:
    movem 1,got
""", "", "1", (2381,2381), 3)
    # The D-9 logical test trigger is 110 ns earlier.
    probe("logical-skip", """
    movei 1,1
    trnn 1,1
    setz 1,
    movem 1,got
""", "", "1", (2271,2271), 3)
    # JRST is not assigned an undocumented exact trigger. The D-5
    # minimum overlap caps the residual at 803, not 890 ns.
    probe("jrst", """
    movei 1,1
    jrst done
    setz 1,
done:
    movem 1,got
""", "", "1", (1578,2381), 3)
    # Core store has a residual in 398..803 ns. MOVE from core
    # overlaps its successor completely. The final HALT is free.
    probe("core-store", """
    movei 1,7
    movem 1,tmp
    move 2,tmp
    movem 2,got
""", "tmp: .word 0", "7", (1976,2381), 4)
    # LDB and ILDB launch the next fetch during the second phase.
    # Test both core and fast data; the first pointer write of ILDB
    # is completed before that phase begins.
    probe("ldb-core", """
    ldb 1,ptr
    movem 1,got
""", "ptr: .word 0350700000000+packed\npacked: .word 0410000000000",
          "102", (890,890), 2)
    probe("ldb-fast", """
    move 5,packed
    ldb 1,ptr
    movem 1,got
""", "ptr: .word 0350700000005\npacked: .word 0410000000000",
          "102", (890,890), 3)
    probe("ildb-core", """
    ildb 1,ptr
    movem 1,got
""", "ptr: .word 0440700000000+packed\npacked: .word 0410000000000",
          "102", (890,890), 2)
    probe("dpb-core", """
    movei 1,101
    dpb 1,ptr
    ldb 2,ptr
    movem 2,got
""", "ptr: .word 0350700000000+packed\npacked: .word 0",
          "101", (1976,2381), 4)
    # Test the D-9 final-stage paths through the actual call/return.
    # MOVEI and HRLI each leave 688 ns; PUSHJ and POPJ leave 803.
    probe("stack-control", """
    movei 17,stack-1
    hrli 17,-020
    pushj 17,subr
    movem 1,got
    jrst 4,0
subr:
    movei 1,7
    popj 17,0
""", "stack: .block 020", "7", (4560,4560), 6)
    print("KI10 fetch-overlap v5 PASS", reg.WORK)


if __name__ == "__main__":
    main()
