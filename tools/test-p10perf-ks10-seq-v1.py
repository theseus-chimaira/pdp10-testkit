#!/usr/bin/env python3
"""Check V117 next-address replay; optionally cross-check upstream RTL."""
import argparse
import importlib.util
import io
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile


def invalid(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError("invalid input accepted")


def make_word(jump, disp=0o70, skip=0o70, ticks=2):
    # Independent numeric construction using the published DEC bit offsets.
    return (jump << 96) | (disp << 45) | (skip << 39) | ((ticks - 2) << 36)


def synthetic(seq):
    assert seq.resolve(make_word(0o1234), {}) == 0o1234
    assert seq.resolve(make_word(0o1234), {"reset": True}) == 0
    assert seq.resolve(make_word(0o1234), {"page_fail": True}) == 0o3777
    assert seq.resolve(make_word(0o1200, 0o62), {"mul": 11}) == 0o1213
    assert seq.resolve(make_word(0, 0o12), {"j": 0o1573}) == 0o1573
    assert seq.resolve(make_word(0, 0o41), {"ret": 0o1256}) == 0o1256
    assert seq.resolve(make_word(0o100, skip=0o04),
                       {"skip10": 0, "skip20": 8, "skip40": 0}) == 0o101
    assert seq.resolve(make_word(0o100, skip=0o04),
                       {"skip10": 0, "skip20": 0, "skip40": 0}) == 0o100
    assert seq.resolve(make_word(0o14, 0o01),
                       {"ret": 0o1254, "dp18": 2}) == 0o1256
    invalid(seq.resolve, make_word(0, 0o01), {"ret": 1, "dp18": 0})
    invalid(seq.resolve, make_word(0, 0o62), {})
    invalid(seq.resolve, make_word(0, 0o62), {"mul": 16})
    invalid(seq.resolve, make_word(0), {"reset": 1})
    invalid(seq.resolve, make_word(0, 0o77), {})
    assert seq.drom_targets((0o1515 << 12) | (1 << 10), 0) == (0o1515, 0o1515)
    assert seq.drom_targets((0o1515 << 12) | (1 << 11) | (1 << 10), 3) == (0o1503, 0o1503)
    assert seq.drom_targets((0o1515 << 12) | (5 << 30), 0) == (0o1515, 0o45)
    control = {0: make_word(2), 2: make_word(3, ticks=3), 3: make_word(0)}
    trace = [{"address": 0, "next": 2}, {"address": 2, "next": 3}]

    def stream(rows):
        return io.StringIO("\n".join(map(json.dumps, rows)))

    r = seq.replay(control, {}, stream(trace))
    assert r["encoded_minimum_tick_sum"] == 5 and r["microinstructions"] == 2
    assert not r["calibrated"]
    invalid(seq.replay, control, {}, stream([{"address": 0, "next": 3}]))
    invalid(seq.replay, control, {}, stream([trace[0], trace[0]]))
    invalid(seq.replay, control, {}, stream([]))


# This bench instantiates the original unmodified upstream mux modules.
# Test inputs are generated independently and passed as explicit bit vectors.
BENCH = r"""
module tb;
  reg [0:107] crom;
  reg [0:35] dp;
  reg [0:11] diag, ret, j, aread;
  reg [8:11] mul, pf, ni, byteval, ea, scad, norm, a, b;
  reg [1:7] s40, s20, s10;
  wire [0:11] dispatch_addr, skip_addr;
  reg [11:0] expected;
  reg [1023:0] filename;
  integer f, n, count;
  DISPATCH d(crom, dp, diag, ret, j, aread, mul, pf, ni, byteval,
             ea, scad, norm, a, b, dispatch_addr);
  SKIP s(crom, s40, s20, s10, skip_addr);
  initial begin
    if (!$value$plusargs("vectors=%s", filename)) $fatal(1, "no vectors");
    f = $fopen(filename, "r");
    if (!f) $fatal(1, "cannot open vectors");
    count = 0;
    while (!$feof(f)) begin
      n = $fscanf(f, "%h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h\n",
                  crom, dp, diag, ret, j, aread, mul, pf, ni, byteval,
                  ea, scad, norm, a, b, s40, s20, s10, expected);
      if (n != 19) $fatal(1, "bad vector %d", count);
      #1;
      if ((crom[0:11] | dispatch_addr | skip_addr) !== expected)
        $fatal(1, "mismatch vector %d: got %o expected %o",
               count, crom[0:11] | dispatch_addr | skip_addr, expected);
      count = count + 1;
    end
    $display("RTL vectors PASS: %0d", count);
    $finish;
  end
endmodule
"""


def rtl_check(seq, control, args, tmp):
    rng = random.Random(117)
    useq = args.rtl / "fpga/ks10/cpu/useq"
    with tempfile.TemporaryDirectory(prefix="p10perf-ksseq-rtl-v1.", dir=tmp) as d:
        d = Path(d)
        vectors = d / "vectors-v1.txt"
        count = rejected = 0
        fields = ("diag", "ret", "j", "aread", "mul", "pf", "ni", "byte",
                  "ea", "scad", "norm", "drom_a", "drom_b", "dp18", "dp32",
                  "skip40", "skip20", "skip10")
        with vectors.open("w", encoding="ascii") as f:
            for word in control.values():
                for i in range(32):
                    state = {key: rng.randrange(2048 if k < 4 else
                                                128 if k >= 15 else 16)
                             for k, key in enumerate(fields)}
                    if i == 0:
                        state = dict.fromkeys(fields, 0)
                    elif i == 1:
                        state = {key: (2047 if k < 4 else 127 if k >= 15 else 15)
                                 for k, key in enumerate(fields)}
                    try:
                        expected = seq.resolve(word, state)
                    except ValueError:
                        assert seq.field(word, 57, 62) == 1
                        rejected += 1
                        continue
                    dp = (state["dp18"] << 14) | state["dp32"]
                    # Verilog [1:7] is MSB-first; Python bit 0 means selector 1.
                    skips = [int(format(state[k], "07b")[::-1], 2)
                             for k in ("skip40", "skip20", "skip10")]
                    values = [word, dp] + [state[k] for k in fields[:13]] + skips + [expected]
                    f.write(" ".join("%x" % v for v in values) + "\n")
                    count += 1
        bench = d / "tb-v1.sv"
        bench.write_text(BENCH, encoding="ascii")
        exe = d / "tb-v1.vvp"
        lib = ["-B", str(args.ivl_lib)] if args.ivl_lib else []
        subprocess.run([args.iverilog, *lib, "-g2012", "-I", str(useq),
                        "-s", "tb", "-o", str(exe), str(bench),
                        str(useq / "dispatch.v"), str(useq / "skip.v")], check=True)
        lib = ["-M", str(args.ivl_lib)] if args.ivl_lib else []
        out = subprocess.check_output([args.vvp, *lib, str(exe),
                                       "+vectors=" + str(vectors)], text=True)
        assert "RTL vectors PASS: %d" % count in out, out
        print("RTL vectors PASS: %d; ambiguous V117 DISP/01 rejected: %d" %
              (count, rejected))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", type=Path, default=Path(os.environ["PDP10_PREFIX"]) /
                        "bin/p10perf-ks10-seq-dec")
    parser.add_argument("--control", type=Path)
    parser.add_argument("--rtl", type=Path)
    parser.add_argument("--iverilog", default="iverilog")
    parser.add_argument("--vvp", default="vvp")
    parser.add_argument("--ivl-lib", type=Path)
    args = parser.parse_args()
    # The installed executable has no .py suffix; SourceFileLoader handles both.
    from importlib.machinery import SourceFileLoader
    loader = SourceFileLoader("ksseq", str(args.tool))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    seq = importlib.util.module_from_spec(spec)
    loader.exec_module(seq)
    synthetic(seq)
    if args.control:
        control, drom, digest = seq.load_control(args.control)
        assert len(control) == 2010 and len(drom) == 512
        assert {seq.field(w, 57, 62) for w in control.values()} == seq.DISPATCH
        assert {seq.field(w, 63, 68) for w in control.values()} == seq.SKIP
        path = [0o0, 0o2, 0o13, 0o53, 0o61, 0o71, 0o3, 0o100, 0o106, 0o110, 0o125]
        r = seq.replay(control, drom, io.StringIO("\n".join(
            json.dumps({"address": a, "next": b}) for a, b in zip(path, path[1:]))))
        assert r["microinstructions"] == 10 and r["encoded_minimum_tick_sum"] == 20
        assert r["next_address"] == "0125"
        tmp = Path(os.environ.get("TMPDIR") or (Path.home() / "tmp"))
        tmp.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="p10perf-ksseq-test-v1.", dir=tmp) as d:
            bad = Path(d) / "changed-v1.json"
            data = json.loads(args.control.read_text())
            word = data["control"]["0000"]["word"]
            data["control"]["0000"]["word"] = "%036o" % (int(word, 8) ^ 1)
            bad.write_text(json.dumps(data))
            invalid(seq.load_control, bad)
        if args.rtl:
            rtl_check(seq, control, args, tmp)
        print("Original V117 checks: PASS")
    elif args.rtl:
        parser.error("--rtl requires --control")
    print("p10perf-ks10-seq-v1: PASS")


if __name__ == "__main__":
    main()
