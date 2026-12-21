#!/usr/bin/env python3
"""Exercise runtime-generated instruction fetch in installed core."""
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
    # The generated instructions reach the last installed core word
    # and also use normally reserved executive PI vector locations.
    # Neither destination belongs to the loaded DXR allocation.
    def outside_at(address):
        return SOURCE.replace("generated: .block 3", "").replace(
            ".globl __start,got,generated", ".globl __start,got").replace(
            "generated", address)

    high = reg.fixture("core-high", outside_at("37775"))
    low = reg.fixture("core-low", outside_at("42"))
    outside_loop = reg.fixture("core-loop", outside_at("37775").replace(
        "jrst 4,0", "jrst 37777"))
    nxm = reg.fixture("core-nxm", ".text\n.globl __start\n__start: jrst 40000\n")
    xct = reg.fixture("core-xct", """.text
.globl __start,got
__start:
    move 1,template
    movem 1,37777
    xct 37777
    movem 2,got
    jrst 4,0
template: movei 2,7
.data
got: .word 0
""")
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
        for location, guest in (("high", high), ("low", low)):
            sim = reg.run(name + "-" + location + "-simh", cpu, "simh",
                          guest, ("got=7",), env=env)
            rtl = reg.run(name + "-" + location, cpu, backend,
                          guest, ("got=7",), stop="HALT", env=rtl_env)
            assert (sim / "guest.dxr").read_bytes() == (rtl / "guest.dxr").read_bytes()
            report = (rtl / "guest.report.txt").read_text()
            halt_pc = "037777" if location == "high" else "000044"
            assert "P10RUN_STOP_V1 HALT " + halt_pc in report, report
            if cpu == "ka10":
                assert "KA10_RTL_PI_ENTRY " not in report, report
        reg.run(name + "-outside-limit", cpu, backend, outside_loop,
                ("got=7",), result=124, stop="STEP_LIMIT", env=rtl_env)
        # A limit freezes before the next fetch, so even an absent
        # next PC is a valid STEP_LIMIT, not a successful NXM fetch.
        limited = reg.run(name + "-nxm-limit", cpu, backend, nxm, (),
                          result=124, stop="STEP_LIMIT",
                          extra=("--step-limit", "1"), env=rtl_env)
        report = (limited / "guest.report.txt").read_text()
        assert "P10RUN_STOP_V1 STEP_LIMIT 040000 1" in report, report
        if cpu == "ka10":
            # Actual protection/NXM fault delivery is independently
            # checked by test-p10perf-ka10-rtl-batch.py.
            sim = reg.run(name + "-xct-simh", cpu, "simh", xct, ("got=7",), env=env)
            rtl = reg.run(name + "-xct", cpu, backend, xct, ("got=7",),
                          stop="HALT", env=rtl_env)
            assert (sim / "guest.dxr").read_bytes() == (rtl / "guest.dxr").read_bytes()
        else:
            rejected = reg.run(name + "-nxm", cpu, backend, nxm, (),
                               result=125, stop="BACKEND_ERROR", env=rtl_env)
            assert "fetch outside qualified core" in (rejected / "guest-backend.stderr").read_text()


if __name__ == "__main__":
    main()
