#!/usr/bin/env python3
"""Verify distinct KL10 historical timing datasets and their selection."""
import argparse
import csv
import io
import os
from pathlib import Path
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analyzer", default=str(
        Path(os.environ["PDP10_PREFIX"]) / "bin/p10perf"))
    args = parser.parse_args()
    tool = args.analyzer

    def run(*argv):
        return subprocess.check_output([tool, *argv], text=True)

    def table(dataset):
        raw = run("reference", "--machine", "kl10", "--dataset", dataset)
        assert raw.isascii()
        assert "# source=https://" in raw and "# conditions=" in raw
        rows = list(csv.DictReader(io.StringIO("\n".join(
            line for line in raw.splitlines() if not line.startswith("#"))),
            delimiter="\t"))
        assert [int(r["case"]) for r in rows] == list(range(1, 54))
        assert all(None not in r and all(r.values()) for r in rows)
        return rows

    dec = table("dfkfb")
    zotz = table("zotz")
    # Independent numeric oracle, read from DEC pp. 10-27 and 10-28.
    expected = [
        40,40,280,320,320,440,480,520,560,360,680,840,520,
        2520,5580,1040,1840,1880,2160,2800,5720,880,2440,
        2440,4920,10320,1920,3360,1560,1760,680,640,760,1120,
        1160,1000,1440,1800,880,480,480,600,480,520,680,840,
        640,840,640,1920,1880,10000,10000]
    assert [int(r["time_ns"]) for r in dec] == expected
    assert [r["page"] for r in dec] == ["10-27"] * 36 + ["10-28"] * 17
    assert dec[8]["operation"] == "STEOM 0"
    assert dec[50]["time_ns"] == "1880"
    assert [int(r["case"]) for r in zotz if r["status"] == "missing"] == [
        1,27,28,29,30,52,53]
    assert all((r["time_ns"] == "unknown") == (r["status"] == "missing")
               for r in zotz)
    assert all(r["status"] in ("missing", "measured") for r in zotz)
    assert zotz[4]["time_ns"] == "269"
    assert zotz[25]["time_ns"] == "8710"
    assert zotz[50]["time_ns"] == "1480"
    for machine in ("pdp6", "ka10", "ki10", "kl10", "ks10"):
        assert run("reference", "--machine", machine) == run(
            "reference", "--machine", machine, "--dataset", "default")
    for machine in ("pdp6", "ka10", "ki10", "ks10"):
        for dataset in ("dfkfb", "zotz"):
            p = subprocess.run([tool, "reference", "--machine", machine,
                                "--dataset", dataset], capture_output=True)
            assert p.returncode == 2 and not p.stdout
    print("p10perf-kl10-reference-v1: PASS")


if __name__ == "__main__":
    main()
