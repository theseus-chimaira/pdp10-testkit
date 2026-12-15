#!/usr/bin/env python3
"""Exercise the combined cache and memory transaction interface."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

BENCH = r"""
`timescale 1ns/1ps
module tb;
  reg clk=0, reset=0, begin_cycle=0, consume=0, abort_cycle=0;
  reg [17:0] virtual_address=18'o1000;
  reg [21:0] physical_address=22'o2000;
  reg user_space=0, read_cycle=1, write_cycle=0, write_test=0;
  reg physical_cycle=0, io_cycle=0, paging_enabled=1, console_enabled=1;
  reg microcode_inhibit=0, mapping_valid=1, mapping_cacheable=1, mapping_user=0;
  reg lookup_fault=0, write_ready=0, memory_ack=0;
  reg [35:0] write_data=0, memory_data=0;
  reg sweep=0;
  reg [7:0] sweep_offset=0;
  wire memory_request, memory_read, memory_write, memory_test, ready;
  wire cache_accept, memory_complete, cache_fill, pending, complete, rejected;
  wire [21:0] memory_address;
  wire [35:0] memory_write_data, result;
  p10perf_ks10_memory_bus_test dut(.*);
  integer reads=0, writes=0, hits=0, fills=0, checks=0;
  reg [35:0] storage[0:4095];
  task tick;
    begin
      #5;
      if (memory_complete && memory_read) reads=reads+1;
      if (memory_complete && memory_write) begin
        storage[memory_address]=memory_write_data;
        writes=writes+1;
      end
      if (cache_accept) hits=hits+1;
      if (cache_fill) fills=fills+1;
      clk=1; #5; clk=0; #1;
    end
  endtask
  task check(input condition);
    begin
      if (condition !== 1'b1) $fatal(1,"check %d failed",checks);
      checks=checks+1;
    end
  endtask
  task start;
    begin begin_cycle=1; #1; check(!rejected); tick; begin_cycle=0; #1; end
  endtask
  task retire;
    begin consume=1; tick; consume=0; #1; check(!pending); end
  endtask
  task miss(input [35:0] data);
    begin
      memory_ack=0; #1;
      check(memory_request && memory_read && !ready);
      memory_data=data; memory_ack=1; #1;
      check(memory_complete && cache_fill && result==data);
      tick; memory_ack=0; #1;
      check(ready && complete && !memory_request && result==data);
      retire;
    end
  endtask
  task cached(input [35:0] data);
    begin
      check(cache_accept && ready && result==data && !memory_request && !cache_fill);
      tick; check(complete && ready && result==data);
      retire;
    end
  endtask
  initial begin
    reset=1; tick; reset=0;
    storage[22'o2000]=36'o123;
    storage[22'o3000]=36'o456;
    start;
    // Change external VMA, mapping and context while read is outstanding.
    virtual_address=18'o3000; physical_address=22'o3000; user_space=1;
    mapping_user=1; mapping_cacheable=0; #1;
    check(memory_address==22'o2000 && memory_read);
    // A second begin cannot silently replace an outstanding transaction.
    begin_cycle=1; #1; check(rejected);
    tick; begin_cycle=0;
    check(pending && memory_address==22'o2000 && memory_read);
    consume=1; #1; check(rejected);
    tick; consume=0; check(pending && memory_request);
    sweep=1; #1; check(rejected && memory_request);
    tick; sweep=0; check(pending && memory_request);
    miss(storage[22'o2000]);
    virtual_address=18'o1000; physical_address=22'o2000;
    user_space=0; mapping_user=0; mapping_cacheable=1;
    start; cached(36'o123);
    // Write-through updates the cache and main memory exactly once.
    read_cycle=0; write_cycle=1; write_test=1; write_data=36'o777;
    start; check(!ready && !memory_request);
    write_ready=1; memory_ack=1; #1;
    check(memory_write && memory_test && memory_complete && cache_fill);
    tick; write_data=36'o666; tick; memory_ack=0;
    check(writes==1 && storage[22'o2000]==36'o777);
    retire;
    read_cycle=1; write_cycle=0; write_test=0; write_ready=0;
    start; cached(36'o777);
    // Different context and mapping must miss, even with equal VA.
    user_space=1; mapping_user=1; physical_address=22'o3000;
    start; miss(storage[22'o3000]);
    start; cached(36'o456);
    user_space=0; mapping_user=0; physical_address=22'o2000;
    start; miss(storage[22'o2000]);
    // Non-cacheable mapping cannot hit.
    mapping_cacheable=0; start; miss(storage[22'o2000]);
    mapping_cacheable=1; start; cached(36'o777);
    // Physical transfer at the same index invalidates the slot.
    physical_cycle=1; virtual_address=18'o2000;
    start; miss(storage[22'o2000]);
    physical_cycle=0; virtual_address=18'o1000;
    start; miss(storage[22'o2000]);
    // Sweep makes a formerly resident line miss.
    sweep=1; sweep_offset=0; tick; sweep=0;
    start; miss(storage[22'o2000]);
    // Aborted miss cannot fill under a late ACK.
    virtual_address=18'o3000; physical_address=22'o3000;
    start; abort_cycle=1; memory_ack=1; #1;
    check(!cache_fill && !memory_request && !ready);
    tick; abort_cycle=0; memory_ack=0;
    check(!pending);
    start; miss(storage[22'o3000]);
    // Unsupported transactions are explicit and cannot launch.
    virtual_address=7; begin_cycle=1; #1; check(rejected);
    tick; begin_cycle=0; check(!pending);
    virtual_address=18'o1000; io_cycle=1; begin_cycle=1; #1; check(rejected);
    tick; begin_cycle=0; io_cycle=0; check(!pending);
    mapping_valid=0; begin_cycle=1; #1; check(rejected);
    tick; begin_cycle=0; mapping_valid=1; check(!pending);
    lookup_fault=1; begin_cycle=1; #1; check(rejected);
    tick; begin_cycle=0; lookup_fault=0; check(!pending);
    // A write test checks memory without allocating or overwriting.
    virtual_address=18'o1100; physical_address=22'o2100;
    read_cycle=0; write_test=1;
    start; memory_ack=1; #1;
    check(memory_test && !memory_read && !memory_write && ready && !cache_fill);
    tick; retire; memory_ack=0;
    read_cycle=1; write_test=0;
    storage[22'o2100]=36'o42;
    start; miss(storage[22'o2100]);
    // The disabled cache still receives the main-memory write.
    console_enabled=0; read_cycle=0; write_cycle=1; write_ready=1;
    write_data=36'o43; start; memory_ack=1; #1;
    check(memory_write && memory_complete && cache_fill);
    tick; retire; memory_ack=0;
    console_enabled=1; read_cycle=1; write_cycle=0;
    start; cached(36'o43);
    check(reads==9 && writes==2 && hits==5 && fills==11);
    $display("MEMORY PASS checks=%0d reads=%0d writes=%0d hits=%0d fills=%0d",
              checks,reads,writes,hits,fills);
    $finish;
  end
endmodule
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rtl", type=Path, default=Path.home() /
                        "git/daimos-tools/rtl")
    parser.add_argument("--iverilog", default="iverilog")
    parser.add_argument("--vvp", default="vvp")
    parser.add_argument("--ivl-lib", type=Path)
    args = parser.parse_args()
    tmp = Path(os.environ.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10perf-ks10-memory-test-v1.",
                                     dir=tmp) as path:
        d=Path(path)
        tb=d/"tb-v1.sv"
        tb.write_text(BENCH,encoding="ascii")
        exe=d/"tb-v1.vvp"
        lib=["-B",str(args.ivl_lib)] if args.ivl_lib else []
        modules=[args.rtl/name for name in (
            "p10perf-ks10-cache.sv", "p10perf-ks10-transfer-bus-test.sv",
            "p10perf-ks10-memory-bus-test.sv")]
        subprocess.run([args.iverilog,*lib,"-g2012","-Wall","-s","tb",
                        "-o",str(exe),*map(str,modules),str(tb)],check=True)
        lib=["-M",str(args.ivl_lib)] if args.ivl_lib else []
        result=subprocess.run([args.vvp,*lib,str(exe)],capture_output=True,text=True)
        print(result.stdout,end="")
        result.check_returncode()
        assert "MEMORY PASS" in result.stdout


if __name__ == "__main__":
    main()
