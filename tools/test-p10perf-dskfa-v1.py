#!/usr/bin/env python3
"""Verify DSKFA loop construction and integer correction arithmetic."""
import argparse
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", type=Path, default=Path(os.environ["PDP10_PREFIX"]) /
                        "bin/p10perf-dskfa-word-layout")
    parser.add_argument("--extraction", type=Path, required=True)
    args = parser.parse_args()
    loader = importlib.machinery.SourceFileLoader("dskfa", str(args.tool))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    tool = importlib.util.module_from_spec(spec)
    loader.exec_module(tool)
    source, entries, digest = tool.load(args.extraction)
    by_case = {r["case"]: r for r in entries.values() if r["case"]}
    assert digest and len(entries) == 125
    for layout, end in (("cache_allowed", 0o36000), ("cache_inhibited", 0o40720)):
        for row in entries.values():
            r = tool.loop(source, row, layout)
            start, tail = 0o35104, int(r["aoja_address"], 8)
            words = [int(w, 8) for w in r["words"]]
            assert end <= tail <= end + 2
            assert len(words) == tail - start + 1
            assert words[-1] == 0o344400035104
            group = [int(w, 8) for w in row["words"]]
            assert len(words) - 1 == len(group) * r["groups_per_loop"]
            for i, word in enumerate(words[:-1]):
                expected = group[i % len(group)]
                if expected % (1 << 18) == 1:
                    expected += start + i
                assert word == expected
        # The original JRST .+1 fixture must be relocated at every address.
        r = tool.loop(source, by_case[19], layout)
        assert r["words"][:2] == ["254000035105", "254000035106"]
    # Independent arithmetic examples from the source's ITRCLK/CALC rules.
    row = by_case[5]
    assert tool.itrclk(row, "cache_allowed", 0o35104, 1000, 0o35114) == 2252
    raw = {"031050": 3500, "031060": 6520, "031076": 1220,
           "031106": 1523, "031122": 2130, "031136": 1000, "031155": 1220}
    out = {r["case"]: r for r in tool.calculate(entries, raw)}
    assert [out[i]["corrected_ns"] for i in range(1, 6)] == [151,303,910,0,1220]
    assert out[31]["corrected_ns"] is None
    # Raw self-reference and subtraction must not use a prior corrected result.
    e = {"000003": {"case": None, "corrections": [], "divisor": 1},
         "000013": {"case": 1, "corrections": [
             {"measurement_address": "000003", "sign": -1}], "divisor": 2},
         "000023": {"case": 2, "corrections": [
             {"measurement_address": "000013", "sign": 1},
             {"measurement_address": "000023", "sign": 1}], "divisor": 3}}
    r = tool.calculate(e, {"000003": 10, "000013": 35, "000023": 20})
    assert [v["corrected_ns"] for v in r] == [12,25]
    for bad in ({"031155": -1}, {"031155": 262144}, {"000000": 1}):
        try:
            tool.calculate(entries, bad)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid raw measurement accepted")
    print("DSKFA: 250 complete loop layouts and correction arithmetic PASS")


if __name__ == "__main__":
    main()
