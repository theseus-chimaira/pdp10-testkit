#!/usr/bin/env python3
"""Check bounded KA10 RTL guest execution using the existing scalar fixtures."""
import argparse
import os
from pathlib import Path
import re
import subprocess
from p10perf_js_testlib import backend_env
from p10perf_ka10_fixtures import (
    indexed_fixture, indirect_fixture, chain_fixture, scalar_fixture, pause_fixture,
    ibp_fixture, divzero_fixture, blt_fixture, ibp_boundary_fixture,
    division_fixture, blt_mixed_fixture, shifts_fixture, byte_fixture,
    byte_fast_fixture, shift_loop_fixture, stack_fixture,
    control_fixture, divide_modes_fixture, transfer_boolean_fixtures,
    compare_test_fixtures, float_fixture, float_exception_fixture,
    float_round_fixture, float_mode_fixtures, long_float_fixtures,
    long_float_fraction_fixtures, long_float_signed_fixtures, floating_flag_fixtures,
    jrstf_jfcl_fixtures, stack_alarm_fixtures, stack_carry_fixtures,
    pi_control_fixture, pi_dispatch_fixture, pi_channel_fixtures,
    pi_priority_fixtures, cpa_interrupt_fixtures, cpa_nxm_operand_fixture, cpa_clock_fixture,
    protection_fixtures, relocation_fixtures, protection_boundary_fixtures, jen_fixtures,
    user_io_fixtures, user_privilege_trap_fixtures, uuo_return_fixture,
    local_uuo_fixtures, monitor_uuo_fixtures, integer_mode_fixtures,
    double_shift_fixtures, reserved_control_fixture, xct_fixture,
    pi_vector_fixtures, pi_user_vector_fixtures, pi_blt_fixture,
    byte_restart_fixtures, byte_pi_fixtures, byte_nxm_fixtures,
    rmw_protection_fixtures, rmw_nxm_fixtures, rmw_restart_fixtures,
    rmw_double_protection_fixtures, indirect_alarm_fixtures, indirect_clock_fixtures,
    instruction_fetch_fault_fixtures, blt_protection_fixtures,
    pi_data_vector_fixtures, pi_user_data_vector_fixtures, ordinary_block_io_fixtures)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    prefix = Path(os.environ["PDP10_PREFIX"])
    parser.add_argument("--build", type=Path, default=os.environ.get("P10PERF_KA_RTL_BUILD"))
    parser.add_argument("--runner", type=Path, default=prefix / "bin/p10run")
    parser.add_argument("--backend", type=Path,
                        default=prefix / "bin/p10perf-ka10-rtl-batch")
    parser.add_argument("--pcjs", type=Path,
                        help="also run the same architectural fixtures on this PCjs runner")
    parser.add_argument("--root", type=Path,
                        default=os.environ.get("P10PERF_KA_RTL_ROOT",
                            prefix / "share/daimos-tools/ka10-rtl"),
                        help="root of the two installed reference models")
    args = parser.parse_args()
    if args.build is not None:
        run_model(args, prefix)
        return
    # Regular reference policy: both models are mandatory. The MA10
    # run includes the identical PCjs architectural projection.
    for memory in ("ma10", "161c"):
        model_args = argparse.Namespace(**vars(args))
        model_args.build = args.root / memory
        model_args.expected_memory = memory
        model_args.pcjs = (args.pcjs or prefix / "bin/p10run-js") if memory == "ma10" else None
        run_model(model_args, prefix)


def run_model(args, prefix):
    reg, env = backend_env(str(args.pcjs.resolve() if args.pcjs else prefix / "bin/p10run-js"),
                           P10PERF_KA_RTL_BUILD=str(args.build.resolve()),
                           P10RUN_NATIVE_RUNNER=str(args.backend.resolve()))
    reg.RUNNER = args.runner.resolve()
    memory = (args.build / "memory").read_text().strip()
    if getattr(args, "expected_memory", memory) != memory:
        raise ValueError("wrong KA10 reference memory model")
    tag = {"161c": "KA10_RTL_161C", "ma10": "KA10_RTL_MA10_EXPERIMENTAL"}[memory]

    def read_ticks(path):
        report = (path / "guest.report.txt").read_text()
        assert "P10PERF_KA" not in report, report
        match = re.search(r"^" + tag + r" ([0-9]+) ([0-9]+)$", report, re.M)
        assert match, report
        return tuple(map(int, match.groups()))

    def read_fetch(path):
        report = (path / "guest.report.txt").read_text()
        match = re.search(r"^KA10_RTL_FETCH_TOTAL ([0-9]+) ([0-9]+)$", report, re.M)
        if memory == "161c":
            assert not match, report
            return None
        assert match, report
        return tuple(map(int, match.groups()))

    # Observed grant intervals, not a DEC timing oracle. The IA B311
    # correction changes AT2-AT3 from 4 to 8 clocks (one per index).
    expected_grants = {
        indexed_fixture: (3, 299),
        indirect_fixture: (2, 275),
        chain_fixture: (4, 437),
        scalar_fixture: (28, 2750),
        pause_fixture: (484, 46685),
        ibp_fixture: (3, 355),
        divzero_fixture: (5, 476),
        blt_fixture: (4, 525),
        ibp_boundary_fixture: (4, 489),
        division_fixture: (8, 1949),
        blt_mixed_fixture: (11, 1252),
        shifts_fixture: (16, 1463),
        byte_fixture: (11, 3192),
        byte_fast_fixture: (5, 1264),
        shift_loop_fixture: (13, 2490),
        stack_fixture: (10, 1143),
        control_fixture: (9, 1071),
        divide_modes_fixture: (12, 2833),
        float_fixture: (20, 4104),
        float_exception_fixture: (9, 1555),
        float_round_fixture: (18, 4087),
        pi_control_fixture: (40, 6120),
    }

    def compare_fixture(name, source, checks, expected, opcodes=None, *,
                        extra=("--step-limit", "600"), sim_extra=(),
                        rtl_checks=(), sim_checks=(), fetch_fault=False):
        sim = reg.run(name + "-simh", "ka10", "simh", source, checks + sim_checks,
                      extra=extra + sim_extra, env=env)
        rtl = reg.run(name + "-rtl", "ka10", "ka10-rtl", source,
                      checks + rtl_checks, stop="HALT", extra=extra, env=env)
        assert (sim / "guest.dxr").read_bytes() == (rtl / "guest.dxr").read_bytes()
        if args.pcjs:
            # Same readback oracle as RTL, including its permitted saved-PC
            # variant. PCjs counts address/byte/BLT microsteps separately.
            pcjs_budget = max(2000, int(extra[extra.index("--step-limit")+1]))
            reg.run(name + "-pcjs", "ka10", "pcjs", source, checks + rtl_checks,
                    stop="HALT", extra=extra + ("--step-limit", str(pcjs_budget)),
                    env=dict(env, P10PERF_KA_V1="0", P10RUN_PCJS_MEMORY_WORDS="16384"))
        it0 = read_ticks(rtl)
        if fetch_fault:
            report = (rtl / "guest.report.txt").read_text()
            assert "KA10_RTL_IFETCH_FAULT " in report
            assert "KA10_RTL_FETCH_TOTAL " not in report
            assert "KA10_RTL_PI_FETCH " not in report and "KA10_RTL_UUO_FETCH " not in report
            fetch = None
        else:
            fetch = read_fetch(rtl)
        assert it0[0] == expected[0], (name, it0)
        if memory == "ma10" and not fetch_fault:
            assert fetch == expected, (name, fetch)
        if opcodes is not None:
            # The existing interval observer must see the expected multiplicity of each opcode.
            report = (rtl / "guest.report.txt").read_text()
            observed = re.findall(r"^KA10_RTL_INTERVAL [0-7]+ ([0-7]+) [0-9]+$", report, re.M)
            assert len(observed) == expected[0], (name, len(observed))
            expected_ops = list(opcodes)
            for op in set(expected_ops):
                assert observed.count(op) == expected_ops.count(op), (name, op)
        print(name, "intervals/ticks", it0, "fetch", fetch, flush=True)
        return rtl

    for fn, expected in expected_grants.items():
        source, checks, *_ = fn(reg)
        compare_fixture(source.stem, source, checks, expected)

    # Reuse the complete nominal matrix and its independent DEC word oracle.
    matrix_ticks = {
        "ka10-perf-ma10-halfword-core": 50004,
        "ka10-perf-ma10-halfword-fast": 47884,
        "ka10-perf-ma10-boolean-core": 50260,
        "ka10-perf-ma10-boolean-fast": 48276,
    }
    for name, source, checks, times in transfer_boolean_fixtures(reg):
        compare_fixture(name, source, checks, (448, matrix_ticks[name]), times)

    # Reuse the nominal condition and bit-test matrices. These totals
    # are observed RTL grant intervals, not a second timing oracle.
    for name, source, checks, times in compare_test_fixtures(reg):
        fast = "-fast-" in name
        if "-compare-" in name:
            expected = (375, 37437 if fast else 37757)
        else:
            expected = (480, 48768 if fast else 49408)
        compare_fixture(name, source, checks, expected, times)

    for name, source, checks, opcodes in float_mode_fixtures(reg):
        expected = (196, 29288 if name.endswith("-fast") else 30728)
        compare_fixture(name, source, checks, expected, opcodes)

    for name, source, checks, opcodes in long_float_fixtures(reg):
        expected = (54, 7538 if name.endswith("-fast") else 7769)
        compare_fixture(name, source, checks, expected, opcodes)

    for name, source, checks, opcodes in long_float_fraction_fixtures(reg):
        expected = (27, 3996 if name.endswith("-fast") else 4107)
        compare_fixture(name, source, checks, expected, opcodes)

    for name, source, checks, opcodes in long_float_signed_fixtures(reg):
        expected = (108, 16313 if name.endswith("-fast") else 16793)
        compare_fixture(name, source, checks, expected, opcodes)

    for name, source, checks in floating_flag_fixtures(reg):
        expected = (18, 1598 if name.endswith("-divide-zero") else 1843)
        compare_fixture(name, source, checks, expected)

    for name, source, checks in jrstf_jfcl_fixtures(reg):
        compare_fixture(name, source, checks, (304, 24416))

    stack_alarm_ticks = {
        "push": (31, 3831), "pushj": (33, 3966),
        "pop": (30, 3722), "popj": (33, 3942),
    }
    for name, source, checks in stack_alarm_fixtures(reg):
        op = name.split("-")[-2]
        compare_fixture(name, source, checks, stack_alarm_ticks[op])

    stack_carry_ticks = {"push": (33, 4095), "pushj": (39, 4500),
                         "pop": (33, 4041), "popj": (36, 4155)}
    for name, source, checks in stack_carry_fixtures(reg):
        compare_fixture(name, source, checks, stack_carry_ticks[name.split("-")[-1]])

    def check_pi_entries(path, expected, ma10_entry_ticks=46,
                         ma10_vector_ticks=109, ma10_fetch_ticks=50,
                         vector_opcode="264", vector_161c_ticks=357):
        report = (path / "guest.report.txt").read_text()
        vectors = ["%06o" % (0o40 + 2 * channel)
                   for pc, channel, ticks in expected]
        entries = re.findall(r"^KA10_RTL_PI_ENTRY (.+)$", report, re.M)
        if isinstance(ma10_entry_ticks, int):
            ma10_entry_ticks = (ma10_entry_ticks,) * len(expected)
        assert len(ma10_entry_ticks) == len(expected)
        assert entries == [
            "%s %s %d" % (pc, vector, mt if memory == "ma10" else ticks)
            for (pc, channel, ticks), vector, mt in
            zip(expected, vectors, ma10_entry_ticks)
        ], entries
        observed = re.findall(r"^KA10_RTL_INTERVAL ([0-7]+) " + vector_opcode +
                              r" ([0-9]+)$", report, re.M)
        observed = [(pc, ticks) for pc, ticks in observed if pc in vectors]
        assert observed == [(vector, str(ma10_vector_ticks if memory == "ma10" else vector_161c_ticks))
                            for vector in vectors], observed
        fetch = re.findall(r"^KA10_RTL_PI_FETCH (.+)$", report, re.M)
        assert fetch == (["%s %s %d" % (pc, vector, ma10_fetch_ticks)
                          for (pc, channel, ticks), vector in zip(expected, vectors)]
                         if memory == "ma10" else []), fetch

    def check_pi_entry(path, channel):
        check_pi_entries(path, [("001006", channel, 129)])

    source, checks = pi_dispatch_fixture(reg)
    rtl = compare_fixture(source.stem, source, checks, (12, 1673))
    check_pi_entry(rtl, 1)
    for name, source, checks, channel in pi_channel_fixtures(reg):
        rtl = compare_fixture(name, source, checks, (21, 2955))
        check_pi_entry(rtl, channel)

    for name, source, checks, channels in pi_priority_fixtures(reg):
        nested = name.endswith("-nested")
        expected = (56, 7297) if nested else (101, 12559)
        rtl = compare_fixture(name, source, checks, expected)
        if nested:
            entries = [("001012", 4, 129), ("001051", 1, 129),
                       ("001012", 7, 211)]
        else:
            entries = [("001022", ch, 129 if ch == 1 else 211)
                       for ch in channels]
        check_pi_entries(rtl, entries)
        assert read_ticks(rtl) == ((expected[0], 7285 if nested else 12563)
                                  if memory == "ma10" else
                                  (expected[0], 23220 if nested else 42563))

    cpa_cases = {
        "pdl": (33, 4545, 4501, 12502, "001011", 70, 329),
        "arithmetic": (32, 4404, 4384, 12406, "001010", 46, 195),
        "floating": (32, 4770, 4750, 12950, "001010", 46, 129),
        "nxm-read": (31, 9294, 9274, 16946, "001007", 46, 129),
        "nxm-write": (32, 9366, 9346, 17183, "001010", 46, 129),
    }
    # The installed RTL has one 16K bank, unlike the default SIMH
    # configuration. Use the same capacity for real NXM accesses.
    nxm_ini = reg.WORK / "nxm-memory.ini"
    nxm_ini.write_text("set cpu 16k\n", encoding="ascii")
    for name, source, checks, channel in cpa_interrupt_fixtures(reg):
        key = name[len("ka10-cpa-pi-"):]
        count, fetch, ma10, it0, pc, ma10_entry, entry = cpa_cases[key]
        rtl = compare_fixture(name, source, checks, (count, fetch),
                              sim_extra=("--ini", str(nxm_ini))
                              if key.startswith("nxm-") else ())
        check_pi_entries(rtl, [(pc, channel, entry)], ma10_entry)
        assert read_ticks(rtl) == (count, ma10 if memory == "ma10" else it0)

    source, checks = cpa_nxm_operand_fixture(reg)
    rtl = compare_fixture(source.stem, source, checks, (40, 15127),
                          sim_extra=("--ini", str(nxm_ini)))
    assert read_ticks(rtl) == ((40, 15103) if memory == "ma10" else (40, 25168))

    # SIMH's clock is host-scheduled, so the raw clock flag may
    # reassert after the clear. Both guests must see IRQ disabled.
    # The deterministic RTL also has an exact raw-status witness.
    source, checks = cpa_clock_fixture(reg)
    expected = (6750, 837540) if memory == "ma10" else (2386, 845815)
    rtl = compare_fixture(source.stem, source, checks, expected,
                          extra=("--step-limit", "200000", "--timeout", "25"),
                          rtl_checks=("after_flag=0",))
    check_pi_entries(rtl, [("001014", 4, 129)])
    assert read_ticks(rtl) == ((6750, 837520) if memory == "ma10"
                               else (2386, 845815))

    protection_cases = {
        "ka10-protection-read": (34, 4190, 4166, 11385, "001015", 202, False),
        "ka10-protection-write": (34, 4212, 4188, 11407, "001016", 180, True),
        "ka10-relocation-lower": (30, 4574, 4574, 13977, "001017", 202, False),
        "ka10-relocation-upper-write": (29, 3732, 3732, 10773, "001016", 202, False),
        "ka10-relocation-upper-readonly": (28, 3630, 3630, 10337, "001016", 180, True),
    }
    # DEC-10-HGAA-D section 2.14 permits the offending PC or the next
    # PC. The RTL aborts a protected read before ET0 increments PC.
    for name, source, checks in (*protection_fixtures(reg),
                                 *((n, s, c) for n, s, c, _ in relocation_fixtures(reg))):
        count, fetch, ma10, it0, pc, entry, write = protection_cases[name]
        common = tuple(c for c in checks if not c.startswith("saved_delta="))
        rtl = compare_fixture(name, source, common, (count, fetch),
                              sim_checks=("saved_delta=0",),
                              rtl_checks=("saved_delta=0" if write else
                                          "saved_delta=777777777777",))
        check_pi_entries(rtl, [(pc, 3, entry)], 51, 110, 51)
        assert read_ticks(rtl) == (count, ma10 if memory == "ma10" else it0)

    for name, source, checks, write in protection_boundary_fixtures(reg):
        common = tuple(c for c in checks if not c.startswith("saved_delta="))
        count, ticks, it0 = (49, 7406, 24519) if write else (49, 7384, 24497)
        rtl = compare_fixture(name, source, common, (count, ticks),
                              sim_checks=("saved_delta=0",),
                              rtl_checks=("saved_delta=0" if write else
                                          "saved_delta=777777777777",))
        check_pi_entries(rtl, [("001034" if write else "001033", 3,
                               180 if write else 202)], 51, 110, 51)
        assert read_ticks(rtl) == (count, ticks if memory == "ma10" else it0)

    jen_cases = {
        "ka10-jen-identity": (57, 6818, 6799, 19783, "001016", "001024"),
        "ka10-jen-relocated": (60, 8780, 8761, 27337, "001021", "001027"),
    }
    for name, source, checks in jen_fixtures(reg):
        count, fetch, ma10, it0, first_pc, second_pc = jen_cases[name]
        rtl = compare_fixture(name, source, checks, (count, fetch))
        check_pi_entries(rtl, [(first_pc, 3, 329), (second_pc, 3, 180)],
                         (70, 51), 110, 51)
        assert read_ticks(rtl) == (count, ma10 if memory == "ma10" else it0)

    user_io_cases = {
        "ka10-user-io-identity": (57, 6614, 6595, 18973, "001046"),
        "ka10-user-io-relocated": (60, 11012, 10993, 36145, "001051"),
    }
    for name, source, checks in user_io_fixtures(reg):
        count, fetch, ma10, it0, pc = user_io_cases[name]
        rtl = compare_fixture(name, source, checks, (count, fetch))
        check_pi_entries(rtl, [(pc, 3, 329)], 70, 110, 51)
        assert read_ticks(rtl) == (count, ma10 if memory == "ma10" else it0)

    def check_uuo_entries(path, expected, local=False):
        # A local user vector is relocated; its virtual address stays 041.
        report = (path / "guest.report.txt").read_text()
        entries = re.findall(r"^KA10_RTL_UUO_ENTRY (.+)$", report, re.M)
        assert entries == [
            "%s 000041 %s %d" % (pc, op, ma10 if memory == "ma10" else it0)
            for pc, op, ma10, it0 in expected
        ], entries
        vectors = re.findall(r"^KA10_RTL_INTERVAL 000041 264 (\d+)$", report, re.M)
        assert vectors == [
            ("134" if local and int(op, 8) <= 0o37 else "129")
            if memory == "ma10" else "458" for pc, op, _, _ in expected]
        fetch = re.findall(r"^KA10_RTL_UUO_FETCH (.+)$", report, re.M)
        assert fetch == (["%s 000041 %s %d" %
                          (pc, op, 112 if mt == 88 else 117)
                          for pc, op, mt, _ in expected] if memory == "ma10" else [])

    for name, source, checks in user_privilege_trap_fixtures(reg):
        rtl = compare_fixture(name, source, checks, (23, 2653))
        check_uuo_entries(rtl, [("001005", "254" if name.endswith("-halt")
                                 else "700", 98, 340)])
        assert read_ticks(rtl) == (23, 2648 if memory == "ma10" else 8731)
    source, checks = uuo_return_fixture(reg)
    rtl = compare_fixture(source.stem, source, checks, (33, 3426))
    check_uuo_entries(rtl, [("001006", "700", 98, 326),
                            ("001014", "254", 100, 350)])
    assert read_ticks(rtl) == (33, 3438 if memory == "ma10" else 11796)

    for name, source, checks in local_uuo_fixtures(reg):
        user = name.endswith("-user")
        count, fetch, ma10, it0 = ((265, 49322, 49925, 184509) if user
                                    else (251, 27227, 27971, 103856))
        rtl = compare_fixture(name, source, checks, (count, fetch))
        expected = [("%06o" % ((0o1012 if user else 0o1003) + i),
                     "%03o" % (i+1), 98 if user else 88, 340)
                    for i in range(31)]
        if user:
            expected.append(("001051", "254", 98, 340))
        check_uuo_entries(rtl, expected, local=user)
        assert read_ticks(rtl) == (count, ma10 if memory == "ma10" else it0)

    # Explicit monitor and reserved UUOs: the first is indexed,
    # the second indirect, all remaining operations direct. Check
    # both architectural vector addresses and their exact intervals.
    matrix_cases = {
        "ka10-monitor-uuo-executive": (302, 31754, 32522, 118580, 0o1004),
        "ka10-monitor-uuo-user": (310, 37133, 37755, 138424, 0o1011),
        "ka10-reserved-uuo-executive": (199, 21551, 22103, 82126, 0o1006),
        "ka10-reserved-uuo-user": (205, 25699, 26150, 97392, 0o1013),
    }
    for name, source, checks in monitor_uuo_fixtures(reg):
        count, fetch, ma10, it0, pc = matrix_cases[name]
        rtl = compare_fixture(name, source, checks, (count, fetch),
                              extra=("--step-limit", "1000"))
        assert read_ticks(rtl) == (count, ma10 if memory == "ma10" else it0)
        user = name.endswith("-user")
        reserved = "-reserved-" in name
        ops = list(range(0o100, 0o130)) if reserved else [0, *range(0o40, 0o100)]
        vector = 0o61 if reserved else 0o41
        # Explicit expectations from the observed hardware pulse boundaries.
        expected = [(pc+i, vector, op,
                     (112 if user else 102) if i == 0 else
                     (149 if user else 138) if i == 1 else (98 if user else 88),
                     568 if i == 1 else 340,
                     (131 if user else 126) if i == 0 else
                     (168 if user else 162) if i == 1 else (117 if user else 112))
                    for i, op in enumerate(ops)]
        if user:
            expected.append((pc+len(ops), 0o41, 0o254, 98, 340, 117))
        report = (rtl / "guest.report.txt").read_text()
        for kind, tick_index in (("ENTRY", 3 if memory == "ma10" else 4), ("FETCH", 5)):
            rows = re.findall(r"^KA10_RTL_UUO_" + kind + r" (.+)$", report, re.M)
            assert rows == ([] if kind == "FETCH" and memory == "161c" else
                            ["%06o %06o %03o %d" % (e[0], e[1], e[2], e[tick_index])
                             for e in expected]), (name, kind, rows)
        vectors = re.findall(r"^KA10_RTL_INTERVAL (0000[46]1) 264 (\d+)$", report, re.M)
        assert vectors == [("%06o" % e[1], "129" if memory == "ma10" else "458")
                           for e in expected], (name, vectors)

    integer_cases = {
        "ka10-integer-imul-core": (126, 19100, 19076, 62222),
        "ka10-integer-mul-core": (126, 18942, 18918, 62064),
        "ka10-integer-idiv-core": (126, 22814, 22790, 65936),
        "ka10-integer-div-core": (126, 23080, 23056, 66202),
        "ka10-integer-imul-fast": (112, 16714, 16690, 48602),
        "ka10-integer-mul-fast": (112, 16584, 16560, 48472),
        "ka10-integer-idiv-fast": (112, 20456, 20432, 52344),
        "ka10-integer-div-fast": (112, 20722, 20698, 52610),
        "ka10-double-ashc": (65, 10752, 10728, 29645),
        "ka10-double-rotc": (65, 10752, 10728, 29645),
        "ka10-double-lshc": (65, 10752, 10728, 29645),
    }
    for name, source, checks in (*integer_mode_fixtures(reg), *double_shift_fixtures(reg)):
        count, fetch, ma10, it0 = integer_cases[name]
        rtl = compare_fixture(name, source, checks, (count, fetch))
        assert read_ticks(rtl) == (count, ma10 if memory == "ma10" else it0)
        # Each mode is independently observed in the ordinary timing
        # records, not inferred from the source or a guest's result.
        report = (rtl / "guest.report.txt").read_text()
        ops = re.findall(r"^KA10_RTL_INTERVAL [0-7]+ ([0-7]+) [0-9]+$", report, re.M)
        if name.startswith("ka10-double-"):
            op = {"ashc":"244", "rotc":"245", "lshc":"246"}[name.split("-")[-1]]
            assert ops.count(op) == 13
        else:
            base = {"imul":0o220, "mul":0o224, "idiv":0o230, "div":0o234}[name.split("-")[2]]
            for mode in range(4):
                assert ops.count("%03o" % (base+mode)) == (2 if mode == 1 else 4)

    source, checks = reserved_control_fixture(reg)
    rtl = compare_fixture(source.stem, source, checks, (18, 1724), ("247", "257"))
    assert read_ticks(rtl) == (18, 1700 if memory == "ma10" else 6196)
    source, checks = xct_fixture(reg)
    rtl = compare_fixture(source.stem, source, checks, (20, 1655), ("256",)*7)
    assert read_ticks(rtl) == (20, 1631 if memory == "ma10" else 5736)
    report = (rtl / "guest.report.txt").read_text()
    xct_pcs = re.findall(r"^KA10_RTL_INTERVAL ([0-7]+) 256 [0-9]+$", report, re.M)
    assert xct_pcs == ["001000", "001001", "001021", "001002",
                       "001004", "001006", "001012"], xct_pcs
    # The outer XCT has not completed at the target fetch boundary.
    rejected = reg.run("ka10-xct-limit", "ka10", "ka10-rtl", source, (),
                       result=125, stop="BACKEND_ERROR",
                       extra=("--step-limit", "1"), env=env)
    assert "incomplete XCT at limit" in (rejected / "guest-backend.stderr").read_text()
    assert tag not in (rejected / "guest.report.txt").read_text()

    alternate_vectors = {
        "pushj": (18, 2566, 2586, 6621, "260", 126, 357),
        "jsp": (18, 2411, 2431, 5935, "265", 72, 250),
        "jsa": (20, 2705, 2725, 7079, "266", 117, 357),
        "jrst": (15, 2113, 2133, 5021, "254", 72, 250),
        "aos": (14, 2045, 2065, 4793, "350", 132, 487),
    }
    user_vectors = {
        "pushj": (42, 6394, 6418, 20357, "260", 127, 357),
        "jsp": (41, 6199, 6223, 19671, "265", 73, 250),
        "aos": (38, 6012, 6012, 19355, "350", 138, 487),
    }
    for name, source, checks in (*pi_vector_fixtures(reg), *pi_user_vector_fixtures(reg)):
        user = "-user-" in name
        count, ma10, fetch, it0, op, mt, vt = (user_vectors if user else alternate_vectors)[name.split("-")[-1]]
        rtl = compare_fixture(name, source, checks, (count, fetch))
        assert read_ticks(rtl) == (count, ma10 if memory == "ma10" else it0)
        check_pi_entries(rtl, [("001021" if user else "001011", 1, 134 if user else 129)],
                         51 if user else 46, mt, 51 if user else 50, op, vt)
        if user:
            report = (rtl / "guest.report.txt").read_text()
            assert re.findall(r"^KA10_RTL_UUO_ENTRY (.+)$", report, re.M) == [
                "001026 000041 040 " + ("117" if memory == "ma10" else "458")]
    source, checks = pi_blt_fixture(reg)
    rtl = compare_fixture(source.stem, source, checks, (25, 18548),
                          sim_extra=("--ini", str(nxm_ini)))
    assert read_ticks(rtl) == (25, 18524 if memory == "ma10" else 24944)
    check_pi_entries(rtl, [("001014", 5, 309)], 50)
    report = (rtl / "guest.report.txt").read_text()
    assert re.findall(r"^KA10_RTL_INTERVAL 001014 251 ([0-9]+)$", report, re.M) == (
        ["5380", "10235"] if memory == "ma10" else ["6130", "10408"])

    for name, source, checks in byte_restart_fixtures(reg):
        load = name.endswith("ildb")
        rtl = compare_fixture(name, source, checks, (49, 7267 if load else 7345),
                              rtl_checks=("seen_delta=0",), sim_checks=("seen_delta=1",))
        assert read_ticks(rtl) == (49, (7262 if load else 7321) if memory == "ma10" else
                                    (22619 if load else 22682))
        check_pi_entries(rtl, [("001020", 3, 134)], 51, 110, 51)
        report = (rtl / "guest.report.txt").read_text()
        op = "134" if load else "136"
        rows = re.findall(r"^KA10_RTL_INTERVAL 001020 " + op + r" ([0-9]+)$", report, re.M)
        assert rows == (["226", "496" if load else "555"] if memory == "ma10" else
                        ["558", "927" if load else "990"]), rows
    for name, source, checks in byte_pi_fixtures(reg):
        load = name.endswith("ildb")
        rtl = compare_fixture(name, source, checks, (30, 9272 if load else 9350),
                              sim_extra=("--ini", str(nxm_ini)))
        assert read_ticks(rtl) == (30, (9254 if load else 9332) if memory == "ma10" else
                                    (16538 if load else 16796))
        check_pi_entries(rtl, [("001011", 5, 6)], 6, 105, 12, "264", 258)
        report = (rtl / "guest.report.txt").read_text()
        op = "134" if load else "136"
        rows = re.findall(r"^KA10_RTL_INTERVAL 001011 " + op + r" ([0-9]+)$", report, re.M)
        assert rows == (["5212", "524" if load else "578"] if memory == "ma10" else
                        ["5384", "940" if load else "998"]), rows
    nxm_byte_ticks = {"ildb": (8601, 8581, 15287), "idpb": (8654, 8634, 15340),
                      "ldb": (8585, 8565, 15271), "dpb": (8638, 8618, 15324)}
    for name, source, checks in byte_nxm_fixtures(reg):
        fetch, ma10, it0 = nxm_byte_ticks[name.split("-")[-1]]
        rtl = compare_fixture(name, source, checks, (28, fetch), sim_extra=("--ini", str(nxm_ini)))
        assert read_ticks(rtl) == (28, ma10 if memory == "ma10" else it0)
        check_pi_entries(rtl, [("001011", 5, 129)])

    split_rmw = {"setzb": (4025, 11930, 187), "imulb": (4403, 12484, 134),
                 "fadb": (4169, 12250, 134), "idpb": (4498, 12677, 134),
                 "hllzm": (4032, 11937, 180), "setcab": (4032, 11937, 180),
                 "setob": (4025, 11930, 187)}
    for name, source, checks, combined in rmw_protection_fixtures(reg):
        op = name.split("-")[-1]
        ma10, it0, entry = (4014, 11919, 198) if combined else split_rmw[op]
        rtl = compare_fixture(name, source, checks, (32, ma10),
                              rtl_checks=("seen_delta=" + ("0" if combined else "1"),),
                              sim_checks=("seen_delta=1",))
        assert read_ticks(rtl) == (32, ma10 if memory == "ma10" else it0)
        check_pi_entries(rtl, [("001015" if combined else "001016", 3, entry)], 51, 110, 51)
    rmw_nxm_ticks = {"addb": (29, 8701, 8721, 15926), "aosa": (28, 8559, 8579, 15439),
                     "exch": (29, 8693, 8713, 15918), "moves": (29, 8685, 8705, 15910),
                     "setmb": (29, 8685, 8705, 15910), "imulb": (29, 14010, 14030, 21235)}
    for name, source, checks in rmw_nxm_fixtures(reg):
        op = name.split("-")[-1]
        count, ma10, fetch, it0 = rmw_nxm_ticks[op]
        rtl = compare_fixture(name, source, checks, (count, fetch), sim_extra=("--ini", str(nxm_ini)))
        assert read_ticks(rtl) == (count, ma10 if memory == "ma10" else it0)
        check_pi_entries(rtl, [("001013" if op == "aosa" else "001012", 5, 129)])

    rmw_restart_ticks = {"addb": (39, 5002, 5009, 15426),
                         "aosa": (38, 4855, 4862, 14939),
                         "exch": (39, 4994, 5001, 15418)}
    for name, source, checks in rmw_restart_fixtures(reg):
        count, ma10, fetch, it0 = rmw_restart_ticks[name.split("-")[-1]]
        rtl = compare_fixture(name, source, checks, (count, fetch),
                              rtl_checks=("seen_delta=0",), sim_checks=("seen_delta=1",))
        assert read_ticks(rtl) == (count, ma10 if memory == "ma10" else it0)
        check_pi_entries(rtl, [("001015", 3, 198)], 51, 110, 51)
        report = (rtl / "guest.report.txt").read_text()
        assert re.findall(r"^KA10_RTL_UUO_ENTRY (.+)$", report, re.M) == [
            "001017 000041 040 " + ("100" if memory == "ma10" else "350")]

    double_rmw_ticks = {"mulb": (4576, 13156), "idivb": (4856, 13436),
                        "divb": (4868, 13448)}
    for name, source, checks in rmw_double_protection_fixtures(reg):
        ma10, it0 = double_rmw_ticks[name.split("-")[-1]]
        rtl = compare_fixture(name, source, checks, (34, ma10))
        assert read_ticks(rtl) == (34, ma10 if memory == "ma10" else it0)
        check_pi_entries(rtl, [("001017", 3, 134)], 51, 110, 51)

    indirect_alarm_ticks = {
        "nxm-move": (38, 9620, 9640, 19589, 129),
        "nxm-aosa": (37, 9523, 9543, 19147, 129),
        "protect-move": (38, 5082, 5089, 15475, 144),
        "protect-aosa": (37, 4982, 4987, 15043, 134),
    }
    for name, source, checks in indirect_alarm_fixtures(reg):
        count, ma10, fetch, it0, entry = indirect_alarm_ticks[name.removeprefix("ka10-indirect-")]
        nxm = "-nxm-" in name
        rtl = compare_fixture(name, source, checks, (count, fetch),
                              sim_extra=("--ini", str(nxm_ini)))
        assert read_ticks(rtl) == (count, ma10 if memory == "ma10" else it0)
        check_pi_entries(rtl, [("001021" if name.endswith("move") else "001022",
                               5 if nxm else 3, entry)],
                         46 if nxm else 51, 109 if nxm else 110, 50 if nxm else 51)
    for name, source, checks in indirect_clock_fixtures(reg):
        user = "-user-" in name
        count, ma10, fetch, it0 = (41, 836345, 836339, 844574) if user else (24, 835248, 835262, 840295)
        rtl = compare_fixture(name, source, checks, (count, fetch),
                              extra=("--step-limit", "1000000", "--timeout", "25"))
        assert read_ticks(rtl) == (count, ma10 if memory == "ma10" else it0)
        pc = "001016" if user else "001007"
        check_pi_entries(rtl, [(pc, 4, 6)], 6, 110 if user else 109, 17 if user else 16)
        report = (rtl / "guest.report.txt").read_text()
        rows = re.findall(r"^KA10_RTL_INTERVAL " + pc + r" 200 ([0-9]+)$", report, re.M)
        expected_rows = (["830580", "215"] if user else ["832140", "206"]) if memory == "ma10" else (["825793", "905"] if user else ["831183", "905"])
        assert rows == expected_rows, rows
        if user:
            assert re.findall(r"^KA10_RTL_UUO_ENTRY (.+)$", report, re.M) == [
                "001017 000041 040 " + ("98" if memory == "ma10" else "347")]

    for name, source, checks in instruction_fetch_fault_fixtures(reg):
        kind = name.split("-")[-1]
        count, ma10, it0, fault_pc, alarm, action = {
            "nxm": (25, 2955, 9497, "040000", "NXM", "UUO"),
            "protect": (26, 3195, 9993, "002000", "PROTECTION", "UUO"),
            "pending": (34, 9276, 17787, "002000", "PROTECTION", "PI"),
        }[kind]
        rtl = compare_fixture(name, source, checks, (count, None),
                              sim_extra=("--ini", str(nxm_ini)), fetch_fault=True)
        assert read_ticks(rtl) == (count, ma10 if memory == "ma10" else it0)
        report = (rtl / "guest.report.txt").read_text()
        rows = re.findall(r"^KA10_RTL_IFETCH_FAULT ([0-7]+)\s+(\w+)\s+(\w+) ([0-9]+)$", report, re.M)
        assert rows == [(fault_pc, alarm, action, "5012" if kind == "nxm" else "24")], rows
        if action == "PI":
            assert re.findall(r"^KA10_RTL_PI_ENTRY (.+)$", report, re.M) == ["002000 000052 30"]
            assert "KA10_RTL_UUO_ENTRY " not in report
        else:
            ticks = (5060 if kind == "nxm" else 77) if memory == "ma10" else (5064 if kind == "nxm" else 112)
            assert re.findall(r"^KA10_RTL_UUO_ENTRY (.+)$", report, re.M) == [fault_pc + " 000041 000 " + str(ticks)]
            assert "KA10_RTL_PI_ENTRY " not in report

    # Unlike a completed-word PI, a protection abort preserves the
    # original AC and PC even after earlier destination writes.
    blt_protect_ticks = {
        "source": (8065, 8070, 26435, 281, 345, 1074),
        "destination": (8136, 8141, 26761, 183, 416, 1400),
        "source-first": (7815, 7820, 25616, 184, 95, 255),
        "destination-first": (7886, 7891, 25845, 183, 166, 484),
        "upper-readonly": (7886, 7891, 25845, 183, 166, 484),
    }
    for name, source, checks in blt_protection_fixtures(reg):
        ma10, fetch, it0, entry, partial_ma10, partial_161c = blt_protect_ticks[name.removeprefix("ka10-blt-protect-")]
        rtl = compare_fixture(name, source, checks, (59, fetch))
        assert read_ticks(rtl) == (59, ma10 if memory == "ma10" else it0)
        check_pi_entries(rtl, [("001031", 3, entry)], 51, 110, 51)
        report = (rtl / "guest.report.txt").read_text()
        rows = re.findall(r"^KA10_RTL_INTERVAL 001031 251 ([0-9]+)$", report, re.M)
        assert rows == ([str(partial_ma10), "441"] if memory == "ma10" else [str(partial_161c), "1503"]), rows
        assert re.findall(r"^KA10_RTL_UUO_ENTRY (.+)$", report, re.M) == [
            "001032 000041 040 " + ("98" if memory == "ma10" else "439")]

    pi_data_ticks = {
        "ka10-pi-datai": (28, 4142, 4143, 12466, 221, 403),
        "ka10-pi-datao": (28, 4141, 4142, 12463, 244, 600),
        "ka10-pi-blki": (28, 4219, 4220, 12720, 298, 657),
        "ka10-pi-blko": (28, 4217, 4218, 12706, 320, 843),
        "ka10-pi-blki-overflow": (38, 5436, 5437, 16902, 303, 662),
        "ka10-pi-blko-overflow": (38, 5439, 5440, 16893, 325, 848),
        "ka10-pi-user-datai": (45, 6332, 6356, 21051, 227, 408),
        "ka10-pi-user-blki-overflow": (58, 7931, 7955, 26629, 314, 667),
    }
    for name, source, checks in (*pi_data_vector_fixtures(reg), *pi_user_data_vector_fixtures(reg)):
        user = "-user-" in name
        overflow = name.endswith("-overflow")
        count, ma10, fetch, it0, vec_ma10, vec_161c = pi_data_ticks[name]
        rtl = compare_fixture(name, source, checks, (count, fetch))
        assert read_ticks(rtl) == (count, ma10 if memory == "ma10" else it0)
        pc = "001031" if user else "001022"
        check_pi_entries(rtl, [(pc, 4, 134 if user else 129)], 51 if user else 46,
                         vec_ma10, 51 if user else 50, "700", vec_161c)
        report = (rtl / "guest.report.txt").read_text()
        rows = re.findall(r"^KA10_RTL_PI_OVERFLOW (.+)$", report, re.M)
        assert rows == ([pc + " 000051 " + str(vec_ma10 if memory == "ma10" else vec_161c)] if overflow else []), rows
        odd = re.findall(r"^KA10_RTL_INTERVAL 000051 264 ([0-9]+)$", report, re.M)
        odd_ticks = (105, 258) if name == "ka10-pi-blko-overflow" else (124, 453)
        assert odd == ([str(odd_ticks[memory == "161c"])] if overflow else []), odd
        assert re.findall(r"^KA10_RTL_UUO_ENTRY (.+)$", report, re.M) == [
            ("001033" if user else "001031") + " 000041 040 " +
            (("117" if user else "98") if memory == "ma10" else ("458" if user else "347"))]
    for name, source, checks in ordinary_block_io_fixtures(reg):
        ma10, fetch, it0 = (2695, 2700, 9223) if name.endswith("blki") else (2681, 2686, 9185)
        rtl = compare_fixture(name, source, checks, (18, fetch))
        assert read_ticks(rtl) == (18, ma10 if memory == "ma10" else it0)
        report = (rtl / "guest.report.txt").read_text()
        assert "KA10_RTL_PI_ENTRY " not in report and "KA10_RTL_PI_OVERFLOW " not in report
        assert re.findall(r"^KA10_RTL_UUO_ENTRY (.+)$", report, re.M) == [
            "001021 000041 040 " + ("98" if memory == "ma10" else "347")]

    # A trap consumes a budget slot. Do not stop midway through the
    # vector transition, where the PC is not the next fetch address.
    name, source, _ = next(user_privilege_trap_fixtures(reg))
    for limit, pc, count in ((5, "001005", 5), (7, "001011", 6)):
        limited = reg.run("ka10-uuo-limit-%d" % limit, "ka10", "ka10-rtl",
                          source, ("trapword=0",), result=124,
                          stop="STEP_LIMIT", extra=("--step-limit", str(limit)), env=env)
        report = (limited / "guest.report.txt").read_text()
        assert "P10RUN_STOP_V1 STEP_LIMIT %s %d" % (pc, limit) in report
        assert read_ticks(limited)[0] == count
        if limit == 7:
            check_uuo_entries(limited, [("001005", "700", 98, 340)])
        else:
            assert "KA10_RTL_UUO_" not in report
    rejected = reg.run("ka10-uuo-limit-6", "ka10", "ka10-rtl", source, (),
                       result=125, stop="BACKEND_ERROR",
                       extra=("--step-limit", "6"), env=env)
    assert "incomplete monitor UUO at limit" in (rejected / "guest-backend.stderr").read_text()
    assert tag not in (rejected / "guest.report.txt").read_text()
    for name, code, message in (
            ("vector", source.read_text().replace("vector: jsr handler",
                                                  "vector: jrst handler"),
             "unsupported monitor UUO vector"),
            ("indirect", source.read_text().replace("fault: coni 0,cell",
                                                    "fault: coni 0,@cell"),
             "user privilege trap not qualified")):
        rejected_source = reg.fixture("ka10-uuo-reject-" + name, code)
        rejected = reg.run("ka10-uuo-reject-" + name, "ka10", "ka10-rtl",
                           rejected_source, (), result=125, stop="BACKEND_ERROR", env=env)
        assert message in (rejected / "guest-backend.stderr").read_text()
        assert tag not in (rejected / "guest.report.txt").read_text()

    source = reg.fixture("ka10-rtl-bound", """.text
.globl __start
.globl got
__start:
    movei 1,5
    movem 1,got
    jrst 4,0
.data
got: .word 0
""")
    normal = reg.run("ka10-rtl-halt", "ka10", "ka10-rtl", source, ("got=5",),
                     stop="HALT", extra=("--step-limit", "3"), env=env)
    limited = reg.run("ka10-rtl-limit", "ka10", "ka10-rtl", source, ("got=5",),
                      result=124, stop="STEP_LIMIT", extra=("--step-limit", "2"), env=env)
    assert read_ticks(normal) == read_ticks(limited)
    if memory == "ma10":
        full = read_fetch(normal)
        partial = read_fetch(limited)
        assert full[0] == 2 and partial[0] == 1, (full, partial)
        assert 0 < partial[1] < full[1], (full, partial)
    reg.run("ka10-rtl-wrong-word", "ka10", "ka10-rtl", source, ("got=6",),
            result=1, stop="HALT", env=env)
    unknown = reg.fixture("ka10-rtl-unsupported", """.text
.globl __start
__start:
    xct 1
    jrst 4,0
""")
    rejected = reg.run("ka10-rtl-unsupported", "ka10", "ka10-rtl", unknown, (),
                       result=125, stop="BACKEND_ERROR", env=env)
    assert tag not in (rejected / "guest.report.txt").read_text()
    # External I/O and PI data functions remain unqualified.
    for name, instruction in (("external-datai", "datai 120,got"),
                              ("pi-datai", "datai 4,got")):
        source = reg.fixture("ka10-rtl-reject-" + name, """.text
.globl __start
__start:
    """ + instruction + """
    jrst 4,0
.data
got: .word 0
""")
        rejected = reg.run("ka10-rtl-reject-" + name, "ka10", "ka10-rtl",
                           source, (), result=125, stop="BACKEND_ERROR", env=env)
        assert tag not in (rejected / "guest.report.txt").read_text()
    # A discarded fetch must not consume a guest instruction budget.
    source, _ = pi_dispatch_fixture(reg)
    for limit, checks, pc, entered in (
            (6, ("got=0", "resumed=0"), "001006", False),
            (7, ("got=0", "resumed=0"), "001013", True),
            (10, ("got=123", "resumed=0"), "001006", True)):
        limited = reg.run("ka10-pi-limit-%d" % limit, "ka10", "ka10-rtl",
                          source, checks, result=124, stop="STEP_LIMIT",
                          extra=("--step-limit", str(limit)), env=env)
        report = (limited / "guest.report.txt").read_text()
        assert "P10RUN_STOP_V1 STEP_LIMIT %s %d" % (pc, limit) in report
        assert read_ticks(limited)[0] == limit
        if entered:
            check_pi_entry(limited, 1)
        else:
            assert "KA10_RTL_PI_" not in report

    # Reject still-unqualified vector forms and JRST 10/JEN without PIH.
    for name, text, message in (
            ("vector-movei", source.read_text().replace("vector: jsr handler",
                                                       "vector: movei 1,123"),
             "unsupported PI vector instruction"),
            ("ordinary-jsr", ".text\n.globl __start\n__start: jsr target\n"
             "jrst 4,0\ntarget: .word 0\n jrst 4,0\n",
             "ordinary JSR not qualified"),
            ("dismiss-without-hold", ".text\n.globl __start\n__start: jrst 10,target\n"
             "target: jrst 4,0\n", "JRST 10 outside interrupt handler"),
            ("jen-without-hold", ".text\n.globl __start\n__start: jrst 12,target\n"
             "target: jrst 4,0\n", "JRST 10 outside interrupt handler")):
        rejected_source = reg.fixture("ka10-pi-reject-" + name, text)
        rejected = reg.run("ka10-pi-reject-" + name, "ka10", "ka10-rtl",
                           rejected_source, (), result=125, stop="BACKEND_ERROR", env=env)
        assert message in (rejected / "guest-backend.stderr").read_text()
        assert tag not in (rejected / "guest.report.txt").read_text()
    # Keep the existing watchdog bounded even when a clock-enabled
    # indirect chain makes memory progress without accepting PI.
    _, source, _ = next(indirect_clock_fixtures(reg))
    for name, old, new in (("clock-disabled", "cono 0,3004", "cono 0,5004"),
                           ("pi-disabled", "cono 4,200", "cono 4,10000")):
        src = reg.fixture("indirect-" + name, source.read_text().replace(old, new, 1))
        rejected = reg.run(name + "-" + memory, "ka10", "ka10-rtl", src, (),
                           result=125, stop="BACKEND_ERROR",
                           extra=("--step-limit", "1000000"), env=env)
        assert "KA10 RTL stalled" in (rejected / "guest-backend.stderr").read_text()
        assert tag not in (rejected / "guest.report.txt").read_text()
    _, source, _ = next(x for x in pi_data_vector_fixtures(reg) if x[0] == "ka10-pi-blki-overflow")
    bad = reg.fixture("ka10-pi-odd-invalid", source.read_text().replace("odd: jsr handler", "odd: movei 1,123"))
    for name, src, limit, message in (("odd-invalid", bad, 600, "unsupported odd PI vector instruction"),
                                     ("overflow-limit", source, 19, "incomplete PI entry at limit")):
        rejected = reg.run(name + "-" + memory, "ka10", "ka10-rtl", src, (),
                           result=125, stop="BACKEND_ERROR", extra=("--step-limit", str(limit)), env=env)
        assert message in (rejected / "guest-backend.stderr").read_text()
        assert tag not in (rejected / "guest.report.txt").read_text()
    print("KA10 RTL", memory, "PASS", reg.WORK)


if __name__ == "__main__":
    main()
