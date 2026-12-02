#!/usr/bin/env python3
"""Check KA10 JFFO and JRA timing with actual PCjs guest execution."""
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
    src = reg.fixture("p10perf-ka10-control-v1", """
.text
.globl __start
.globl got
.globl restored
__start:
    movei 1,1
    jffo 1,found
    jrst 4,0
found:
    movem 2,got
    movei 3,0
    jffo 3,fail
    movei 5,123
    jsa 5,subr
    movem 5,restored
    jrst 4,0
fail:
    jrst 4,0
subr: .word 0
    jra 5,(5)
.data
got: .word 0
restored: .word 0
""")
    out = reg.run("ka10-perf-control-v1", "ka10", "pcjs", src,
                  ("got=43", "restored=123"), stop="HALT", env=env)
    p = json.loads(subprocess.check_output(
        [args.analyzer, "report", "--json", str(out / "guest.report.txt")],
        text=True))
    assert p["complete"], p
    # JFFO count 35, then zero: 2190+17*200 + 2190.
    assert p["opcodes"]["243"]["nominal_ns"] == 7780, p
    # JRA includes its ordinary indexed EA surcharge (280 ns).
    assert p["opcodes"]["267"]["nominal_ns"] == 3200, p
    print("KA10 control PASS: JFFO and JRA", out)


if __name__ == "__main__":
    main()
