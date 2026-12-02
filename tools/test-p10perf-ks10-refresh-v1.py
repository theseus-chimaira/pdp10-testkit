#!/usr/bin/env python3
"""Check nominal MOS port timing and cancellation independently of CPU."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

BENCH = r"""
`timescale 1ns/1ps
module tb;
  reg clk=0, reset=0, array_idle=1;
  wire pending, active, done, error;
  wire [6:0] row;
  p10perf_ks10_refresh_v1 dut(.*);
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
                        "git/daimos-tools/rtl-v1/p10perf-ks10-refresh-v1.sv")
    parser.add_argument("--iverilog", default="iverilog")
    parser.add_argument("--vvp", default="vvp")
    parser.add_argument("--ivl-lib", type=Path)
    args = parser.parse_args()
    tmp = Path(os.environ.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10perf-ks10-mos-refresh-test-v1.", dir=tmp) as path:
        d=Path(path)
        tb=d/"tb-v1.sv"
        tb.write_text(BENCH,encoding="ascii")
        exe=d/"tb-v1.vvp"
        lib=["-B",str(args.ivl_lib)] if args.ivl_lib else []
        subprocess.run([args.iverilog,*lib,"-g2012","-Wall","-s","tb",
                        "-o",str(exe),str(args.module),str(tb)],check=True)
        lib=["-M",str(args.ivl_lib)] if args.ivl_lib else []
        result=subprocess.run([args.vvp,*lib,str(exe)],capture_output=True,text=True)
        print(result.stdout,end="")
        result.check_returncode()
        assert "MOS PORT PASS" in result.stdout

if __name__ == "__main__":
    main()
