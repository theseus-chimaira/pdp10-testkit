#!/usr/bin/env python3
"""Run the upstream KS10 FPGA CPU core under Verilator.

Functional smoke test only, not a physical timing calibration.
Requires a local KS10FPGA checkout and Verilator with development headers.
No upstream source or installed emulator is modified.
"""
import argparse
import json
import shutil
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
  reg ks_speed=0;
  reg [4095:0] fixture_file;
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
    .cslTIMEREN(1'b0),.cslTRAPEN(1'b1),.cslCACHEEN(1'b0),.cslKSSPEED(ks_speed),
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
  integer n=0, phase_count=0, t_count=0;
  always @(posedge phase[1]) begin
    if (!rst && bus.busREQO &&
        ((bus.busADDRO[10] && !cir_read) ||
         (!bus.busADDRO[10] && bus.busADDRO[16:17]!=0)))
      $fatal(1,"unsupported bus address %012o",bus.busADDRO);
    if (!rst) begin
      phase_count=phase_count+1;
      if (cpu.uTIMING.tclkTICK) t_count=t_count+1;
      if (cpu.clkenEX && cpu.uDROM.loadIR)
        $display("KSIR %012o %0d %0d %0d",cpu.dbus,phase_count,n,t_count);
      // Observe all phase-1 clocks, not only CROM advances. A held
      // microinstruction can still update the datapath or load IR.
      $display("KSRTL %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h %h",
        phase_count, cpu.uUSEQ.uSTACK.currADDR, cpu.uUSEQ.addr, cpu.crom, cpu.drom,
        cpu.regIR[0:8], cpu.regIR[9:12], cpu.uUSEQ.dispDIAG,
        cpu.uUSEQ.dispRET, cpu.uUSEQ.dispMUL, cpu.uUSEQ.dispPF,
        cpu.uUSEQ.dispNI, cpu.uUSEQ.dispBYTE, cpu.uUSEQ.dispEA,
        cpu.uUSEQ.dispSCAD, cpu.uUSEQ.dispNORM, cpu.dp[18:21],
        cpu.dp[32:35], cpu.uUSEQ.uSKIP.skip40, cpu.uUSEQ.uSKIP.skip20,
        cpu.uUSEQ.uSKIP.skip10, cpu.pageFAIL, cpu.clkenCR, cpu.clkenDP,
        cpu.clkenEX, cpu.uDROM.loadIR, cpu.dbus[0:8],
        cpu.memWAIT | cpu.ioWAIT, cpu.uTIMING.slowWAIT, cpu.uTIMING.tclkTICK);
    end
    if (!rst && cpu.clkenCR) begin
      n=n+1;
      if (n<=10)
        $display("u=%0d at=%04o next=%04o pc=%06o req=%b addr=%012o",n,
            cpu.uUSEQ.uSTACK.currADDR,cpu.uUSEQ.addr,pc,bus.busREQO,addr);
    end
    if (n>5000) $fatal(1,"microinstruction limit");
  end
  initial begin
    ks_speed=$test$plusargs("historical-speed");
    mem[18'o200]=36'o777777777777;
    mem[18'o100]=36'o201040000003; // MOVEI 1,3
    mem[18'o101]=36'o271040000002; // ADDI 1,2
    mem[18'o102]=36'o202040000200; // MOVEM 1,200
    mem[18'o103]=36'o254200000000; // HALT
    if ($value$plusargs("fixture=%s",fixture_file))
      $readmemh(fixture_file,mem);
    // Synchronous resets require active phase clocks.
    repeat (20) @(negedge phase[1]); rst=0;
    wait(halt);
    $display("RESET HALT n=%0d pc=%06o",n,pc);
    @(negedge phase[1]); run=1; exec=1; cont=1;
    @(negedge phase[1]); run=0; exec=0; cont=0;
    wait(!halt); wait(halt);
    $display("FINAL HALT n=%0d pc=%06o result=%012o",n,pc,mem[18'o200]);
    if (mem[18'o200] !== 36'o5) $fatal(1,"wrong arithmetic result");
    $display("KSRTL_END %0d",phase_count);
    $finish;
  end
  initial begin #20000000; $fatal(1,"timeout"); end
endmodule
"""


def diagnostic_fixture(path, output):
    """Finite repetitions of exact original single-word groups.

    No timer interrupt, AOJA loop, original complete AC initialization
    or cache behavior is implied. AC3=0 follows the DSKFA LOOP setup.
    The input is local licensed-source extraction, not bundled data.
    """
    raw = json.loads(path.read_text(encoding="ascii"))
    assert raw["schema"] == "p10perf-dskfaa0-v1"
    by_case = {row["case"]: row for row in raw["entries"] if row["case"]}
    cases = (5, 2, 3, 4, 6, 7, 8, 9, 13, 16)
    groups = []
    memory = {int(a, 8): int(w, 8) for a, w in raw["listed_operand_words"].items()}
    code = int(raw["code_address"], 8)
    memory[0o100] = 0o400140000000  # SETZ 3,
    memory[0o101] = (0o254 << 27) | code
    address = code
    for case in cases:
        row = by_case[case]
        assert len(row["words"]) == 1
        word = int(row["words"][0], 8)
        assert word & 0o777777 != 1
        groups.append((case, word))
        for _ in range(16):
            memory[address] = word
            address += 1
    memory[address] = 0o201040000005
    memory[address + 1] = 0o202040000200
    memory[address + 2] = 0o254200000000
    output.write_text("".join("@%x\n%09x\n" % (a, w)
                              for a, w in sorted(memory.items())), encoding="ascii")
    return groups


def diagnostic_summary(text, groups):
    observations = []
    for line in text.splitlines():
        if line.startswith("KSIR "):
            word, phase, micro, ticks = line.split()[1:]
            observations.append((int(word, 8), int(phase), int(micro), int(ticks)))
    # Require the entire emitted architectural instruction stream of
    # the fixture, including its terminating sentinel-store program.
    expected = [word for _, word in groups for _ in range(16)]
    expected += [0o201040000005, 0o202040000200, 0o254200000000]
    start = next(i for i, row in enumerate(observations) if row[0] == expected[0])
    actual = observations[start:start + len(expected)]
    assert [row[0] for row in actual] == expected, actual[:20]
    rows = []
    for i, (case, word) in enumerate(groups):
        first, last = actual[i * 16], actual[i * 16 + 15]
        rows.append({"case": case, "word": "%012o" % word,
                     "interior_intervals": 15,
                     "phase1_clocks": last[1] - first[1],
                     "microinstructions": last[2] - first[2],
                     "fpga_t_tick_samples": last[3] - first[3]})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rtl", type=Path, required=True,
                        help="local KS10FPGA checkout")
    parser.add_argument("--verilator", default="verilator")
    parser.add_argument("--analyzer", default=str(
        Path(os.environ["PDP10_PREFIX"]) / "bin/p10perf-ks10-seq-v2"))
    parser.add_argument("--dskfa", type=Path,
                        help="optional original DSKFAA0 extraction JSON")
    parser.add_argument("--evidence", type=Path,
                        help="copy validated trace and ROM files into a new directory")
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
    with tempfile.TemporaryDirectory(prefix="p10perf-ks10-rtl-test-v2.",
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
        reports = {}
        for speed in ("fast", "stretched"):
            cmd = [str(d / "obj-v1/Vtb")]
            if speed == "stretched":
                cmd.append("+historical-speed")
            result = subprocess.run(cmd, cwd=d, env=env, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True)
            print("\n".join(l for l in result.stdout.splitlines()
                            if not l.startswith(("KSRTL ", "KSIR "))))
            result.check_returncode()
            assert "RESET HALT" in result.stdout
            assert "FINAL HALT" in result.stdout and "result=000000000005" in result.stdout
            trace = d / ("trace-" + speed + "-v1.txt")
            trace.write_text(result.stdout, encoding="ascii")
            argv = [args.analyzer, str(d / "crom-v1.dat"), str(trace),
                    "--fpga-drom", str(d / "drom-v1.dat")]
            report = subprocess.check_output(argv, text=True)
            profile = json.loads(report)
            assert profile["phase1_clocks"] >= profile["microinstructions"]
            assert not profile["calibrated"]
            reports[speed] = profile
            print(report, end="")
            (d / ("profile-" + speed + "-v1.json")).write_text(report, encoding="ascii")
        fast, stretched = reports["fast"], reports["stretched"]
        assert fast["microinstructions"] == 727
        assert fast["speed_wait_clocks"] == 0
        assert stretched["speed_wait_clocks"] > 0
        assert stretched["phase1_clocks"] > fast["phase1_clocks"]
        # The two modes may spend different numbers of clocks in the
        # console idle loop. Do not equate complete startup path counts.
        # Reject a changed observed CROM word, dropped clocks and truncation.
        trace = d / "trace-fast-v1.txt"
        rows = trace.read_text().splitlines()
        index = next(i for i, line in enumerate(rows) if line.startswith("KSRTL "))
        tokens = rows[index].split()
        tokens[4] = "%027x" % (int(tokens[4], 16) ^ 1)
        rows[index] = " ".join(tokens)
        bad = d / "trace-corrupt-v1.txt"
        bad.write_text("\n".join(rows) + "\n", encoding="ascii")
        result = subprocess.run([args.analyzer, str(d / "crom-v1.dat"), str(bad),
                                 "--fpga-drom", str(d / "drom-v1.dat")],
                                capture_output=True, text=True)
        assert result.returncode == 2 and "control word mismatch" in result.stderr
        rows = trace.read_text().splitlines()
        for kind, damaged in (("clock sequence", rows[:index] + rows[index+1:]),
                              ("unterminated", [l for l in rows
                                                if not l.startswith("KSRTL_END ")])):
            bad.write_text("\n".join(damaged) + "\n", encoding="ascii")
            result = subprocess.run([args.analyzer, str(d / "crom-v1.dat"), str(bad),
                                     "--fpga-drom", str(d / "drom-v1.dat")],
                                    capture_output=True, text=True)
            assert result.returncode == 2 and kind in result.stderr, result.stderr
        if args.dskfa:
            fixture = d / "dskfa-finite-v1.mem"
            groups = diagnostic_fixture(args.dskfa, fixture)
            result = subprocess.run([str(d / "obj-v1/Vtb"), "+historical-speed",
                                     "+fixture=" + str(fixture)], cwd=d, env=env,
                                    capture_output=True, text=True)
            if result.returncode:
                print(result.stdout[-4000:], result.stderr)
            result.check_returncode()
            assert "FINAL HALT" in result.stdout and "result=000000000005" in result.stdout
            trace = d / "trace-dskfa-finite-v1.txt"
            trace.write_text(result.stdout, encoding="ascii")
            report = subprocess.check_output(
                [args.analyzer, str(d / "crom-v1.dat"), str(trace),
                 "--fpga-drom", str(d / "drom-v1.dat")], text=True)
            profile = json.loads(report)
            assert profile["microinstructions"] > stretched["microinstructions"]
            summary = diagnostic_summary(result.stdout, groups)
            summary_path = d / "dskfa-finite-summary-v1.json"
            summary_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="ascii")
            print("DSKFA finite-group observations (not calibrated):")
            print(summary_path.read_text(), end="")
        if args.evidence:
            args.evidence.mkdir(parents=True, exist_ok=False)
            for name in ("crom-v1.dat", "drom-v1.dat",
                         "trace-fast-v1.txt", "trace-stretched-v1.txt",
                         "profile-fast-v1.json", "profile-stretched-v1.json"):
                shutil.copyfile(d / name, args.evidence / name)
            if args.dskfa:
                for name in ("trace-dskfa-finite-v1.txt", "dskfa-finite-summary-v1.json"):
                    shutil.copyfile(d / name, args.evidence / name)
    print("p10perf-ks10-rtl-v2: PASS")


if __name__ == "__main__":
    main()
