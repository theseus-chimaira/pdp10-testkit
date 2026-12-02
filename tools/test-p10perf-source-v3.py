#!/usr/bin/env python3
"""Check timing-source extraction with synthetic and optional original listings."""
import argparse
import csv
import io
import re
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


def fixture_dskfa(path):
    # Synthetic linked table; independent of the licensed DEC listing.
    lines = ["DSKFAA0 DECSYSTEM 2020", "DSKFAM"]
    start, cache, code = 0o1000, 0o5000, 0o5104
    address = start
    previous = None
    lines.append("1\t%06o\t\tTABLE:" % start)

    def put(addr, word):
        lines.append("2\t%06o\t%06o\t%06o" %
                     (addr, word >> 18, word & 0o777777))

    case = 0
    for i in range(125):
        msg = b""
        if i not in (0, 2):
            case += 1
            msg = ("%d - TEST" % case).encode("ascii") + b"\0"
        msg = msg.ljust((len(msg) + 4) // 5 * 5, b"\0")
        nxt = address + 8 + len(msg) // 5
        group = [0o201000000000, 0, 0]
        if i == 1:
            group[1] = 0o242000000043
        correction = ((0o777777 << 18) | previous) if i == 1 else 0
        row = group + [address + 8 if msg else 0, correction, 0, 0,
                       ((20 if i == 1 else 0) << 18) | (nxt if i != 124 else 0)]
        for j, word in enumerate(row):
            put(address + j, word)
        for j in range(0, len(msg), 5):
            word = 0
            for b in msg[j:j + 5]:
                word = (word << 7) | b
            put(address + 8 + j // 5, word << 1)
        previous = address + 3
        address = nxt
    lines.extend(["3\t%06o\t000000\t000000\tENDSLD:" % address,
                  "4\t%06o\t\tCACHE:" % cache,
                  "5\t%06o\t\tBLOCK\tLENGTH" % code])
    put(cache, 0o123456701234)
    # P/S each occupy six bits; I and X retain normal positions.
    lines.append("6\t%06o\t26 07 1 13 012345" % (cache+1))
    lines.append("7\t%06o\t00 06 0 00 012345" % (cache+2))
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def fixture_microcode(path, machine):
    ks = machine == "ks10"
    width = 108 if ks else 84
    dwidth = 36 if ks else 24

    def field(n, bits, last):
        return n << (bits - 1 - last)

    def groups(n, bits):
        word = "%0*o" % (bits // 3, n)
        return ",".join(word[i:i + 4] for i in range(0, len(word), 4))

    lines = ["KS10 MICROCODE" if ks else "KL10 MICROCODE",
             "T/=<69:71>" if ks else "TIME/=<54:55>"]
    # Decoded fields: next=0123, time=3 ticks, dispatch=5, skip=6, mem=1.
    word = (field(0o123, width, 11) |
            field(1, width, 71 if ks else 55) |
            field(5, width, 62 if ks else 71) |
            field(6, width, 68 if ks else 65) |
            field(1, width, 76 if ks else 59))
    lines.append("U 0000, %s\t; synthetic" % groups(word, width))
    # Decode the raw dispatch fields independently of control-word fields.
    word = (field(0o123, dwidth, 23) |
            field(3, dwidth, 5 if ks else 2) |
            field(4, dwidth, 11 if ks else 5))
    for op in range(512):
        lines.append("D %04o, %s" % (op, groups(word, dwidth)))
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", default=str(
        Path(os.environ["PDP10_PREFIX"]) / "bin/p10perf-source-v3"))
    parser.add_argument("--analyzer", default=str(
        Path(os.environ["PDP10_PREFIX"]) / "bin/p10perf"))
    parser.add_argument("--source-dir", type=Path,
                        help="optional directory containing original DEC listings")
    args = parser.parse_args()
    tmp = Path(os.environ.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)

    def run(*argv):
        return json.loads(subprocess.check_output([args.tool, *map(str, argv)],
                                                  text=True))

    def invalid(*argv):
        p = subprocess.run([args.tool, *map(str, argv)], capture_output=True)
        assert p.returncode == 2 and not p.stdout, p

    with tempfile.TemporaryDirectory(prefix="p10perf-source-test-v1.", dir=tmp) as d:
        path = Path(d) / "dskfa-synthetic-v1.lst"
        fixture_dskfa(path)
        result = run("dskfa", path)
        assert result["schema"] == "p10perf-dskfaa0-v3"
        assert len(result["entries"]) == 125
        words = result["listed_operand_words"]
        assert words["005001"] == "%012o" % ((0o26<<30)|(7<<24)|(1<<22)|(0o13<<18)|0o12345)
        assert words["005002"] == "%012o" % ((6<<24)|0o12345)
        assert [e["case"] for e in result["entries"] if e["case"]] == list(range(1,124))
        e = result["entries"][1]
        assert e["words"] == ["201000000000", "242000000043"]
        assert e["divisor"] == 20
        assert e["corrections"] == [{"measurement_address": "001003", "sign": -1}]
        assert e["groups_per_loop"] == {"cache_allowed": 222, "cache_inhibited": 966}
        assert result["listed_operand_words"]["005000"] == "123456701234"
        assert len(result["listed_operand_words"]) == 3
        assert result["source_sha256"] == hashlib.sha256(path.read_bytes()).hexdigest()
        path.write_text(path.read_text().replace("001003", "001004", 1))
        invalid("dskfa", path)

        for machine in ("ks10", "kl10"):
            path = Path(d) / (machine + "-synthetic-v1.mcr")
            fixture_microcode(path, machine)
            result = run("microcode", "--machine", machine, path)
            assert result["control_words"] == 1 and result["dispatch_words"] == 512
            assert result["minimum_tick_histogram"] == {"3": 1}
            row = result["control"]["0000"]
            assert row["next_field"] == "0123" and row["minimum_ticks"] == 3
            assert row["dispatch_field"] == 5 and row["skip_cond_field"] == 6
            assert row["memory_field"] == 1
            row = result["dispatch"]["201"]
            assert row["entry_field"] == "0123"
            assert row["operand_field"] == 3 and row["result_field"] == 4
            summary = run("microcode", "--machine", machine, "--summary", path)
            assert "control" not in summary and "dispatch" not in summary
            invalid("microcode", "--machine", "kl10" if machine == "ks10" else "ks10", path)
            path.write_text(path.read_text() + path.read_text().splitlines()[2] + "\n")
            invalid("microcode", "--machine", machine, path)

    if args.source_dir:
        d = args.source_dir
        r = run("dskfa", d / "dskfa.seq")
        assert len(r["entries"]) == 125 and len(r["listed_operand_words"]) == 54
        by_case = {e["case"]: e for e in r["entries"] if e["case"]}
        expected = ["260700035051", "170700035051", "100700035051",
                    "010700035051", "360600035051", "300600035051",
                    "220600035051", "140600035051", "060600035051", "000600035051"]
        assert [r["listed_operand_words"]["%06o" % a]
                for a in range(0o35014,0o35026)] == expected
        raw = subprocess.check_output(
            [args.analyzer, "reference", "--machine", "ks10"], text=True)
        measured = list(csv.DictReader(io.StringIO("\n".join(
            line for line in raw.splitlines() if not line.startswith("#"))),
            delimiter="\t"))
        assert len(measured) == len(by_case) == 123
        for row in measured:
            label = re.sub(r" (TAKES|IS)$", "", by_case[int(row["case"])]["message"])
            assert label == row["operation"], (row, label)
        assert by_case[1]["divisor"] == 20
        assert by_case[1]["corrections"] == [{"measurement_address": "031050", "sign": -1}]
        assert by_case[2]["corrections"] == [{"measurement_address": "031076", "sign": -1}]
        assert by_case[41]["words"] == ["201000525252", "224000035001"]
        assert by_case[122]["words"] == ["200000035027", "251000035051"]
        assert by_case[122]["corrections"] == [{"measurement_address": "031222", "sign": -1}]
        sources = (
            ("ks10", "ks117.html", 2010, [1479,500,29,2]),
            ("ks10", "microcode/ks10/v2.0(130)/ks10.mcr", 2024, [1482,506,29,7]),
            ("kl10", "microcode/kl10/v1(357)/klx.mcr", 1972, [1111,689,111,61]),
            ("kl10", "microcode/kl10/v2.1(442)/source/klx.mcr", 2048, [1083,799,105,61]),
        )
        for machine, path, count, histogram in sources:
            r = run("microcode", "--machine", machine, d / path)
            assert r["control_words"] == count and r["dispatch_words"] == 512
            assert r["minimum_tick_histogram"] == dict(zip("2345", histogram))
            if machine == "ks10":
                assert r["control"]["1561"]["minimum_ticks"] == 3
                assert r["dispatch"]["201"]["entry_field"] == "1515"
        print("Original DEC listing checks: PASS")
    print("p10perf-source-v3: PASS")


if __name__ == "__main__":
    main()
