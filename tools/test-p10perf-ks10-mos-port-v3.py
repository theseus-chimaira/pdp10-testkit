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
  wire backing_request, ack, grant, busy, command, release_cycle;
  p10perf_ks10_mos_port_waveform dut(.*);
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
      check(grant && !ack && !command);
      tick; check(command && !ack && !grant);
      tick; // command transmitted
      for(t=1;t<(ecc?6:5);t=t+1) begin
        check(busy && !grant && !ack && !release_cycle);
        tick;
      end
      check(busy && ack && backing_request && release_cycle);
      tick; request=0; #1;
      check(!busy && !ack);
    end
  endtask
  initial begin
    reset=1; tick; reset=0; #1;
    check(!busy && !ack && !grant);
    read_test(0);
    read_test(1);
    // Write at C+1, release at C+4, new command at C+5.
    request=1; write_cycle=1; write_ready=1; #1;
    check(grant && !ack); tick;
    check(command && !ack); tick;
    check(ack && !release_cycle); tick;
    request=0; #1;
    repeat (2) begin check(busy && !release_cycle); tick; end
    request=1; write_cycle=0; corrected=0; #1;
    check(release_cycle && grant && !command); tick;
    check(command && !grant); tick;
    repeat (4) tick;
    check(ack && release_cycle); tick; request=0; #1;
    check(!busy);
    // Late data, and an independently delayed backing acknowledgement.
    request=1; write_cycle=1; write_ready=0; #1;
    tick; tick;
    repeat (8) begin check(busy && !ack && !release_cycle); tick; end
    write_ready=1; backing_ack=0; #1;
    repeat (3) begin check(backing_request && !ack && !release_cycle); tick; end
    backing_ack=1; #1; check(ack); tick;
    request=0; #1;
    repeat (2) begin check(busy && !release_cycle); tick; end
    check(release_cycle); tick; check(!busy);
    // Cancel a command before transmission.
    request=1; tick; abort_cycle=1; #1;
    check(!command && !ack && !grant); tick;
    request=0; abort_cycle=0; #1; check(!busy);
    // Cancellation after a read command preserves the occupancy.
    request=1; write_cycle=0; tick; tick;
    abort_cycle=1; #1; check(!ack && !backing_request); tick;
    request=0; abort_cycle=0; #1;
    repeat (3) begin check(busy && !ack); tick; end
    check(release_cycle); tick; check(!busy);
    check(grants==7 && responses==5);
    $display("MOS PORT PASS checks=%0d grants=%0d responses=%0d",checks,grants,responses);
    $finish;
  end
endmodule
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", type=Path, default=Path.home() /
                        "git/daimos-tools/rtl/p10perf-ks10-mos-port-waveform.sv")
    parser.add_argument("--iverilog", default="iverilog")
    parser.add_argument("--vvp", default="vvp")
    parser.add_argument("--ivl-lib", type=Path)
    args = parser.parse_args()
    tmp = Path(os.environ.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10perf-ks10-mos-port-test-v3.", dir=tmp) as path:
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
