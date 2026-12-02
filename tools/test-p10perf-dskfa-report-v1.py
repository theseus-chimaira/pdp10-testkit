#!/usr/bin/env python3
"""Check complete DSKFA reporting and rejection of invalid input.

The generated full summary is synthetic test data, not a measurement.
The supplied checkpoint is actual validated finite-loop evidence.
"""
import argparse
import copy
import importlib.util
import json
import os
from pathlib import Path
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", type=Path, default=Path.home() /
                        "git/daimos-tools/p10perf-dskfa-report-v1.py")
    parser.add_argument("--extraction", type=Path, required=True)
    parser.add_argument("--reference", type=Path, default=Path.home() /
                        "git/daimos-tools/p10perf-reference-v1/ks10-v1.tsv")
    parser.add_argument("--checkpoint", type=Path, required=True)
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("report", args.tool)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    _, entries, digest = m.dskfa.load(args.extraction)
    rows, stats = m.compare(args.extraction, args.reference,
                            args.checkpoint, checkpoint=True)
    assert len(rows) == 123 and not stats["complete"]
    assert stats["measured"] == sum(r[2] is not None for r in rows)
    # Construct a schema-correct full synthetic summary.
    observations = []
    raw = {}
    for address, entry in entries.items():
        groups = entry["groups_per_loop"]["cache_allowed"]
        ticks = groups * 20
        raw[address] = ticks * 150 // groups
        observations.append({
            "case": entry["case"], "measurement_address": address,
            "layout": "cache_allowed", "rtl_cache_enabled": True,
            "native_t_clock": True, "groups": groups,
            "fpga_t_samples": ticks, "phase1_clocks": ticks,
            "experimental_raw_ns": raw[address], "refresh_done": 1})
    synthetic = {
        "schema": "p10perf-dskfa-rtl-paged-v8", "calibrated": False,
        "extraction_sha256": digest, "timex_ac0": "265000035054",
        "ept_421": "255000000000", "observations": observations,
        "corrected": {"cache-on": m.dskfa.calculate(entries, raw)}}
    tmp = Path(os.environ.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10perf-dskfa-report-test-v1.",
                                     dir=tmp) as name:
        p = Path(name) / "summary-v1.json"
        def check(data):
            p.write_text(json.dumps(data), encoding="ascii")
            return m.compare(args.extraction, args.reference, p)

        rows, stats = check(synthetic)
        assert stats["complete"] and stats["measured"] == 123
        assert stats["observations"] == 125
        assert [r[2] for r in rows] == [
            r["corrected_ns"] for r in synthetic["corrected"]["cache-on"]]
        for field, value in (
                ("layout", "cache_inhibited"), ("groups", 1),
                ("experimental_raw_ns", 1), ("refresh_done", 0),
                ("phase1_clocks", 1), ("native_t_clock", False)):
            altered = copy.deepcopy(synthetic)
            altered["observations"][0][field] = value
            try:
                check(altered)
            except ValueError:
                pass
            else:
                raise AssertionError("accepted corrupt " + field)
        for action in ("duplicate", "missing", "corrupt_calculation",
                       "bad_extraction", "calibrated"):
            altered = copy.deepcopy(synthetic)
            if action == "duplicate":
                altered["observations"].append(altered["observations"][0])
            elif action == "missing":
                altered["observations"].pop()
            elif action == "corrupt_calculation":
                altered["corrected"]["cache-on"][0]["corrected_ns"] += 1
            elif action == "bad_extraction":
                altered["extraction_sha256"] = "0"*64
            else:
                altered["calibrated"] = True
            try:
                check(altered)
            except ValueError:
                pass
            else:
                raise AssertionError("accepted " + action)
    print("DSKFA report PASS: complete synthetic run, real checkpoint, "
          "11 invalid inputs rejected")


if __name__ == "__main__":
    main()
