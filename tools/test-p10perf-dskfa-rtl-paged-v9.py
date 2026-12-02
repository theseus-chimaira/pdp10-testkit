#!/usr/bin/env python3
"""Run original finite DSKFA loops, including taken branches and skips.

The v10 prepared CPU includes cache, nominal MOS timing and refresh.
This is not the full original timer-driven diagnostic or a calibration.
"""
import argparse
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile


def module(path, name):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    result = importlib.util.module_from_spec(spec)
    loader.exec_module(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    prefix = Path(os.environ["PDP10_PREFIX"])
    parser.add_argument("--rtl", type=Path, required=True)
    parser.add_argument("--extraction", type=Path, required=True)
    parser.add_argument("--tool", type=Path, default=prefix / "bin/p10perf-dskfa-v2")
    parser.add_argument("--analyzer", type=Path, default=prefix / "bin/p10perf-ks10-seq-v2")
    parser.add_argument("--verilator", default="verilator")
    parser.add_argument("--verilator-root", type=Path)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--cases", default="1,2,3,4,5,6,7,8,9",
                        help="comma-separated printed cases; both baselines always run")
    parser.add_argument("--layout", choices=("cache_allowed", "cache_inhibited"),
                        default="cache_allowed",
                        help="original SETRUN 512- or 2000-word footprint")
    parser.add_argument("--cache-off-control", action="store_true",
                        help="also run cache off with the same short loop footprint")
    parser.add_argument("--peripherals", type=Path, required=True, help="upstream KS10FPGA source")
    args = parser.parse_args()
    if args.layout == "cache_inhibited" and args.cache_off_control:
        parser.error("cache-inhibited layout already disables cache")
    modes = ((False,) if args.layout == "cache_inhibited" else
             (True, False) if args.cache_off_control else (True,))
    tool = module(args.tool, "dskfa")
    base = module(Path(__file__).with_name("test-p10perf-ks10-rtl-v2.py"), "rtl")
    source, entries, digest = tool.load(args.extraction)
    bench = base.BENCH
    bench = bench.replace("always #10 clk=~clk;", "always #18.75 clk=~clk;")
    # Two 222-group double-precision loops can exceed 20 ms even
    # on the original hardware. Retain independent clock and
    # microinstruction watchdogs, but budget for long loops.
    assert "#20000000;" in bench
    # Long loops can take more than 250 ms with slow double precision.
    bench = bench.replace("#20000000;", "#500000000;" if
                          args.layout == "cache_inhibited" else "#100000000;")
    bench = bench.replace("reg ks_speed=0;", "reg ks_speed=0;\n  reg cache_on=0;")
    bench = bench.replace(".cslCACHEEN(1'b0)", ".cslCACHEEN(cache_on)")
    bench = bench.replace('ks_speed=$test$plusargs("historical-speed");',
                          'ks_speed=$test$plusargs("historical-speed");\n'
                          '    cache_on=$test$plusargs("cache");')
    bench = bench.replace("cpu.memWAIT | cpu.ioWAIT,", "cpu.adapter_stall | cpu.ioWAIT,")
    bench = bench.replace("      // Observe all phase-1 clocks", r"""      if (cpu.memory_rejected)
        $fatal(1,"memory adapter rejected cycle at %04o",cpu.uUSEQ.uSTACK.currADDR);
      if (cpu.uMOS.refresh_error)
        $fatal(1,"overdue refresh");
      if (cpu.uMOS.refresh_active &&
          (cpu.mos_grant || cpu.uMOS.command || cpu.mos_ack))
        $fatal(1,"MOS operation during refresh");
      if (cpu.uMOS.refresh_active)
        $display("KSREF %0d %b %b %b %b",phase_count,
          cpu.uMOS.refresh_done,cpu.clkenCR,cpu.cache_accept,
          cpu.adapter_request && !cpu.mos_io);
      if (cpu.cache_accept)
        $display("KSHIT %0d %012o",phase_count,cpu.vmaREG);
      if (cpu.clkenEX && cpu.adapter_sweep)
        $display("KSSWEEP %0d %03o",phase_count,cpu.dp[28:35]);
      if (cpu.clkenEX && cpu.uDROM.loadIR)
        $display("KSIRVMA %0d %012o",phase_count,cpu.vmaREG);
      if (cpu.clkenEX && cpu.uDROM.loadIR &&
          cpu.dbus==36'o255000000000)
        $display("KSJFCL %0d %012o",phase_count,cpu.vmaREG);
      if (cpu.mos_grant || cpu.mos_ack)
        $display("KSMOS %0d %b %b %b %b %012o",phase_count,cpu.mos_grant,
          cpu.mos_ack,cpu.adapter_wait,bus.busADDRO[5],bus.busADDRO);
      // Observe all phase-1 clocks""")
    # Connect the actual upstream UBA and RH11 register controller.
    # No disk media or DMA: the diagnostic accesses RHCS1 only.
    old = "  assign bus.busACKI=bus.busREQO && (!bus.busADDRO[10] || cir_read);"
    assert old in bench
    bench = bench.replace(old, r"""  ks10bus ubabus();
  unibus ub[1:5]();
  massbus mb();
  wire rh_cycle=bus.busADDRO[10] && bus.busADDRO[14:17]==1 &&
                bus.busADDRO[18:35]==18'o776700;
  UBA #(.ubaNUM(4'd1)) uUBA(.rst(rst),.clk(phase[1]),.ks10bus(ubabus),.unibus(ub));
  RH11 uRH(.unibus(ub[1]),.massbus(mb));
  assign ubabus.busREQI=bus.busREQO && rh_cycle;
  assign ubabus.busADDRI=bus.busADDRO;
  assign ubabus.busDATAI=bus.busDATAO;
  assign ubabus.busACKI=0;
  assign ubabus.busINTRI=0;
  assign bus.busACKI=bus.busREQO &&
         (rh_cycle ? ubabus.busACKO : (!bus.busADDRO[10] || cir_read));
  for (genvar i=2;i<=5;i=i+1) begin
    assign ub[i].devINTRO=0;
    assign ub[i].devACLO=0;
    assign ub[i].devREQO=0;
    assign ub[i].devACKO=0;
    assign ub[i].devADDRO=0;
    assign ub[i].devDATAO=0;
  end
  assign mb.mbACLO=0;
  assign mb.mbREQO=0;
  assign mb.mbDATAO=0;
  assign mb.mbCPE=0;
  assign mb.mbDPE=0;
  assign mb.mbINCBA=0;
  assign mb.mbDECBA=0;
  assign mb.mbINCWC=0;
  assign mb.mbWCE=0;
  assign mb.mbNPRO=0;
  assign mb.mbDVA=1;
  assign mb.mbDPR=1;
  assign mb.mbDRY=1;
  assign mb.mbREGDAT=0;
  assign mb.mbREGACK=mb.mbREAD || mb.mbWRITE;
  for (genvar j=0;j<8;j=j+1) begin
    assign mb.mbATA[j]=0;
    assign mb.mbDRYA[j]=(j==0);
    assign mb.mbERRA[j]=0;
  end
  always @(posedge phase[1]) begin
    if (!rst && ubabus.busREQO) $fatal(1,"unexpected UBA DMA");
    if (!rst && ub[1].devREQI && ub[1].devACKO)
      $display("KSRH %0d %012o %012o %012o",phase_count,
        ub[1].devADDRI,ub[1].devDATAI,ub[1].devDATAO);
  end""")
    bench = bench.replace("bus.busADDRO[10] ? cir : mem[ma]",
                          "rh_cycle ? ubabus.busDATAO : (bus.busADDRO[10] ? cir : mem[ma])")
    bench = bench.replace("bus.busADDRO[10] && !cir_read",
                          "bus.busADDRO[10] && !cir_read && !rh_cycle")
    # Terminate after the second closing AOJA is fetched, before executing it.
    # The interval between the two IR loads includes one closing branch and
    # every word of the following loop body.
    bench = bench.replace("integer n=0, phase_count=0, t_count=0;",
                          "integer n=0, phase_count=0, t_count=0, closes=0;\n"
                          "  reg finished=0;")
    needle = '      // Observe all phase-1 clocks'
    assert needle in bench
    bench = bench.replace(needle, '''      if (cpu.clkenEX && cpu.uDROM.loadIR &&
          cpu.dbus==36'o344400035104) begin
        closes=closes+1;
        if (closes==2) finished=1;
      end
''' + needle)
    bench = bench.replace('if (n>5000)', 'if (n>2000000)' if
                          args.layout == 'cache_inhibited' else 'if (n>500000)')
    a = bench.index('    wait(!halt); wait(halt);')
    b = bench.index('    $display("KSRTL_END', a)
    bench = bench[:a] + '''    wait(finished);
    @(negedge phase[1]);
    if (cpu.uRAMFILE.ram[8] !== 36'o1)
      $fatal(1,"wrong AOJA counter %012o",cpu.uRAMFILE.ram[8]);
    $display("LOOP PASS CC=%012o",cpu.uRAMFILE.ram[8]);
''' + bench[b:]
    rtl = args.rtl.resolve()
    src = rtl / "fpga"
    cpu = src / "ks10/cpu"
    rom = rtl / "microcode/V130R1/cram4k.mcr"
    env = os.environ.copy()
    if args.verilator_root:
        env["VERILATOR_ROOT"] = str(args.verilator_root.resolve())
    tmp = Path(env.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10perf-dskfa-rtl-paged-v9.", dir=tmp) as name:
        d = Path(name)
        for kind in ("crom", "drom"):
            argv = ["gawk"] + (["-v", "SERIALNUM=2020"] if kind == "crom" else [])
            with (d / (kind + "-v1.dat")).open("w") as stream:
                subprocess.run([*argv, "-f", str(cpu / "useq" / (kind + ".awk")),
                                str(rom)], stdout=stream, check=True, env=env)
        b = d / "loop-v1.sv"
        b.write_text(bench, encoding="ascii")
        files = [src / "ks10/ks10bus.sv", *sorted(cpu.glob("*.v")),
                 *sorted(cpu.glob("*.sv")), *sorted((cpu / "useq").glob("*.v")), b]
        peripheral = args.peripherals.resolve() / "fpga/ks10"
        files += [peripheral / "unibus.sv", peripheral / "massbus.sv",
                  peripheral / "utils/edgetrig.v",
                  *sorted((peripheral / "uba").glob("*.sv")),
                  *sorted((peripheral / "rh11").glob("*.sv")),
                  *sorted((peripheral / "rh11").glob("*.v"))]
        # The prepared v5 core already has the widened native divider.
        clock_hz = 6666667
        cmd = [args.verilator, "--binary", "--timing", "-Wno-fatal",
               "--top-module", "tb", "-j", "2", "--Mdir", str(d / "obj-v1"),
               "-I" + str(cpu), "-I" + str(cpu / "useq"),
               "-I" + str(peripheral / "rh11"), "-I" + str(peripheral / "uba"),
               "-I" + str(peripheral / "cpu"), "-DCLKFRQ=%d" % clock_hz,
               '-DCROM_DAT="' + str(d / "crom-v1.dat") + '"',
               '-DDROM_DAT="' + str(d / "drom-v1.dat") + '"', *map(str, files)]
        build = subprocess.run(cmd, cwd=d, env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True)
        if build.returncode:
            print(build.stdout)
            build.check_returncode()
        results = []
        # Include both hidden baselines, branch relocation and a
        # multiword group. Avoid UUO, privileged I/O and mutable
        # setup-dependent groups until full diagnostic setup is present.
        selected = {"031050", "031076"}
        cases = {int(x) for x in args.cases.split(",")}
        for cache_enabled in modes:
            layout = args.layout
            mode = "cache-on" if cache_enabled else "cache-off"
            for address, row in entries.items():
                if address not in selected and row["case"] not in cases:
                    continue
                loop = tool.loop(source, row, layout)
                start = int(loop["code_address"], 8)
                words = [int(w, 8) for w in loop["words"]]
                memory = {int(a, 8): int(w, 8) for a, w in
                          source["listed_operand_words"].items()}
                memory[0o35051] = 0  # TIMEX clears TEMP
                # Minimal KI-style executive identity mapping: page zero,
                # CACHE page 035 and the next page (closing AOJA at 036000).
                # EPT begins at physical 0. No user/interrupt setup claimed.
                # DSQDA $SMI and $MEPAG install JFCL as arithmetic
                # overflow trap instruction at executive offset 421.
                # Preserve traps rather than silently suppressing them.
                memory[0o421] = 0o255000000000
                # Original DSKFA START lines 735--737: executive MUUO
                # vectors return via MONUUO and the saved PC at 425.
                memory[0o430] = 0o35053
                memory[0o431] = 0o35053
                memory[0o600] = 0o520000000000
                memory[0o616] = 0o000000520035
                memory[0o617] = 0o520036000000
                if layout == "cache_inhibited":
                    # Original CODSIZ = CACHE + decimal 2000, rather
                    # than 512. Map all code pages, including AOJA.
                    assert 0o40720 <= start + len(words) - 1 <= 0o40722
                    memory[0o617] = 0o520036520037
                    memory[0o620] = 0o520040000000
                memory[0o100] = 0o701200020000  # WREBR 20000
                memory[0o101] = 0o400140000000  # SETZ 3,
                memory[0o102] = 0o201400000000  # MOVEI CC,0
                # TIMEX lines 806--807 initialize AC0 and location 41
                # with JSP LOCUUO before entering the timed loop.
                memory[0o110] = 0o265000035054
                memory[0o103] = 0o200000000110  # MOVE [JSP LOCUUO]
                memory[0o104] = 0o202000000041  # MOVEM 41
                memory[0o105] = (0o254 << 27) | start
                memory.update({start + i: w for i, w in enumerate(words)})
                fixture = d / "fixture-v1.mem"
                fixture.write_text("".join("@%x\n%09x\n" % (a, w)
                                           for a, w in sorted(memory.items())), encoding="ascii")
                trace = d / "trace-v1.txt"
                with trace.open("w") as stream:
                    proc = subprocess.run([str(d / "obj-v1/Vtb"), "+historical-speed",
                                           "+fixture=" + str(fixture)] +
                                          (["+cache"] if cache_enabled else []), cwd=d, env=env,
                                          stdout=stream, stderr=subprocess.STDOUT)
                if proc.returncode:
                    if args.evidence:
                        args.evidence.mkdir(parents=True, exist_ok=True)
                        trace.rename(args.evidence / ("failed-%s-%s-v1.txt" % (mode,address)))
                        trace = args.evidence / ("failed-%s-%s-v1.txt" % (mode,address))
                    with trace.open("rb") as stream:
                        stream.seek(max(0, trace.stat().st_size - 4000))
                        print(stream.read().decode("ascii", errors="replace"))
                    proc.check_returncode()
                profile = json.loads(subprocess.check_output(
                    [str(args.analyzer), str(d / "crom-v1.dat"), str(trace),
                     "--fpga-drom", str(d / "drom-v1.dat")], text=True))
                actual = []
                closed = False
                trap_clocks = set()
                hits = []
                sweeps = []
                rh_accesses = []
                mos = []
                refresh = []
                with trace.open() as stream:
                    for line in stream:
                        if line.startswith("KSIR "):
                            word, clock, micro, tick = line.split()[1:]
                            actual.append((int(word, 8), int(clock), int(micro), int(tick)))
                        elif line.startswith("KSJFCL "):
                            _, t, vma = line.split()
                            # The monitor trap instruction is fetched from
                            # physical EPT+421, not the generated loop.
                            if int(vma,8)&0o777777 == 0o421:
                                trap_clocks.add(int(t))
                        elif line.startswith("KSRH "):
                            _, t, a, inp, out = line.split()
                            rh_accesses.append((int(t),int(a,8),int(inp,8),int(out,8)))
                        elif line.startswith("KSSWEEP "):
                            _, t, offset = line.split()
                            sweeps.append((int(t),int(offset,8)))
                        elif line.startswith("KSHIT "):
                            hits.append(int(line.split()[1]))
                        elif line.startswith("KSREF "):
                            refresh.append(tuple(map(int,line.split()[1:])))
                        elif line.startswith("KSMOS "):
                            _,t,g,a,wready,w,bus = line.split()
                            mos.append((int(t),int(g),int(a),int(wready),int(w),int(bus,8)))
                        elif line.startswith("LOOP PASS CC="):
                            closed = True
                assert closed and not profile["calibrated"]
                # Validate the complete fetched instruction stream after
                # the setup jump; no assumption about instruction timings.
                i = next(i for i, r in enumerate(actual) if r[0] == memory[0o105])
                fetched = actual[i + 1:]
                body = [r for r in fetched if r[1] not in trap_clocks]
                # Original groups for taken skip, JSR and indirect JRSTF
                # contain a literal 1 as a relocation/return-storage word.
                # This word is not an executed instruction. Verify the
                # explicit expected stream, not whatever happened to run.
                skip_filler = {20, 24, 98, 101, 104, 106, 108, 110, 112, 114, 116}
                expected = words
                if row["case"] in skip_filler:
                    assert len(row["words"]) == 2 and row["words"][1] == "000000000001"
                    expected = words[:-1:2] + words[-1:]
                if row["case"] in (35, 36):
                    # MUUO fetches the monitor return instruction;
                    # LUUO loads the instruction at 41, which invokes
                    # LOCUUO via JSP, before returning through AC0.
                    nested = ([0o254120000425] if row["case"] == 35 else
                              [0o265000035054, 0o254120000000])
                    expected = [w for op in words[:-1] for w in
                                [op] + nested] + words[-1:]
                if row["case"] == 121:
                    # XCT loads the operand JFCL into IR at 1044, so
                    # validate the nested instruction as well as XCT.
                    assert row["words"] == ["256000035026"]
                    assert memory[0o35026] == 0o255000000000
                    expected = [w for op in words[:-1] for w in
                                (op, memory[0o35026])] + words[-1:]
                if [r[0] for r in body] != expected * 2 and args.evidence:
                    args.evidence.mkdir(parents=True, exist_ok=True)
                    import shutil
                    shutil.copyfile(trace, args.evidence / ("failed-stream-%s-%s-v1.txt" % (mode,address)))
                assert [r[0] for r in body] == expected * 2, (
                    address, len(body), len(expected),
                    next(((i, "%012o" % actual_word[0], "%012o" % wanted)
                          for i, (actual_word, wanted) in
                          enumerate(zip(body, expected * 2)) if actual_word[0] != wanted),
                         None))
                first, last = body[len(expected)-1], body[-1]
                clocks, micros, ticks = (last[j] - first[j] for j in (1, 2, 3))
                assert clocks == ticks, (address, clocks, ticks)
                interval_hits = sum(first[1] <= t < last[1] for t in hits)
                interval_mos = [r for r in mos if first[1] <= r[0] < last[1]]
                interval_sweeps = [offset for t,offset in sweeps if first[1] <= t < last[1]]
                if row["case"] in (59,60):
                    # Writing EBR/UBR clears the entire directory. A
                    # repeated loop need not contain any cache hits.
                    assert set(interval_sweeps) == set(range(256)), (address,len(interval_sweeps))
                else:
                    assert (interval_hits > 0) == cache_enabled, (address, interval_hits)
                interval_ref = [r for r in refresh if first[1] <= r[0] < last[1]]
                assert interval_ref and sum(r[1] for r in interval_ref)>0
                count = loop["groups_per_loop"]
                interval_rh = [r for r in rh_accesses if first[1] <= r[0] < last[1]]
                if row["case"] in (62,63):
                    expected_address = 0o015201776700 if row["case"] == 62 else 0o045201776700
                    assert len(rh_accesses) == 2*count and len(interval_rh) == count
                    assert all(r[1] == expected_address for r in rh_accesses)
                    if row["case"] == 62:
                        assert all(r[2] == 0 for r in rh_accesses)
                else:
                    assert not rh_accesses
                # Sampled FPGA T clock is nominally 150 ns, not an
                # independently calibrated physical KS10 clock.
                raw_ns = ticks * 150 // count
                result = {"layout": layout, "rtl_cache_enabled": cache_enabled, "native_t_clock": True, "case": row["case"],
                          "measurement_address": address, "groups": count,
                          "phase1_clocks": clocks, "microinstructions": micros,
                          "fpga_t_samples": ticks, "experimental_raw_ns": raw_ns,
                          "cache_hits": interval_hits,
                          "refresh_clocks": len(interval_ref),
                          "refresh_done": sum(r[1] for r in interval_ref),
                          "refresh_cpu_progress": sum(r[2] for r in interval_ref),
                          "refresh_cache_hits": sum(r[3] for r in interval_ref),
                          "refresh_request_overlap": sum(r[4] for r in interval_ref),
                          "cache_sweep_steps": len(interval_sweeps),
                          "rh_accesses": len(interval_rh),
                          "overflow_traps": sum(first[1] <= t < last[1] for t in trap_clocks),
                          "mos_grants": sum(r[1] for r in interval_mos),
                          "mos_acks": sum(r[2] for r in interval_mos),
                          "write_grants_before_data": sum(r[1] and r[4] and not r[3] for r in interval_mos)}
                results.append(result)
                print(json.dumps(result, sort_keys=True), flush=True)
                if args.evidence:
                    args.evidence.mkdir(parents=True, exist_ok=True)
                    path = args.evidence / ("%s-%s-v1.txt" % (mode, address))
                    assert not path.exists()
                    trace.rename(path)
                    checkpoint = args.evidence / "observations-v1.json"
                    pending = args.evidence / "observations-pending-v1.json"
                    pending.write_text(json.dumps({"schema": "p10perf-dskfa-checkpoint-v1",
                        "calibrated": False, "extraction_sha256": digest,
                        "layout": args.layout,
                        "timex_ac0": "265000035054", "ept_421": "255000000000",
                        "observations": results}, indent=2) + "\n", encoding="ascii")
                    pending.replace(checkpoint)
        # Apply original CALC separately to each cache setting.
        summary = {}
        for enabled in modes:
            mode = "cache-on" if enabled else "cache-off"
            raw = {r["measurement_address"]: r["experimental_raw_ns"]
                   for r in results if r["rtl_cache_enabled"] == enabled}
            summary[mode] = tool.calculate(entries, raw)
        output = {"schema": "p10perf-dskfa-rtl-paged-v9", "calibrated": False,
                  "native_t_clock": True, "timex_ac0": "265000035054", "ept_421": "255000000000",
                  "extraction_sha256": digest, "layout": args.layout, "observations": results,
                  "corrected": summary}
        if args.evidence:
            (args.evidence / "summary-v1.json").write_text(
                json.dumps(output, indent=2) + "\n", encoding="ascii")
        for mode, rows in summary.items():
            for r in rows:
                if r["corrected_ns"] is not None:
                    print("%s case %3d corrected experimental ns %d" %
                          (mode, r["case"], r["corrected_ns"]))
    print("p10perf-dskfa-rtl-paged-v9: PASS")


if __name__ == "__main__":
    main()
