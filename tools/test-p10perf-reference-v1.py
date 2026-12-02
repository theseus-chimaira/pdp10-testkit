#!/usr/bin/env python3
"""Verify versioned historical timing reference datasets and CLI compatibility."""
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

    def table(machine):
        raw = run("reference", "--machine", machine)
        lines = raw.splitlines()
        assert all(line.isascii() for line in lines)
        if machine != "pdp6":
            assert any(line.startswith("# source=https://") for line in lines)
            assert any(line.startswith("# kind=") for line in lines)
        rows = list(csv.DictReader(io.StringIO("\n".join(
            line for line in lines if not line.startswith("#"))),
            delimiter="\t"))
        assert all(None not in row and all(v for v in row.values()) for row in rows)
        return rows

    assert run("reference") == run("reference", "--machine", "pdp6")
    pdp6 = table("pdp6")
    assert len(pdp6) == 23
    assert next(r for r in pdp6 if r["class"] == "block_transfer") == {
        "class": "block_transfer", "fast_us": "1.5+0.8*n", "slow_us": "2.4+1.2*n"}
    ka = table("ka10")
    assert len(ka) == len({(r["kind"], r["operation"]) for r in ka})
    ka = {(r["kind"], r["operation"]): r for r in ka}
    assert ka["execute", "MUL"]["time_us"] == "6.02+0.13*n"
    assert ka["published_exec", "MOVEI"]["time_us"] == "1.36"
    assert ka["published_user", "MOVEI"]["time_us"] == "1.47"
    assert ka["published_average_exec", "MUL"]["time_us"] == "10.60"
    ki = table("ki10")
    assert len(ki) == len({(r["kind"], r["operation"]) for r in ki})
    ki = {r["operation"]: r for r in ki}
    assert ki["MOVEI MOVSI"]["time_us"] == "0.45"
    assert ki["DIV"]["time_us"] == "8.10-8.51"
    assert ki["TRN"]["time_us"] == "0.34"
    assert ki["TSON"]["time_us"] == "1.54"
    assert ki["page refill cycle"]["kind"] == "correction"
    kl = {r["operation"]: r for r in table("kl10")}
    assert kl["move from memory"]["time_us"] == "0.48"
    ks = table("ks10")
    assert [int(r["case"]) for r in ks] == list(range(1, 124))
    assert ks[0]["dec_us"] == "0.151"
    assert ks[4]["operation"] == "MOVEI" and ks[4]["dec_us"] == "1.220"
    assert [(r["case"], r["dec_us"], r["printed_column_us"])
            for r in ks if r["status"] == "conflict"] == [
                ("55", "63.350", "65.350")]
    assert all(r["status"] in ("ok", "conflict") for r in ks)
    bad = subprocess.run([tool, "reference", "--machine", "unknown"],
                         capture_output=True)
    assert bad.returncode == 2 and not bad.stdout
    print("p10perf-reference-v1: PASS")


if __name__ == "__main__":
    main()
