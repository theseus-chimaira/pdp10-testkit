#!/usr/bin/env python3
"""Run the upstream KS10 FPGA CPU core under Verilator.

Functional smoke test only, not a physical timing calibration.
Requires a local KS10FPGA checkout and Verilator with development headers.
No upstream source or installed emulator is modified.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

BENCH = r"""
`timescale 1ns/1ps
// Small independent memory/console test environment, not historical timing.
module tb;
  reg clk=0, rst=1;
  reg [1:4] phase=4'b1001;
  reg run=0, cont=0, exec=0;
  always #10 clk=~clk;
  always @(posedge clk) begin
    case(phase)
      4'b1001: phase <= 4'b1100;
      4'b1100: phase <= 4'b0110;
      4'b0110: phase <= 4'b0011;
      default: phase <= 4'b1001;
    endcase
  end
  ks10bus bus();
  wire halt, running, executing, continuing, intr, regs, vma;
  wire [0:35] addr, hr;
  wire [18:35] pc;
  CPU cpu(.rst(rst),.clk(phase[1]),.clkT(phase),.cpuBUS(bus),
    .brHALT(1'b0),.cslRUN(run),.cslHALT(1'b0),.cslCONT(cont),.cslEXEC(exec),
    .cslTIMEREN(1'b0),.cslTRAPEN(1'b1),.cslCACHEEN(1'b0),.cslKSSPEED(1'b0),
    .cslINTRI(1'b0),.cslINTRO(intr),.cpuADDRO(addr),.cpuHALT(halt),
    .cpuRUN(running),.cpuEXEC(executing),.cpuCONT(continuing),
    .cpuPC(pc),.cpuHR(hr),.regsLOAD(regs),.vmaLOAD(vma));
  reg [0:35] mem[0:262143];
  reg [0:35] cir=36'o254000000100;
  wire [17:0] ma=bus.busADDRO[18:35];
  assign bus.busREQI=1'b1;
  assign bus.busINTRI=7'b0;
  assign bus.busADDRI=36'b0;
  // Accept only ordinary memory requests and the console instruction read.
  wire cir_read=bus.busADDRO[10] && bus.busADDRO[3] &&
                bus.busADDRO[8] && bus.busADDRO[14:17]==0 &&
                ma==18'o200000 && !bus.busADDRO[5];
  assign bus.busACKI=bus.busREQO && (!bus.busADDRO[10] || cir_read);
  assign bus.busDATAI=bus.busADDRO[10] ? cir : mem[ma];
  always @(posedge phase[1])
    if (!rst && bus.busREQO && bus.busACKI && bus.busADDRO[5] && !bus.busADDRO[10])
      mem[ma] <= bus.busDATAO;
  integer n=0;
  always @(posedge phase[1]) begin
    if (!rst && bus.busREQO &&
        ((bus.busADDRO[10] && !cir_read) ||
         (!bus.busADDRO[10] && bus.busADDRO[16:17]!=0)))
      $fatal(1,"unsupported bus address %012o",bus.busADDRO);
    if (!rst && cpu.clkenCR) begin
      n=n+1;
      if (n<=10)
        $display("u=%0d at=%04o next=%04o pc=%06o req=%b addr=%012o",n,
            cpu.uUSEQ.uSTACK.currADDR,cpu.uUSEQ.addr,pc,bus.busREQO,addr);
    end
    if (n>5000) $fatal(1,"microinstruction limit");
  end
  initial begin
    mem[18'o200]=36'o777777777777;
    mem[18'o100]=36'o201040000003; // MOVEI 1,3
    mem[18'o101]=36'o271040000002; // ADDI 1,2
    mem[18'o102]=36'o202040000200; // MOVEM 1,200
    mem[18'o103]=36'o254200000000; // HALT
    // Synchronous resets require active phase clocks.
    repeat (20) @(negedge phase[1]); rst=0;
    wait(halt);
    $display("RESET HALT n=%0d pc=%06o",n,pc);
    @(negedge phase[1]); run=1; exec=1; cont=1;
    @(negedge phase[1]); run=0; exec=0; cont=0;
    wait(!halt); wait(halt);
    $display("FINAL HALT n=%0d pc=%06o result=%012o",n,pc,mem[18'o200]);
    if (mem[18'o200] !== 36'o5) $fatal(1,"wrong arithmetic result");
    $finish;
  end
  initial begin #20000000; $fatal(1,"timeout"); end
endmodule
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rtl", type=Path, required=True,
                        help="local KS10FPGA checkout")
    parser.add_argument("--verilator", default="verilator")
    parser.add_argument("--verilator-root", type=Path)
    args = parser.parse_args()
    rtl = args.rtl.resolve()
    src = rtl / "fpga"
    cpu = src / "ks10/cpu"
    rom = rtl / "microcode/V130R1/cram4k.mcr"
    env = os.environ.copy()
    if args.verilator_root:
        env["VERILATOR_ROOT"] = str(args.verilator_root.resolve())
    tmp = Path(env.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10perf-ks10-rtl-test-v1.",
                                     dir=tmp) as name:
        d = Path(name)
        for kind in ("crom", "drom"):
            argv = ["gawk"]
            if kind == "crom":
                argv += ["-v", "SERIALNUM=2020"]
            with (d / (kind + "-v1.dat")).open("w") as stream:
                subprocess.run([*argv, "-f", str(cpu / "useq" / (kind + ".awk")),
                                str(rom)], stdout=stream, check=True, env=env)
        bench = d / "cpu-smoke-v1.sv"
        bench.write_text(BENCH, encoding="ascii")
        files = [src / "ks10/ks10bus.sv", *sorted(cpu.glob("*.v")),
                 *sorted(cpu.glob("*.sv")), *sorted((cpu / "useq").glob("*.v")),
                 bench]
        argv = [args.verilator, "--binary", "--timing", "-Wno-fatal",
                "--top-module", "tb", "-j", "2", "--Mdir", str(d / "obj-v1"),
                "-I" + str(cpu), "-I" + str(cpu / "useq"),
                "-DCLKFRQ=12500000",
                '-DCROM_DAT="' + str(d / "crom-v1.dat") + '"',
                '-DDROM_DAT="' + str(d / "drom-v1.dat") + '"',
                *map(str, files)]
        build = subprocess.run(argv, cwd=d, env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True)
        if build.returncode:
            print(build.stdout)
            build.check_returncode()
        result = subprocess.run([str(d / "obj-v1/Vtb")], cwd=d, env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True)
        print(result.stdout, end="")
        result.check_returncode()
        assert "RESET HALT" in result.stdout
        assert "FINAL HALT" in result.stdout and "result=000000000005" in result.stdout
    print("p10perf-ks10-rtl-v1: PASS")


if __name__ == "__main__":
    main()
