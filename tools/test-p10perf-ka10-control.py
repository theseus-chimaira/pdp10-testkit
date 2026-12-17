#!/usr/bin/env python3
"""Check KA10 control timing, stack alarms and PI execution."""
import argparse
import os
from pathlib import Path
from p10perf_js_testlib import backend_env, read_profile
from p10perf_ka10_fixtures import (control_fixture, stack_alarm_fixtures,
    stack_carry_fixtures, pi_control_fixture, pi_dispatch_fixture,
    pi_channel_fixtures, pi_priority_fixtures, cpa_interrupt_fixtures,
    cpa_nxm_operand_fixture, cpa_clock_fixture, protection_fixtures,
    relocation_fixtures, protection_boundary_fixtures, jen_fixtures,
    user_io_fixtures, user_privilege_trap_fixtures, uuo_return_fixture,
    local_uuo_fixtures, monitor_uuo_fixtures, reserved_control_fixture, xct_fixture, pi_vector_fixtures,
    pi_user_vector_fixtures, pi_blt_fixture, byte_restart_fixtures,
    byte_pi_fixtures, byte_nxm_fixtures, rmw_protection_fixtures, rmw_nxm_fixtures,
    rmw_restart_fixtures, rmw_double_protection_fixtures,
    indirect_alarm_fixtures, indirect_clock_fixtures, instruction_fetch_fault_fixtures,
    blt_protection_fixtures, pi_data_vector_fixtures, pi_user_data_vector_fixtures,
    ordinary_block_io_fixtures)



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    prefix = Path(os.environ["PDP10_PREFIX"])
    parser.add_argument("--backend", default=str(prefix / "bin/p10run-js"))
    parser.add_argument("--analyzer", default=str(prefix / "bin/p10perf"))
    args = parser.parse_args()
    reg, env = backend_env(args.backend, P10PERF_KA_V1="1")
    src, checks = control_fixture(reg)
    out = reg.run("ka10-perf-control", "ka10", "pcjs", src,
                  checks, stop="HALT", env=env)
    p = read_profile(args.analyzer, out)
    assert p["complete"], p
    # JFFO count 35, then zero: 2190+17*200 + 2190.
    assert p["opcodes"]["243"]["nominal_ns"] == 7780, p
    # JRA includes its ordinary indexed EA surcharge (280 ns).
    assert p["opcodes"]["267"]["nominal_ns"] == 3200, p
    semantic_env = dict(env, P10PERF_KA_V1="0")
    fixtures = list(stack_alarm_fixtures(reg)) + list(stack_carry_fixtures(reg))
    fixtures.extend((name, *fn(reg)) for name, fn in (
        ("ka10-pi-control", pi_control_fixture),
        ("ka10-pi-dispatch", pi_dispatch_fixture)))
    fixtures.extend((name, source, checks) for name, source, checks, _ in (
        *pi_channel_fixtures(reg), *pi_priority_fixtures(reg),
        *cpa_interrupt_fixtures(reg)) if not name.endswith(("nxm-read", "nxm-write")))
    for name, source, checks in fixtures:
        for backend in ("simh", "pcjs"):
            reg.run(name + "-" + backend, "ka10", backend, source, checks,
                    stop="HALT" if backend == "pcjs" else None,
                    extra=("--step-limit", "600"), env=semantic_env)
    # Match the installed 16K RTL core, not the default 256K PCjs/SIMH.
    ini = reg.WORK / "nxm-memory.ini"
    ini.write_text("set cpu 16k\n", encoding="ascii")
    nxm_env = dict(semantic_env, P10RUN_PCJS_MEMORY_WORDS="16384")
    nxm_fixtures = [(name, source, checks) for name, source, checks, _ in
                    cpa_interrupt_fixtures(reg) if name.endswith(("nxm-read", "nxm-write"))]
    nxm_fixtures.append(("ka10-cpa-nxm-operand", *cpa_nxm_operand_fixture(reg)))
    for name, source, checks in nxm_fixtures:
        reg.run(name + "-simh", "ka10", "simh", source, checks,
                extra=("--step-limit", "600", "--ini", str(ini)), env=semantic_env)
        reg.run(name + "-pcjs", "ka10", "pcjs", source, checks, stop="HALT",
                extra=("--step-limit", "600"), env=nxm_env)
    source, checks = cpa_nxm_operand_fixture(reg)
    report = reg.run("ka10-nxm-unpriced", "ka10", "pcjs", source, checks,
                     stop="HALT", extra=("--step-limit", "600"),
                     env=dict(nxm_env, P10PERF_KA_V1="1"))
    assert "P10PERF_KA_V2 unavailable" in (report / "guest-backend.stderr").read_text()
    for capacity in ("0", "16385", "262145", "bad"):
        report = reg.run("invalid-ram-" + capacity, "ka10", "pcjs", source, (),
                         result=125, stop="BACKEND_ERROR",
                         env=dict(nxm_env, P10RUN_PCJS_MEMORY_WORDS=capacity))
        assert "invalid KA10 memory capacity" in (report / "guest-backend.stderr").read_text()
    report = reg.run("nxm-invalid-readback", "ka10", "pcjs", source, (),
                     result=125, stop="BACKEND_ERROR",
                     extra=("--step-limit", "600", "--examine", "40000"), env=nxm_env)
    assert "readback outside populated KA10 core" in (report / "guest-backend.stderr").read_text()
    source, checks = cpa_clock_fixture(reg)
    extra = ("--step-limit", "200000", "--timeout", "25")
    reg.run("ka10-clock-simh", "ka10", "simh", source, checks,
            extra=extra, env=semantic_env)
    reg.run("ka10-clock-pcjs", "ka10", "pcjs", source, checks + ("after_flag=0",),
            stop="HALT", extra=extra, env=semantic_env)

    # For protected reads the RTL saves the faulting PC, SIMH the
    # successor. DEC permits both; PCjs follows the RTL read-abort path.
    protection = [(name, src, checks, name.endswith("-write"))
                  for name, src, checks in protection_fixtures(reg)]
    protection.extend(relocation_fixtures(reg))
    protection.extend(protection_boundary_fixtures(reg))
    for name, src, checks, write in protection:
        reg.run(name + "-simh", "ka10", "simh", src, checks,
                extra=("--step-limit", "600"), env=semantic_env)
        pcjs_checks = tuple("saved_delta=777777777777" if not write and
                            c.startswith("saved_delta=") else c for c in checks)
        reg.run(name + "-pcjs", "ka10", "pcjs", src, pcjs_checks, stop="HALT",
                extra=("--step-limit", "600"), env=semantic_env)
    for name, src, checks in (*jen_fixtures(reg), *user_io_fixtures(reg)):
        for backend in ("simh", "pcjs"):
            reg.run(name + "-" + backend, "ka10", backend, src, checks,
                    stop="HALT" if backend == "pcjs" else None,
                    extra=("--step-limit", "600"), env=semantic_env)
    source, checks = next(jen_fixtures(reg))[1:]
    report = reg.run("ka10-jen-unpriced", "ka10", "pcjs", source, checks,
                     stop="HALT", extra=("--step-limit", "600"), env=env)
    assert "P10PERF_KA_V2 unavailable" in (report / "guest-backend.stderr").read_text()

    source, checks = uuo_return_fixture(reg)
    for name, src, expected in (*user_privilege_trap_fixtures(reg),
                                (source.stem, source, checks),
                                *local_uuo_fixtures(reg), *monitor_uuo_fixtures(reg)):
        for backend in ("simh", "pcjs"):
            reg.run(name + "-" + backend, "ka10", backend, src, expected,
                    stop="HALT" if backend == "pcjs" else None,
                    extra=("--step-limit", "1000"), env=semantic_env)
    report = reg.run("ka10-uuo-unpriced", "ka10", "pcjs", source, checks,
                     stop="HALT", extra=("--step-limit", "600"), env=env)
    assert "P10PERF_KA_V2 unavailable" in (report / "guest-backend.stderr").read_text()
    reg.run("pcjs-undefined-device", "ka10", "pcjs",
            reg.fixture("undefined-device", reg.UNDEFINED), ("got=0",),
            result=1, stop="UNIMPLEMENTED", env=semantic_env)

    for fixture in (reserved_control_fixture, xct_fixture):
        source, checks = fixture(reg)
        for backend in ("simh", "pcjs"):
            reg.run(source.stem + "-" + backend, "ka10", backend, source, checks,
                    stop="HALT" if backend == "pcjs" else None, env=semantic_env)
    source, checks = xct_fixture(reg)
    report = reg.run("ka10-xct-unpriced", "ka10", "pcjs", source, checks,
                     stop="HALT", env=env)
    assert "P10PERF_KA_V2 unavailable" in (report / "guest-backend.stderr").read_text()

    for name, source, checks in (*pi_vector_fixtures(reg), *pi_user_vector_fixtures(reg)):
        for backend in ("simh", "pcjs"):
            reg.run(name + "-" + backend, "ka10", backend, source, checks,
                    stop="HALT" if backend == "pcjs" else None,
                    extra=("--step-limit", "600"), env=semantic_env)
    source, checks = pi_blt_fixture(reg)
    reg.run(source.stem + "-simh", "ka10", "simh", source, checks,
            extra=("--step-limit", "600", "--ini", str(ini)), env=semantic_env)
    reg.run(source.stem + "-pcjs", "ka10", "pcjs", source, checks,
            extra=("--step-limit", "600"), stop="HALT", env=nxm_env)
    report = reg.run("ka10-pi-blt-unpriced", "ka10", "pcjs", source, checks,
                     stop="HALT", extra=("--step-limit", "600"),
                     env=dict(nxm_env, P10PERF_KA_V1="1"))
    assert "P10PERF_KA_V2 unavailable" in (report / "guest-backend.stderr").read_text()

    for name, source, checks in byte_restart_fixtures(reg):
        reg.run(name + "-simh", "ka10", "simh", source, checks + ("seen_delta=1",),
                extra=("--step-limit", "600"), env=semantic_env)
        reg.run(name + "-pcjs", "ka10", "pcjs", source, checks + ("seen_delta=0",),
                extra=("--step-limit", "600"), stop="HALT", env=semantic_env)
    for name, source, checks in (*byte_pi_fixtures(reg), *byte_nxm_fixtures(reg)):
        reg.run(name + "-simh", "ka10", "simh", source, checks,
                extra=("--step-limit", "600", "--ini", str(ini)), env=semantic_env)
        reg.run(name + "-pcjs", "ka10", "pcjs", source, checks,
                extra=("--step-limit", "600"), stop="HALT", env=nxm_env)
    name, source, checks = next(byte_pi_fixtures(reg))
    report = reg.run(name + "-unpriced", "ka10", "pcjs", source, checks,
                     stop="HALT", extra=("--step-limit", "600"),
                     env=dict(nxm_env, P10PERF_KA_V1="1"))
    assert "P10PERF_KA_V2 unavailable" in (report / "guest-backend.stderr").read_text()

    for name, source, checks, combined in rmw_protection_fixtures(reg):
        reg.run(name + "-simh", "ka10", "simh", source, checks + ("seen_delta=1",),
                extra=("--step-limit", "600"), env=semantic_env)
        reg.run(name + "-pcjs", "ka10", "pcjs", source,
                checks + ("seen_delta=" + ("0" if combined else "1"),),
                extra=("--step-limit", "600"), stop="HALT", env=semantic_env)
    for name, source, checks in rmw_nxm_fixtures(reg):
        reg.run(name + "-simh", "ka10", "simh", source, checks,
                extra=("--step-limit", "600", "--ini", str(ini)), env=semantic_env)
        reg.run(name + "-pcjs", "ka10", "pcjs", source, checks,
                extra=("--step-limit", "600"), stop="HALT", env=nxm_env)

    for name, source, checks in rmw_restart_fixtures(reg):
        reg.run(name + "-simh", "ka10", "simh", source, checks + ("seen_delta=1",),
                extra=("--step-limit", "600"), env=semantic_env)
        reg.run(name + "-pcjs", "ka10", "pcjs", source, checks + ("seen_delta=0",),
                extra=("--step-limit", "600"), stop="HALT", env=semantic_env)

    for name, source, checks in rmw_double_protection_fixtures(reg):
        for backend in ("simh", "pcjs"):
            reg.run(name + "-" + backend, "ka10", backend, source, checks,
                    extra=("--step-limit", "600"),
                    stop="HALT" if backend == "pcjs" else None, env=semantic_env)

    for name, source, checks in indirect_alarm_fixtures(reg):
        reg.run(name + "-simh", "ka10", "simh", source, checks,
                extra=("--step-limit", "600", "--ini", str(ini)), env=semantic_env)
        reg.run(name + "-pcjs", "ka10", "pcjs", source, checks,
                extra=("--step-limit", "600"), stop="HALT", env=nxm_env)
    for name, source, checks in indirect_clock_fixtures(reg):
        for backend in ("simh", "pcjs"):
            reg.run(name + "-" + backend, "ka10", backend, source, checks,
                    extra=("--step-limit", "1000000", "--timeout", "25"),
                    stop="HALT" if backend == "pcjs" else None, env=semantic_env)

    name, source, checks = next(indirect_clock_fixtures(reg))
    report = reg.run(name + "-unpriced", "ka10", "pcjs", source, checks,
                     stop="HALT", extra=("--step-limit", "1000000", "--timeout", "25"),
                     env=dict(nxm_env, P10PERF_KA_V1="1"))
    assert "P10PERF_KA_V2 unavailable" in (report / "guest-backend.stderr").read_text()

    for name, source, checks in instruction_fetch_fault_fixtures(reg):
        reg.run(name + "-simh", "ka10", "simh", source, checks,
                extra=("--step-limit", "600", "--ini", str(ini)), env=semantic_env)
        reg.run(name + "-pcjs", "ka10", "pcjs", source, checks,
                extra=("--step-limit", "600"), stop="HALT", env=nxm_env)
        report = reg.run(name + "-unpriced", "ka10", "pcjs", source, checks,
                         stop="HALT", extra=("--step-limit", "600"),
                         env=dict(nxm_env, P10PERF_KA_V1="1"))
        assert "P10PERF_KA_V2 unavailable" in (report / "guest-backend.stderr").read_text()

    for name, source, checks in blt_protection_fixtures(reg):
        for backend in ("simh", "pcjs"):
            reg.run(name + "-" + backend, "ka10", backend, source, checks,
                    extra=("--step-limit", "600"),
                    stop="HALT" if backend == "pcjs" else None, env=semantic_env)
        report = reg.run(name + "-unpriced", "ka10", "pcjs", source, checks,
                         stop="HALT", extra=("--step-limit", "600"),
                         env=dict(semantic_env, P10PERF_KA_V1="1"))
        assert "P10PERF_KA_V2 unavailable" in (report / "guest-backend.stderr").read_text()

    for name, source, checks in (*pi_data_vector_fixtures(reg), *pi_user_data_vector_fixtures(reg), *ordinary_block_io_fixtures(reg)):
        for backend in ("simh", "pcjs"):
            reg.run(name + "-" + backend, "ka10", backend, source, checks,
                    extra=("--step-limit", "600"),
                    stop="HALT" if backend == "pcjs" else None, env=semantic_env)
        report = reg.run(name + "-unpriced", "ka10", "pcjs", source, checks,
                         stop="HALT", extra=("--step-limit", "600"),
                         env=dict(semantic_env, P10PERF_KA_V1="1"))
        assert "P10PERF_KA_V2 unavailable" in (report / "guest-backend.stderr").read_text()

    # PI execution remains outside the nominal timing model.
    source, checks = pi_dispatch_fixture(reg)
    report = reg.run("ka10-pi-unpriced", "ka10", "pcjs", source, checks,
                     stop="HALT", env=env)
    assert "P10PERF_KA_V2 unavailable" in (report / "guest-backend.stderr").read_text()
    print("KA10 control PASS: JFFO, JRA, PDL, PI, NXM, clock, protection, JEN, UIO, UUO, PI vectors, BLT byte restart, RMW and indirect PI", out)


if __name__ == "__main__":
    main()
