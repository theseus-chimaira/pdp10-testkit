#!/usr/bin/env python3
"""Directed tests of the KS10 memory-transfer/cache boundary."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

BENCH = r"""
`timescale 1ns/1ps
module tb;
  reg clk=0, reset=0, begin_cycle=0, consume=0, abort_cycle=0;
  reg request=0, read_cycle=0, write_cycle=0, write_test=0;
  reg write_ready=0, cache_hit=0, memory_ack=0;
  reg [35:0] write_data=0, cache_data=0, memory_data=0;
  wire memory_request, ready, cache_accept, memory_complete, cache_fill;
  wire pending, complete;
  wire [35:0] result, fill_data;
  integer checks=0, fills=0, transfers=0, hits=0;
  p10perf_ks10_transfer_local_test dut(.*);
  task tick;
    begin
      #5;
      if (cache_fill) fills=fills+1;
      if (memory_complete) transfers=transfers+1;
      if (cache_accept) hits=hits+1;
      clk=1; #5; clk=0; #1;
    end
  endtask
  task check(input condition);
    begin
      if (condition !== 1'b1) $fatal(1,"check %d failed", checks);
      checks=checks+1;
    end
  endtask
  task start_read;
    begin
      begin_cycle=1; request=0; read_cycle=1;
      write_cycle=0; write_test=0;
      tick; begin_cycle=0; request=1; #1;
    end
  endtask
  task retire;
    begin
      consume=1; tick; consume=0; request=0; #1;
      check(!pending && !complete && !ready);
    end
  endtask
  initial begin
    reset=1; tick; reset=0; #1;
    check(!pending && !memory_request && !cache_fill);
    start_read;
    check(pending && memory_request && !ready);
    repeat (3) begin tick; check(memory_request && !ready); end
    memory_data=36'o123456701234; memory_ack=1; #1;
    check(ready && cache_fill && fill_data==memory_data && result==memory_data);
    tick;
    // A filled slot now matches, but the original miss must remain a miss.
    cache_hit=1; cache_data=36'o7; memory_data=36'o6; #1;
    check(complete && ready && result==36'o123456701234);
    repeat (3) begin tick; check(!memory_request && !cache_fill && !cache_accept); end
    retire;
    check(fills==1 && transfers==1 && hits==0);
    // New read of the same address, with stale external ACK still asserted.
    start_read;
    check(ready && cache_accept && !memory_request && !cache_fill && result==7);
    tick; cache_data=8; #1;
    check(complete && result==7 && !cache_accept);
    retire;
    check(fills==1 && transfers==1 && hits==1);
    // Abort before ACK must never complete or fill.
    cache_hit=0; memory_ack=0; start_read;
    abort_cycle=1; memory_ack=1; #1;
    check(!cache_fill && !ready && !memory_request);
    tick; abort_cycle=0; #1;
    check(!pending && !cache_fill && fills==1);
    // Write-through, no bus request until the write data is valid.
    begin_cycle=1; request=0; read_cycle=0; write_cycle=1; write_test=1;
    memory_ack=0; cache_hit=1;
    tick; begin_cycle=0; request=1; #1;
    check(!memory_request && !ready && !cache_fill);
    repeat (2) tick;
    write_ready=1; write_data=36'o765432107654; #1;
    check(memory_request && !ready);
    tick; memory_ack=1; #1;
    check(ready && memory_complete && cache_fill && fill_data==write_data);
    tick; write_data=9; #1;
    check(complete && !memory_request && !cache_fill);
    retire;
    check(fills==2 && transfers==2 && hits==1);
    // A write test does not write or allocate.
    begin_cycle=1; request=0; write_cycle=0; write_test=1;
    tick; begin_cycle=0; request=1; #1;
    check(!memory_request && ready && !memory_complete && !cache_fill);
    tick; retire;
    check(fills==2 && transfers==2 && hits==1);
    // A validated read with write-test permission may use the cache.
    begin_cycle=1; request=0; read_cycle=1; write_test=1;
    cache_hit=1; cache_data=36'o43;
    tick; begin_cycle=0; request=1; #1;
    check(cache_accept && ready && result==36'o43 && !memory_request);
    tick; retire;
    check(fills==2 && transfers==2 && hits==2);
    // Combined read/modify/write must be explicitly decoded by the caller.
    begin_cycle=1; request=0; read_cycle=1; write_cycle=1;
    tick; begin_cycle=0; request=1; #1;
    check(!memory_request && !ready && !cache_fill);
    abort_cycle=1; tick; abort_cycle=0;
    // Completion and new start on the same edge must not lose the old fill.
    cache_hit=0; memory_ack=0; start_read;
    memory_ack=1; memory_data=11; begin_cycle=1; consume=1; #1;
    check(memory_complete && cache_fill && fill_data==11);
    tick; begin_cycle=0; consume=0; memory_ack=0; #1;
    check(pending && !complete && memory_request && !ready);
    memory_ack=1; memory_data=12; #1;
    check(memory_complete && cache_fill && result==12);
    tick; retire;
    check(fills==4 && transfers==4 && hits==2);
    // Reset clears a pending transfer.
    start_read; reset=1; #1;
    check(!memory_request && !cache_fill && !ready);
    tick; reset=0; #1; check(!pending);
    $display("TRANSFER PASS checks=%0d fills=%0d transfers=%0d hits=%0d",
             checks,fills,transfers,hits);
    $finish;
  end
endmodule
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path.home() /
                        "git/daimos-tools/rtl/p10perf-ks10-transfer-local-test.sv")
    parser.add_argument("--iverilog", default="iverilog")
    parser.add_argument("--vvp", default="vvp")
    parser.add_argument("--ivl-lib", type=Path)
    args = parser.parse_args()
    tmp = Path(os.environ.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10perf-ks10-transfer-test-v2.",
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
        assert "TRANSFER PASS" in out
        print(out,end="")


if __name__ == "__main__":
    main()
