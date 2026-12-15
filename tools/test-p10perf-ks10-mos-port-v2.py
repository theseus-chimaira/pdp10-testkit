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
  reg clk=0, reset=0, abort_cycle=0;
  reg request=0, write_cycle=0, write_ready=0, corrected=0, backing_ack=1;
  wire backing_request, ack, grant, busy;
  p10perf_ks10_mos_port_split_write #(.WRITE_RECOVERY(6)) dut(.*);
  integer n=0, grants=0, responses=0, checks=0, t;
  task tick;
    begin
      #5;
      if (grant) grants=grants+1;
      if (ack) responses=responses+1;
      clk=1; #5; clk=0; #1; n=n+1;
    end
  endtask
  task check(input condition);
    begin
      if (condition !== 1'b1) $fatal(1,"check %d clock %d",checks,n);
      checks=checks+1;
    end
  endtask
  task read_test(input ecc);
    begin
      corrected=ecc; request=1; write_cycle=0; #1;
      check(grant && !ack);
      tick; // command accepted
      for(t=1;t<(ecc?7:6);t=t+1) begin
        check(busy && !grant && !ack && !backing_request);
        tick;
      end
      check(busy && ack && backing_request && !grant);
      tick; request=0; #1;
      check(!busy && !ack);
    end
  endtask
  initial begin
    reset=1; tick; reset=0; #1;
    check(!busy && !ack && !grant);
    read_test(0);
    read_test(1);
    // A response can wait for the real backing store.
    request=1; corrected=0; backing_ack=0; tick;
    repeat (5) tick;
    repeat (3) begin
      check(busy && backing_request && !ack && !grant); tick;
    end
    backing_ack=1; #1; check(ack); tick; request=0; #1;
    check(!busy);
    // A cancelled read must not complete, but retains port occupancy.
    request=1; tick; tick;
    abort_cycle=1; #1; check(!ack && !backing_request && !grant); tick;
    abort_cycle=0; request=0; #1;
    repeat (4) begin check(busy && !ack); tick; end
    check(!busy);
    // Reserve on command, not on write data availability.
    request=1; write_cycle=1; write_ready=0; #1;
    check(grant && !ack && !backing_request); tick;
    repeat (8) begin
      check(busy && !grant && !ack && !backing_request); tick;
    end
    write_ready=1; backing_ack=0; #1;
    check(backing_request && !ack && busy);
    repeat (2) tick;
    backing_ack=1; #1;
    check(ack); tick; request=0; #1;
    repeat (6) begin check(busy && !grant && !ack); tick; end
    check(!busy);
    // Early data still cannot acknowledge on the grant edge.
    request=1; write_cycle=1; write_ready=1; #1;
    check(grant && !ack); tick; check(ack);
    tick; request=0; #1;
    repeat (6) begin check(busy && !grant && !ack); tick; end
    check(!busy);
    // Cancelled late write must never reach backing memory.
    request=1; write_cycle=1; write_ready=0; #1;
    check(grant); tick; tick;
    abort_cycle=1; write_ready=1; #1;
    check(!ack && !backing_request); tick;
    request=0; abort_cycle=0; #1;
    repeat (4) begin check(busy && !ack); tick; end
    check(!busy);
    check(grants==7 && responses==5);
    $display("MOS PORT PASS checks=%0d grants=%0d responses=%0d",checks,grants,responses);
    $finish;
  end
endmodule
"""

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path.home() /
                        "git/daimos-tools/rtl/p10perf-ks10-mos-port-split-write.sv")
    parser.add_argument("--iverilog", default="iverilog")
    parser.add_argument("--vvp", default="vvp")
    parser.add_argument("--ivl-lib", type=Path)
    args = parser.parse_args()
    tmp = Path(os.environ.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10perf-ks10-mos-port-test-v2.", dir=tmp) as path:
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
