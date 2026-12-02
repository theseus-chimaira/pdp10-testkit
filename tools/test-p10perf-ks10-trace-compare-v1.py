#!/usr/bin/env python3
"""Check V117/V130R1 payload comparison using validated DSKFA evidence."""
import argparse
import importlib.util
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", type=Path, default=Path.home() /
                        "git/daimos-tools/p10perf-ks10-trace-compare-v1.py")
    parser.add_argument("--v117", type=Path, required=True)
    parser.add_argument("--crom", type=Path, required=True)
    parser.add_argument("--drom", type=Path, required=True)
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("compare", args.tool)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    old, _, _ = m.seq.load_control(args.v117)
    current = m.seq.fpga_rom(args.crom, 4096, 27, m.seq.FPGA_CROM_SHA)
    drom = m.seq.fpga_rom(args.drom, 512, 9, m.seq.FPGA_DROM_SHA)
    reports = []
    for path in (args.before, args.after):
        with path.open(encoding="ascii") as f:
            reports.append(m.summarize(old, current, drom, f))
    before, after = reports
    assert before["count"] == after["count"] == 13770
    assert before["matched_payload_count"] == after["matched_payload_count"] == 13770
    assert before["short_nonshift_intervals"] == 2220
    assert after["short_nonshift_intervals"] == 0
    assert before["interval_ticks"] == 27992
    assert after["interval_ticks"] == 30212
    assert [(r["address"], r["count"]) for r in before["rows"]] == [
        (r["address"], r["count"]) for r in after["rows"]]
    # A boundary marker must agree with the actual IR-load clock.
    def corrupt(stream):
        for line in stream:
            if line.startswith("KSIR " + m.AOJA + " "):
                values = line.split()
                values[2] = str(int(values[2]) + 1)
                line = " ".join(values) + "\n"
            yield line
    with args.after.open(encoding="ascii") as f:
        try:
            m.summarize(old, current, drom, corrupt(f))
        except ValueError as exc:
            assert "AOJA marker" in str(exc), exc
        else:
            raise AssertionError("incorrect boundary accepted")
    print("KS10 trace comparison PASS: before/after and corrupt boundary")


if __name__ == "__main__":
    main()
