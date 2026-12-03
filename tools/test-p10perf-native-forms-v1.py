#!/usr/bin/env python3
"""Exercise the v6 native accumulator, indexed, signed and zero paths."""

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
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location(
        "reg", Path(__file__).with_name("test-p10run-backends-v1.py"))
    reg = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reg)
    env = dict(reg.ENV, P10RUN_JS_RUNNER=args.backend,
               P10RUN_PCJS=str(prefix / "share/pcjs"),
               P10RUN_PDP10_JS=str(prefix / "share/pdp10-js"),
               P10PERF_KA_V1="1", P10PERF_KI_V1="1")

    def probe(name, cpu, backend, body, data, expected, costs):
        src = reg.fixture(name, ".text\n.globl __start\n__start:\n" +
                          body + "\n jrst 4,0\n.data\n" + data)
        out = reg.run(name, cpu, backend, src, expected, stop="HALT", env=env)
        p = json.loads(subprocess.check_output([str(prefix / "bin/p10perf"),
                           "report", "--json", str(out / "guest.report.txt")], text=True))
        assert p["complete"], p
        for op, ns in costs.items():
            row = p["opcodes"][op]
            actual = (row["execution_ns_min"], row["execution_ns_max"]) if cpu == "ki10" else row["nominal_ns"]
            assert actual == ns, (name, op, actual, ns)

    probe("ka10-exchange-v6", "ka10", "pcjs", """
    movei 1,3
    movei 2,7
    exch 1,2
    movem 1,got
    movem 2,got2
    movei 3,2
    exch 1,(3)
    movem 1,got3
""", ".globl got,got2,got3\ngot: .word 0\ngot2: .word 0\ngot3: .word 0\n",
          ("got=7", "got2=3", "got3=3"), {"250": 2360+2640})
    probe("ka10-signed-float-v6", "ka10", "pcjs", """
    setz 1,
    move 2,two
    fadr 1,2
    movem 1,got
    fadr 1,negative
    movem 1,got2
    move 1,one
    fmpr 1,one
    movem 1,got3
""", ".globl got,got2,got3\ngot: .word 0\ngot2: .word 0\ngot3: .word 0\n"
          "two: .word 0202400000000\nnegative: .word 0576200000000\none: .word 0201400000000\n",
          ("got=202400000000", "got2=200400000000", "got3=201400000000"),
          {"144": 4120+5110, "164": 8730})
    probe("ki10-double-moves-v6", "ki10", "pdp10-js", """
    movei 1,3
    movei 2,7
    dmove 3,1
    movei 6,pair
    dmovem 3,(6)
    dmove 5,(6)
    dmovem 5,10
    dmovn 3,10
    movem 3,negative
    movem 4,negative2
    dmovnm 3,got
""", ".globl got,got2,pair,pair2,negative,negative2\n"
          "got: .word 0\ngot2: .word 0\npair: .word 0\npair2: .word 0\n"
          "negative: .word 0\nnegative2: .word 0\n",
          ("got=3", "got2=7", "pair=3", "pair2=7",
           "negative=777777777774", "negative2=377777777771"),
          {"120": (980+1790,1730+1790), "124": (2020+1690,2020+1690),
           "121": (1320,2130), "125": (2310,2310)})
    probe("ki10-double-float-v6", "ki10", "pdp10-js", """
    dmove 1,one
    dmove 3,minus
    dfad 1,3
    movem 1,got
    dmove 1,one
    movei 5,two
    dfmp 1,(5)
    dfdv 1,3
    dfsb 1,3
    movem 1,got2
    dmove 1,unnorm
    dfad 1,zero
    movem 1,got3
""", ".globl got,got2,got3\ngot: .word 0\ngot2: .word 0\ngot3: .word 0\n"
          "one: .word 0201400000000\n.word 0\nminus: .word 0576400000000\n.word 0\n"
          "two: .word 0202400000000\n.word 0\nunnorm: .word 0243000000000\n.word 0050000000000\nzero: .word 0\n.word 0\n",
          ("got=0", "got2=576400000000", "got3=206500000000"),
          {"110": (1840+2590,7000+7000), "112": (6950,10650),
           "113": (14130,15240), "111": (1840,7190)})
    print("Native instruction forms v6 PASS", reg.WORK)


if __name__ == "__main__":
    main()
