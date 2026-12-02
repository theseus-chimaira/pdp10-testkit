#!/usr/bin/env python3
"""Exercise PDP-6 memory requests and controlled instruction timings."""
import argparse
import importlib.util
from importlib.machinery import SourceFileLoader
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_loader(name, SourceFileLoader(name, str(path)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    prefix = Path(os.environ["PDP10_PREFIX"])
    parser.add_argument("--backend", default=str(prefix / "bin/pdp6-aap-batch-v1"))
    parser.add_argument("--analyzer", default=str(prefix / "bin/p10perf"))
    args = parser.parse_args()
    reg = load("reg", HERE / "test-p10run-backends-v1.py")
    perf = load("perf", args.analyzer)
    env = dict(reg.ENV, P10RUN_NATIVE_RUNNER=args.backend, P10PERF_AAP_V2="1")
    env["P10_AAP_INTERLEAVE_V1"] = "0"
    env.pop("P10PERF_AAP_V3", None)
    env.pop("P10PERF_AAP_V1", None)
    # Values from the current logical scheduler are regression baselines,
    # not assertions about physical PDP-6 instruction execution time.
    # Each row has the new opcode ticks, pre-calibration total ticks, bank wait, carry-model delta, and
    # memory counts including identical setup and MOVEM, excluding HALT.
    # Prior read/write calls took 300 ticks, the RMW restart 150.
    # Independently predict total change from DEC's service timings.
    changes = (80, 120, 195, 2450, 450, 2565)
    cases = (
        ("move-fast", "move 1,2", "200", "7", 5080, 7605, 3505, 0, (2,4,0,5,1,0)),
        ("move-core", "move 1,value", "200", "7", 9200, 7605, 5835, 0, (1,4,0,6,1,0)),
        ("move-index", "move 1,value(3)", "200", "7", 9200, 8155, 5205, 0, (2,4,0,6,1,0)),
        ("move-indirect", "move 1,@ptr", "200", "7", 13900, 8105, 7585, 0, (1,4,0,7,1,0)),
        ("movei", "movei 1,7", "201", "7", 18071, 7305, 3885, 0, (1,4,0,5,1,0)),
        ("add-fast", "add 1,2", "270", "10", 5770, 8155, 3156, 60, (3,4,0,5,1,0)),
        ("add-core", "add 1,value", "270", "10", 9410, 8155, 5205, 0, (2,4,0,6,1,0)),
        ("addm-fast", "addm 1,2\n    move 1,2", "272", "10", 5515, 9606, 3505, 60, (3,4,1,6,1,0)),
        ("addm-core", "addm 1,value\n    move 1,value", "272", "10", 9155, 9606, 9020, 60, (2,4,0,7,1,1)),
        ("ash1", "ash 1,1", "240", "2", 5454, 7979, 3156, 0, (2,4,0,5,1,0)),
        ("ash18", "ash 1,022", "240", "1000000", 6729, 9254, 3156, 0, (2,4,0,5,1,0)),
        ("imul-fast", "imul 1,2", "220", "7", 13151, 14156, 3156, 1440, (3,4,0,5,1,0)),
        ("imul-core", "imul 1,value", "220", "7", 16791, 14156, 4426, 1440, (2,4,0,6,1,0)),
        ("idiv-core", "idiv 1,value", "230", "0", 22400, 18305, 4426, 2780, (2,5,0,6,1,0)),
    )
    profiles = {}
    reports = {}
    for name, op, opcode, expected, ticks, old_total, wait, carry_delta, requests in cases:
        source = reg.fixture("p10perf-cal-" + name + "-v2", """
.text
.globl __start
.globl got
__start:
    movei 1,1
    movei 2,7
    movei 3,0
    %s
    movem 1,got
    jrst 4,0
.data
value: .word 7
ptr: .word value
got: .word 0
""" % op)
        out = reg.run("p10perf-" + name, "pdp6", "aap", source,
                      ("got=" + expected,), stop="HALT", env=env)
        report = out / "guest.report.txt"
        profile = perf.read_report(report)
        assert profile["schema"] == "p10perf-aap-v2"
        assert profile["opcodes"][opcode]["ticks"] == ticks, (name, profile)
        assert profile["ticks"] == old_total + wait + carry_delta + sum(
            count * delta for count, delta in zip(requests, changes)), (name, profile)
        assert tuple(profile["memory_requests"][k] for k in perf.MEMORY_KEYS) == requests
        profiles[name] = profile
        reports[name] = report

    fast, core = profiles["move-fast"], profiles["move-core"]
    # Core service difference plus the extra bank wait in this fixture.
    assert core["ticks"] - fast["ticks"] == 2370 + 5835 - 3505
    assert fast["nominal_memory_service_ns"] == 16940
    assert core["nominal_memory_service_ns"] == 19310
    assert core["nominal_memory_service_ns"] - fast["nominal_memory_service_ns"] == 2370
    assert profiles["ash18"]["opcodes"]["240"]["ticks"] > profiles["ash1"]["opcodes"]["240"]["ticks"]
    original = reports["move-fast"].read_text()
    record = next(line for line in original.splitlines()
                  if line.startswith("P10PERF_MEM_V2 "))
    for i, bad in enumerate((
        original.replace(record, ""),
        original.replace(record, record + "\n" + record),
        original.replace(record, "P10PERF_MEM_V2 1 2 3"),
        original.replace(record, "P10PERF_MEM_V2 999999999 0 0 0 0 0"),
        original.replace("P10PERF_V2 ", "P10PERF_V1 "),
    )):
        path = reg.WORK / ("bad-memory-profile-v2-%d.txt" % i)
        path.write_text(bad)
        try:
            perf.read_report(path)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid memory profile accepted: %d" % i)

    def cli(*argv):
        proc = subprocess.run([sys.executable, args.analyzer, *map(str, argv)],
                              text=True, capture_output=True, check=True)
        return proc.stdout
    reference = cli("memory-reference").splitlines()
    assert len(reference) == 7
    assert "core_read\t2485\t2750" in reference
    assert "core_readwrite\t2485\t3015" in reference
    comparison = cli("compare", "--same-workload", reports["move-core"],
                     reports["move-fast"])
    assert "19310 -> 16940" in comparison
    print("p10perf calibration regression: PASS")
    print("Evidence:", reg.WORK)


if __name__ == "__main__":
    main()
