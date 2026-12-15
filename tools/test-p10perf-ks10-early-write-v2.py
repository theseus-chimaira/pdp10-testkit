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
  reg clk=0, reset=0, cycle_loaded=0, consume_cycle=0;
  reg abort_cycle=0, wait_cycle=0, raw_request=0;
  reg [0:35] vma=0, bus_address=0;
  reg [0:3] page_flags=4'b1110;
  reg paging_enabled=1, cache_enabled=1;
  reg [0:35] write_data=36'o123456, memory_data=36'o654321;
  reg memory_ack=0, nxm=0, sweep=0;
  reg [7:0] sweep_offset=0;
  wire request, stall, cache_accept, memory_complete, cache_fill, rejected;
  wire [0:35] address, data;
  p10perf_ks10_cpu_memory_abort_admission dut(.*);
  integer checks=0;
  task tick;
    begin #5; clk=1; #5; clk=0; #1; end
  endtask
  task check(input condition);
    begin
      if (condition !== 1'b1) $fatal(1,"check %d",checks);
      checks=checks+1;
    end
  endtask
  initial begin
    reset=1; tick; reset=0;
    vma[18:35]=18'o1000; vma[5]=1;
    bus_address[14:35]=22'o2000; bus_address[5]=1;
    raw_request=1; cycle_loaded=1; #1;
    check(request && !rejected && address==bus_address && !dut.pending);
    check(stall && !memory_complete && !cache_fill);
    tick; cycle_loaded=0; #1;
    check(request && dut.pending && address[14:35]==22'o2000);
    // Changing the external translation cannot change the captured address.
    bus_address[14:35]=22'o3000; #1;
    check(request && address[14:35]==22'o2000);
    memory_ack=1; #1;
    check(!memory_complete && !cache_fill);
    wait_cycle=1; #1;
    check(memory_complete && cache_fill);
    tick; memory_ack=0; consume_cycle=1; #1;
    check(!request && !stall); tick;
    consume_cycle=0; wait_cycle=0; #1; check(!dut.pending);
    // A denied bus request is never reserved, even with valid metadata.
    cycle_loaded=1; raw_request=0; #1;
    check(!request && !rejected); tick;
    cycle_loaded=0; raw_request=1;
    // Invalid translation, wrong context, AC, and combined read/write.
    page_flags[0]=0; cycle_loaded=1; #1;
    check(rejected && !request); tick;
    page_flags[0]=1; page_flags[3]=1; #1;
    check(rejected && !request); tick;
    page_flags[3]=0; vma[18:35]=18'o17; #1;
    check(rejected && !request); tick;
    vma[18:35]=18'o1000; vma[3]=1; #1;
    check(rejected && !request); tick;
    // A read must wait for cache lookup, and a write test is local.
    vma[5]=0; vma[18:35]=18'o1001; #1;
    check(!rejected && !request); tick;
    cycle_loaded=0; #1; check(request && dut.pending);
    abort_cycle=1; #1; check(!request); tick;
    abort_cycle=0; vma[3]=0; vma[4]=1;
    cycle_loaded=1; #1; check(!request && !rejected); tick;
    cycle_loaded=0; #1; check(!request && dut.ready);
    consume_cycle=1; tick; consume_cycle=0;
    // Sweep and abort cannot reserve a new write.
    cycle_loaded=1; vma[4]=0; vma[5]=1; sweep=1; #1;
    check(!request && rejected); tick;
    // A valid VMA capture may be cancelled before admission.
    // The downstream interface must see neither start nor rejection.
    sweep=0; abort_cycle=1; #1;
    check(!request && !rejected && !dut.start && !stall); tick;
    check(!dut.pending);
    vma[3]=1; vma[5]=0; #1;
    check(!request && !rejected && !dut.start && !stall); tick;
    check(!dut.pending);
    abort_cycle=0; nxm=1; #1;
    check(!request && !rejected && !dut.start); tick;
    nxm=0; reset=1; #1;
    check(!request && !rejected && !dut.start); tick;
    reset=0; cycle_loaded=0; #1;
    check(!dut.pending && !request);
    $display("MOS PORT PASS early write checks=%0d",checks);
    $finish;
  end
endmodule
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path.home() /
                        "git/daimos-tools/rtl/p10perf-ks10-cpu-memory-abort-admission.sv")
    parser.add_argument("--iverilog", default="iverilog")
    parser.add_argument("--vvp", default="vvp")
    parser.add_argument("--ivl-lib", type=Path)
    args = parser.parse_args()
    tmp = Path(os.environ.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10perf-ks10-mos-early-write-test-v2.", dir=tmp) as path:
        d=Path(path)
        tb=d/"tb-v1.sv"
        tb.write_text(BENCH,encoding="ascii")
        exe=d/"tb-v1.vvp"
        lib=["-B",str(args.ivl_lib)] if args.ivl_lib else []
        subprocess.run([args.iverilog,*lib,"-g2012","-Wall","-s","tb",
                        "-o",str(exe),str(args.module),
                        *[str(args.module.parent / ("p10perf-ks10-"+kind+".sv"))
                          for kind in ("memory","transfer","cache")],
                        str(tb)],check=True)
        lib=["-M",str(args.ivl_lib)] if args.ivl_lib else []
        result=subprocess.run([args.vvp,*lib,str(exe)],capture_output=True,text=True)
        print(result.stdout,end="")
        result.check_returncode()
        assert "MOS PORT PASS" in result.stdout

if __name__ == "__main__":
    main()
