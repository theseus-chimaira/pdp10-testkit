#!/usr/bin/env python3
"""Check nominal MOS port timing and cancellation independently of CPU."""
import argparse
from pathlib import Path
from p10perf_ks10_testlib import run_bench, workspace

BENCH = r"""
`timescale 1ns/1ps
module tb;
  reg clk=0, reset=0, array_idle=1;
  wire pending, active, done, error;
  wire [6:0] row;
  p10perf_ks10_refresh dut(.*);
  integer n=0, checks=0, k;
  task tick;
    begin #5; clk=1; #5; clk=0; #1; n=n+1; end
  endtask
  task check(input condition);
    begin
      if (condition !== 1'b1) $fatal(1,"check %d clock %d",checks,n);
      checks=checks+1;
    end
  endtask
  initial begin
    reset=1; tick; reset=0; #1;
    repeat (99) begin check(!pending && !active && !done && !error); tick; end
    check(!pending); tick; check(pending && !active && row==127);
    tick; check(pending && active && !done);
    tick; check(active && !done);
    tick; check(active && done);
    tick; check(active && !done);
    tick; check(!active && !pending && !error);
    // Counter reloads on terminal count, not refresh completion.
    array_idle=0;
    repeat (94) tick;
    check(!pending); tick; check(pending && !active && row==126);
    repeat (67) begin check(pending && !active && !error); tick; end
    check(!error); tick; check(error && pending && !active);
    array_idle=1; tick; check(active);
    repeat (4) tick; check(!pending && !active && error);
    // Error remains latched; reset restarts phase and row.
    reset=1; tick; reset=0; #1;
    check(!error && !pending && !active && row==0);
    for(k=0;k<129;k=k+1) begin
      repeat (100) tick;
      check(pending && !active && row==((127-k)&127));
    end
    $display("MOS PORT PASS refresh checks=%0d",checks);
    $finish;
  end
endmodule
"""

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path.home() /
                        "git/daimos-tools/rtl/p10perf-ks10-refresh.sv")
    parser.add_argument("--iverilog", default="iverilog")
    parser.add_argument("--vvp", default="vvp")
    parser.add_argument("--ivl-lib", type=Path)
    args = parser.parse_args()
    with workspace("p10perf-ks10-refresh") as d:
        out = run_bench(args, d, BENCH, [args.module])
        assert "MOS PORT PASS" in out
        print(out, end="")


if __name__ == "__main__":
    main()
