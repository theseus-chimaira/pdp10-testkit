#!/usr/bin/env python3
"""Compare the Type 166 RTL backend with both PDP-6 software emulators."""
import argparse
import os
from pathlib import Path

from p10perf_js_testlib import backend_env
from p10perf_ka10_fixtures import blt_fixture, blt_mixed_fixture


def main():
    prefix = Path(os.environ["PDP10_PREFIX"])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runner", type=Path, default=prefix / "bin/p10run")
    parser.add_argument("--backend", type=Path,
                        default=prefix / "bin/p10perf-pdp6-rtl-batch")
    parser.add_argument("--build", type=Path,
                        default=os.environ.get("P10PERF_PDP6_RTL_BUILD",
                            prefix / "share/daimos-tools/pdp6-rtl/161c"))
    args = parser.parse_args()
    reg, env = backend_env(str(prefix / "bin/p10run-js"))
    reg.RUNNER = args.runner.resolve()
    rtl_env = dict(env, P10RUN_NATIVE_RUNNER=str(args.backend.resolve()),
                   P10PERF_PDP6_RTL_BUILD=str(args.build.resolve()))
    smoke = reg.fixture("pdp6-rtl-smoke", reg.SMOKE)
    checks = ("got=14", "neg34=777777777776", "neg35=777777777777",
              "neg36=777777777777", "pos35=0", "zero=0")
    simh = reg.run("smoke-simh", "pdp6", "simh", smoke, checks, env=env)
    aap = reg.run("smoke-aap", "pdp6", "aap", smoke, checks,
                  stop="HALT", env=env)
    rtl = reg.run("smoke-rtl", "pdp6", "pdp6-rtl", smoke, checks,
                  stop="HALT", env=rtl_env)
    assert (simh / "guest.dxr").read_bytes() == (aap / "guest.dxr").read_bytes() == (rtl / "guest.dxr").read_bytes()
    assert "PDP6_RTL_MODEL " in (rtl / "guest-backend.stderr").read_text()
    reg.run("wrong-word", "pdp6", "pdp6-rtl", smoke, ("got=15",),
            result=1, stop="HALT", env=rtl_env)
    reg.run("limit", "pdp6", "pdp6-rtl", reg.fixture("loop", reg.LOOP),
            ("got=0",), result=124, stop="STEP_LIMIT", env=rtl_env)
    reg.run("outside", "pdp6", "pdp6-rtl", reg.fixture("low", reg.LOW),
            (), result=125, stop="BACKEND_ERROR", env=rtl_env)
    # The ordinary BLT path must work for core/core and AC/core
    # transfers, including a long overlapping forward fill.
    fill = reg.fixture("pdp6-blt-fill", """
.text
.globl __start,first,middle,last,guard
__start:
    move 1,[0123456701234]
    movem 1,2000
    move 1,[0654321076543]
    movem 1,4001
    move 2,[002000002001]
    blt 2,4000
    move 1,2000
    movem 1,first
    move 1,3000
    movem 1,middle
    move 1,4000
    movem 1,last
    move 1,4001
    movem 1,guard
    jrst 4,0
.data
first: .word 0
middle: .word 0
last: .word 0
guard: .word 0
""")
    cases = (blt_fixture(reg), blt_mixed_fixture(reg),
             (fill, ("first=123456701234", "middle=123456701234",
                     "last=123456701234", "guard=654321076543")))
    for index, (source, checks) in enumerate(cases):
        images = []
        for backend in ("simh", "aap", "pdp6-rtl"):
            directory = reg.run("blt-%d-%s" % (index, backend), "pdp6",
                                backend, source, checks,
                                stop="HALT" if backend != "simh" else None,
                                env=rtl_env if backend == "pdp6-rtl" else env)
            images.append((directory / "guest.dxr").read_bytes())
        assert images[0] == images[1] == images[2]
    print("PDP-6 RTL PASS", reg.WORK)


if __name__ == "__main__":
    main()
