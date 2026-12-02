#!/usr/bin/env python3
"""Exhaustive memory-cycle latch checks and optional full DSKFA evidence."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

BENCH = r"""
`timescale 1ns/1ps
module tb;
  reg clk=0, reset, enable, start_cycle, wait_cycle, abort_cycle;
  wire pending;
  reg expected;
  integer i,j,count=0;
  p10perf_ks10_memcycle_v1 dut(
      .clk(clk), .reset(reset), .enable(enable), .start_cycle(start_cycle),
      .wait_cycle(wait_cycle), .abort_cycle(abort_cycle), .pending(pending));
  task clock_once;
    begin #5; clk=1; #5; clk=0; end
  endtask
  initial begin
    for (i=0;i<2;i=i+1) begin
      for (j=0;j<32;j=j+1) begin
        // Reach both initial states via legal transitions.
        reset=1; enable=0; start_cycle=0; wait_cycle=0; abort_cycle=0;
        clock_once;
        reset=0; enable=1; start_cycle=i[0];
        clock_once;
        if (pending !== i[0]) $fatal(1,"initial state");
        {reset,enable,start_cycle,wait_cycle,abort_cycle}=j[4:0];
        // State table in independent priority order.
        expected=i[0];
        if (enable && wait_cycle) expected=0;
        if (enable && start_cycle) expected=1;
        if (enable && abort_cycle) expected=0;
        if (reset) expected=0;
        clock_once;
        if (pending !== expected) $fatal(1,"bad state transition %d %d",i,j);
        count=count+1;
      end
    end
    $display("MEMCYCLE PASS %d",count);
    $finish;
  end
endmodule
"""


def check_evidence(path):
    summary = json.loads((path / "summary-v1.json").read_text())
    assert summary["native_t_clock"] and not summary["rtl_cache_enabled"]
    assert not summary["calibrated"]
    assert len(summary["observations"]) == 11
    rows = {r["case"]: r["corrected_ns"]
            for r in summary["corrected"]["cache_allowed"]}
    assert [rows[i] for i in range(1,10)] == [
        150,300,900,900,1355,1505,1655,2105,2705]
    assert all(r["phase1_clocks"] == r["fpga_t_samples"]
               for r in summary["observations"])
    # Actual MOVEI instruction interval: prefetch dispatch skips 0107.
    trace = path / "cache_allowed-031155-v1.txt"
    start = end = None
    sequence = []
    with trace.open() as stream:
        for line in stream:
            if line.startswith("KSIR 201000000000 "):
                clock = int(line.split()[2])
                if start is None:
                    start = clock
                else:
                    end = clock
                    break
            if line.startswith("KSRTL ") and start is not None:
                r = [int(x,16) for x in line.split()[1:]]
                if r[22]:
                    sequence.append((r[1], r[2]))
    assert start is not None and end is not None and end - start == 9
    assert sequence == [(0o117,0o363),(0o363,0o213),
                        (0o213,0o1515),(0o1515,0o117)], sequence
    print("DSKFA NICOND prefetch path and timing: PASS")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path.home() /
                        "git/daimos-tools/rtl-v1/p10perf-ks10-memcycle-v1.sv")
    parser.add_argument("--iverilog", default="iverilog")
    parser.add_argument("--vvp", default="vvp")
    parser.add_argument("--ivl-lib", type=Path)
    parser.add_argument("--evidence", type=Path,
                        help="validated native-clock DSKFA run on prepared CPU")
    args = parser.parse_args()
    tmp = Path(os.environ.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10perf-ks10-prefetch-test-v1.",
                                     dir=tmp) as path:
        d=Path(path)
        tb=d/"tb-v1.sv"
        tb.write_text(BENCH,encoding="ascii")
        exe=d/"tb-v1.vvp"
        lib=["-B",str(args.ivl_lib)] if args.ivl_lib else []
        subprocess.run([args.iverilog,*lib,"-g2012","-Wall","-s","tb",
                        "-o",str(exe),str(args.module),str(tb)],check=True)
        lib=["-M",str(args.ivl_lib)] if args.ivl_lib else []
        out=subprocess.check_output([args.vvp,*lib,str(exe)],text=True)
        assert "MEMCYCLE PASS" in out and "64" in out
        print(out,end="")
    if args.evidence:
        check_evidence(args.evidence)


if __name__ == "__main__":
    main()
