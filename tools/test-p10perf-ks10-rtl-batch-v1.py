#!/usr/bin/env python3
"""Exercise the explicit KS10 RTL batch backend and timing comparison."""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", default=os.environ.get("P10PERF_KS_RTL_BUILD"))
    args = parser.parse_args()
    if not args.build:
        parser.error("--build or P10PERF_KS_RTL_BUILD is required")
    spec = importlib.util.spec_from_file_location(
        "reg", Path(__file__).with_name("test-p10run-backends-v1.py"))
    reg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reg)
    env = dict(reg.ENV, P10PERF_KS_RTL_BUILD=args.build)
    analyzer = Path(os.environ["PDP10_PREFIX"]) / "bin/p10perf"

    def run(name, body, expected="5", result=0, stop="HALT"):
        source = reg.fixture(name, ".text\n.globl __start\n.globl got\n__start:\n" +
                             body + "\n jrst 4,0\n.data\ngot: .word 0\n")
        return reg.run(name, "ks10", "ks10-rtl", source, ("got="+expected,),
                       result=result, stop=stop, env=env) / "guest.report.txt"

    def read(path):
        return json.loads(subprocess.check_output([str(analyzer), "report", "--json", str(path)], text=True))

    def compare(a, b):
        return subprocess.run([str(analyzer), "compare", "--same-workload", str(a), str(b)],
                              capture_output=True, text=True).returncode

    a = run("ks10-rtl-direct-v1", " movei 1,3\n addi 1,2\n movem 1,got")
    b = run("ks10-rtl-repeat-v1", " movei 1,3\n addi 1,2\n movem 1,got")
    p = read(a)
    assert p == read(b) and p["complete"] and p["intervals"] == 3, p
    assert p["ticks"] == 45 and p["nominal_ns"] == 6750, p
    assert p["opcodes"]["202"]["ticks"] == 21, p
    c = run("ks10-rtl-short-v1", " movei 1,5\n movem 1,got")
    assert read(c)["ticks"] < p["ticks"], read(c)
    assert compare(a,b) == 0 and compare(a,c) == 0 and compare(c,a) == 1
    bad = reg.WORK / "ks10-rtl-corrupt-v1.txt"
    raw = a.read_text()
    for changed in (raw.replace(" 3 45 "," 4 45 ",1),
                    raw.replace(p["model"],"0"*64),
                    raw.replace("P10PERF_KS_RTL_END_V1", "")):
        assert changed != raw
        bad.write_text(changed)
        assert compare(a,bad) == 2
    # XCT is not yet admitted by the RTL timing harness. Do not silently
    # issue a complete profile for an unsupported instruction.
    d = run("ks10-rtl-unsupported-v1", " movei 1,5\n xct got\n movem 1,got",
            result=125, stop="BACKEND_ERROR")
    assert "P10PERF_KS_RTL_END_V1" not in d.read_text()
    assert compare(a,d) == 2
    print("KS10 RTL batch and comparison v1 PASS", reg.WORK)


if __name__ == "__main__":
    main()
