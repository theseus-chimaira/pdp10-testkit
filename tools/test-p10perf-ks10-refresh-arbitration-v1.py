#!/usr/bin/env python3
"""Verify deferred refresh and memory-port arbitration independently of CPU."""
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
  wire backing_request, ack, grant, busy, command, release_cycle;
  wire refresh_pending, refresh_active, refresh_done, refresh_error;
  wire [6:0] refresh_row;
  p10perf_ks10_mos_refresh_v1 dut(.*);
  integer n=0, grants=0, responses=0, checks=0, done_count=0, t;
  task tick;
    begin
      #5;
      if (refresh_active && (grant || command || ack))
        $fatal(1,"overlap at clock %d",n);
      if (grant) grants=grants+1;
      if (ack) responses=responses+1;
      if (refresh_done) done_count=done_count+1;
      clk=1; #5; clk=0; #1; n=n+1;
    end
  endtask
  task check(input condition);
    begin
      if (condition !== 1'b1) $fatal(1,"check %d clock %d",checks,n);
      checks=checks+1;
    end
  endtask
  task restart;
    begin
      request=0; write_cycle=0; write_ready=0; corrected=0;
      backing_ack=1; abort_cycle=0; reset=1; tick;
      reset=0; #1;
      grants=0; responses=0; done_count=0;
    end
  endtask
  task finish_read;
    begin
      check(grant && !refresh_active);
      tick; check(command); tick;
      repeat(4) begin check(!ack); tick; end
      check(ack && release_cycle); tick;
      request=0; #1;
    end
  endtask
  initial begin
    restart;
    // Idle refresh: terminal count and row advance at tick 100.
    repeat(99) begin check(!refresh_pending && !refresh_active); tick; end
    check(!refresh_pending); tick;
    check(refresh_pending && !refresh_active && refresh_row==127);
    request=1; #1; check(!grant); tick;
    repeat(4) begin check(refresh_active && !grant && !busy); tick; end
    check(!refresh_pending && done_count==1 && grant);
    finish_read;
    check(grants==1 && responses==1 && !refresh_error);
    // Refresh becomes pending during an admitted read, not before.
    restart;
    repeat(97) tick;
    request=1; #1; check(grant); tick; check(command); tick;
    check(!refresh_pending); tick;
    check(refresh_pending && busy && !refresh_active && !ack);
    repeat(3) begin check(!refresh_active && !ack); tick; end
    check(ack && release_cycle && !grant); tick; request=0; #1;
    check(refresh_active && !busy);
    repeat(4) tick;
    check(done_count==1 && responses==1 && !refresh_pending);
    // Late write crosses the refresh request and remains admitted.
    restart;
    repeat(96) tick;
    request=1; write_cycle=1; #1; check(grant); tick; check(command); tick;
    repeat(2) tick;
    check(refresh_pending && busy && !refresh_active && !ack);
    repeat(9) begin check(!refresh_active && !ack && !grant); tick; end
    write_ready=1; #1; check(ack); tick; request=0; #1;
    repeat(2) begin check(busy && !refresh_active); tick; end
    request=1; write_cycle=0; #1;
    check(release_cycle && !grant); tick;
    repeat(4) begin check(refresh_active && !grant); tick; end
    check(!refresh_pending && grant && done_count==1);
    finish_read;
    check(grants==2 && responses==2 && !refresh_error);
    // A hung write triggers REF ERR without silently acknowledging it.
    restart;
    repeat(96) tick;
    request=1; write_cycle=1; #1; tick; tick;
    repeat(70) begin check(!ack && !refresh_active); tick; end
    check(refresh_pending && refresh_error && responses==0);
    abort_cycle=1; tick; request=0; abort_cycle=0; #1;
    repeat(6) tick;
    check(done_count==1 && refresh_error && !refresh_pending);
    $display("MOS PORT PASS refresh arbitration checks=%0d",checks);
    $finish;
  end
endmodule
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path.home() /
                        "git/daimos-tools/rtl-v1/p10perf-ks10-mos-refresh-v1.sv")
    parser.add_argument("--iverilog", default="iverilog")
    parser.add_argument("--vvp", default="vvp")
    parser.add_argument("--ivl-lib", type=Path)
    args = parser.parse_args()
    tmp = Path(os.environ.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10perf-ks10-mos-refresh-arbitration-test-v1.", dir=tmp) as path:
        d=Path(path)
        tb=d/"tb-v1.sv"
        tb.write_text(BENCH,encoding="ascii")
        exe=d/"tb-v1.vvp"
        lib=["-B",str(args.ivl_lib)] if args.ivl_lib else []
        subprocess.run([args.iverilog,*lib,"-g2012","-Wall","-s","tb",
                        "-o",str(exe),str(args.module),
                        *[str(args.module.parent / ("p10perf-ks10-"+kind+".sv"))
                          for kind in ("mos-port-v4","refresh-v1")],
                        str(tb)],check=True)
        lib=["-M",str(args.ivl_lib)] if args.ivl_lib else []
        result=subprocess.run([args.vvp,*lib,str(exe)],capture_output=True,text=True)
        print(result.stdout,end="")
        result.check_returncode()
        assert "MOS PORT PASS" in result.stdout

if __name__ == "__main__":
    main()
