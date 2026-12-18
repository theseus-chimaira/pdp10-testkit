#!/usr/bin/env python3
"""Exercise runtime-generated instruction fetch in allocated BSS."""
import argparse
import os
from pathlib import Path

from p10perf_js_testlib import backend_env


SOURCE = """
.text
.globl __start,got,generated
__start:
    move 1,template
    movem 1,generated
    move 1,template+1
    movem 1,generated+1
    move 1,template+2
    movem 1,generated+2
    jrst generated
template:
    movei 2,7
    movem 2,got
    jrst 4,0
.bss
got: .block 1
generated: .block 3
"""


def main():
    prefix = Path(os.environ["PDP10_PREFIX"])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tools", type=Path, default=prefix / "bin")
    parser.add_argument("--models", type=Path,
                        help="candidate directory containing pdp6-161c, ka10-161c, ka10-ma10 (default: installed models)")
    args = parser.parse_args()
    reg, env = backend_env(str(prefix / "bin/p10run-js"))
    source = reg.fixture("bss-halt", SOURCE)
    loop = reg.fixture("bss-loop", SOURCE.replace("jrst 4,0", "jrst generated+2"))
    outside = reg.fixture("bss-outside", SOURCE.replace("jrst generated\n",
                                                        "jrst generated+3\n"))
    for cpu, memory, backend in (("pdp6", "161c", "pdp6-rtl"),
                                 ("ka10", "161c", "ka10-rtl"),
                                 ("ka10", "ma10", "ka10-rtl")):
        name = cpu + "-" + memory
        adapter = args.tools / ("p10perf-" + cpu + "-rtl-batch.py")
        if not adapter.is_file():
            adapter = adapter.with_suffix("")
        build = (args.models / name if args.models else
                 prefix / "share" / "daimos-tools" / (cpu + "-rtl") / memory)
        setting = ("P10PERF_PDP6_RTL_BUILD" if cpu == "pdp6"
                   else "P10PERF_KA_RTL_BUILD")
        rtl_env = dict(env, P10RUN_NATIVE_RUNNER=str(adapter.resolve()),
                       **{setting: str(build.resolve())})
        sim = reg.run(name + "-simh", cpu, "simh", source, ("got=7",), env=env)
        rtl = reg.run(name + "-halt", cpu, backend, source, ("got=7",),
                      stop="HALT", env=rtl_env)
        assert (sim / "guest.dxr").read_bytes() == (rtl / "guest.dxr").read_bytes()
        reg.run(name + "-limit", cpu, backend, loop, ("got=7",),
                result=124, stop="STEP_LIMIT", env=rtl_env)
        rejected = reg.run(name + "-outside", cpu, backend, outside, (),
                           result=125, stop="BACKEND_ERROR", env=rtl_env)
        assert "fetch outside allocated image" in (rejected / "guest-backend.stderr").read_text()


if __name__ == "__main__":
    main()
