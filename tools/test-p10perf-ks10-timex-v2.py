#!/usr/bin/env python3
"""Run original TIMEX and ITRCLK, including the guest reciprocal.

Use a minimal executive environment, original instructions, actual
APR/PI interrupts, and a return sentinel rather than the full monitor.
The default interval is the original 1000 ms.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rtl", required=True, type=Path)
    parser.add_argument("--extraction", required=True, type=Path)
    parser.add_argument("--evidence", required=True, type=Path)
    parser.add_argument("--verilator", default="verilator")
    parser.add_argument("--verilator-root", type=Path)
    parser.add_argument("--milliseconds", type=int, default=1000)
    parser.add_argument("--listing", type=Path, required=True)
    args = parser.parse_args()
    assert 10 <= args.milliseconds <= 1000
    assert args.evidence.is_dir() and not list(args.evidence.iterdir())
    base_path = Path(__file__).with_name("test-p10perf-ks10-rtl-v2.py")
    spec = importlib.util.spec_from_file_location("rtl", base_path)
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    tool_path = Path(os.environ["PDP10_PREFIX"])/"bin/p10perf-dskfa-v2"
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader("dskfa", SourceFileLoader("dskfa", str(tool_path)))
    tool = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tool)
    source, entries, digest = tool.load(args.extraction)
    row = next(r for r in entries.values() if r["case"] == 5)
    loop = tool.loop(source, row, "cache_allowed")
    start = int(loop["code_address"], 8)
    words = [int(w, 8) for w in loop["words"]]
    # Decode original emitted words, including the grouped I/O opcode.
    # Require the identical listing used by the extraction.
    import hashlib
    import re
    listing = args.listing.read_bytes()
    assert hashlib.sha256(listing).hexdigest() == source["source_sha256"]
    source_path = Path.home() / "git/daimos-tools/p10perf-source-v3.py"
    spec = importlib.util.spec_from_file_location("listing", source_path)
    decoder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(decoder)
    assert decoder.dskfa(listing.decode("latin-1"))["entries"] == source["entries"]
    listing_words = {}
    for line in listing.decode("latin-1").splitlines():
        m = decoder.ENTRY.match(line)
        if not m:
            continue
        address = int(m[1],8)
        if not (0o30701<=address<=0o30713 or
                0o30730<=address<=0o30762 or
                address in (0o31036,0o31037,0o31040,0o30042)):
            continue
        value = m[2]
        io = re.match(r"7 ([0-7]{3}) ([0-7]{2}) ([01]) ([0-7]{2}) ([0-7]{6})",value)
        if io:
            device, function, indirect, index, ea = map(lambda x:int(x,8),io.groups())
            word = (7<<33)|(device<<24)|(function<<21)|(indirect<<22)|(index<<18)|ea
            # The listing device is shifted in the combined opcode;
            # the function field occupies the low bits of the AC field.
        else:
            word = decoder.listing_word(value)
        if word is not None:
            listing_words[address]=word
    # Compare grouped I/O fields with independently transcribed originals.
    expected_io = {0o30705:0o700200060040,0o30707:0o700340000040,
        0o30711:0o700200120061,0o30712:0o700600012300,
        0o30731:0o700240000000,0o30734:0o700200020021,
        0o30736:0o700200020041,0o30737:0o700600000400}
    assert all(listing_words[k]==v for k,v in expected_io.items()),listing_words
    assert all(a in listing_words for a in range(0o30701,0o30714))
    assert all(a in listing_words for a in range(0o30730,0o30763))
    assert listing_words[0o31037]==1000<<12
    assert listing_words[0o31040]==1000000000
    table = int(row["measurement_address"],8)
    table_words = {decoder.listing_word(m[2])
                   for line in listing.decode("latin-1").splitlines()
                   if (m := decoder.ENTRY.match(line)) and int(m[1],8)==table}
    table_words.discard(None)
    assert len(table_words)==1
    table_initial = table_words.pop()
    assert table_initial >> 18 == 0
    # Bootstrap: set group count C, table base TB and a small stack;
    # call actual TIMEX using PUSHJ. Keep MONFLG=-1 (executive).
    memory = {
        0o42: 0o264000030730, 0o421: 0o255000000000,
        0o600: 0o520000000000, 0o614: 0o520030520031,
        0o616: 0o520034520035, 0o617: 0o520036000000,
        0o100: 0o701200020000, 0o101: 0o400140000000,
        0o102: 0o201100000000 | int(row["entry_address"],8),
        0o103: 0o201340000000 | loop["groups_per_loop"],
        0o104: 0o200740000110, 0o105: 0o700600010000,
        0o106: 0o260740030701, 0o107: 0o254200000000,
        0o110: 0o777760000200,
        0o30700: loop["words_per_group"],
        0o34462: 0o255000000000,
        table: table_initial,
    }
    memory.update(listing_words)
    memory[0o31037]=args.milliseconds<<12
    # Preserve the source's monitor flag and restore SAV41.
    assert memory[0o30042]==0o777777777777
    memory.update({start+i:w for i,w in enumerate(words)})
    bench = base.BENCH.replace("always #10 clk=~clk;", "always #18.75 clk=~clk;")
    bench = bench.replace(".cslTIMEREN(1'b0)", ".cslTIMEREN(1'b1)")
    bench = bench.replace(".cslCACHEEN(1'b0)", ".cslCACHEEN(1'b1)")
    # PI10 issues WRU even for internal APR requests. No external
    # device responds, so the existing NXD timeout supplies zero.
    # Do not acknowledge or invent a vector. Other I/O is still fatal.
    bench = bench.replace("(bus.busADDRO[10] && !cir_read)",
        "(bus.busADDRO[10] && !cir_read && (bus.busADDRO & 36'o737777777777)!=36'o005301000000)")
    a = bench.index("      if (cpu.clkenEX && cpu.uDROM.loadIR)")
    b = bench.index("    end\n    if (!rst && cpu.clkenCR)",a)
    bench = bench[:a] + r"""
      if (cpu.memory_rejected || cpu.uMOS.refresh_error)
        $fatal(1,"memory/refresh rejected: tick=%0d u=%04o pc=%06o vma=%012o bus=%012o flags=%b refresh=%b start=%b consume=%b abort=%b pending=%b ready=%b sweep=%b wait=%b req=%b raw=%b ack=%b",phase_count,cpu.uUSEQ.uSTACK.currADDR,pc,cpu.vmaREG,bus.busADDRO,cpu.pageFLAGS,cpu.uMOS.refresh_error,cpu.uHISTMEM.start,cpu.uHISTMEM.consume,cpu.uHISTMEM.abort_mem,cpu.uHISTMEM.pending,cpu.uHISTMEM.ready,cpu.uHISTMEM.sweep,cpu.adapter_wait,cpu.adapter_request,cpu.raw_request,cpu.adapter_ack);
      if (bus.busREQO && (bus.busADDRO & 36'o737777777777)==36'o005301000000) begin
        if (bus.busACKI) $fatal(1,"unexpected external WRU acknowledgement");
        wru_clocks=wru_clocks+1;
      end
      if (cpu.timerINTR && !last_timer)
        $display("TICK %0d u=%04o pc=%06o pending=%b ready=%b",phase_count,cpu.uUSEQ.uSTACK.currADDR,pc,cpu.uHISTMEM.pending,cpu.uHISTMEM.ready);
      last_timer=cpu.timerINTR;
      if (cpu.uMOS.refresh_active &&
          (cpu.mos_grant || cpu.uMOS.command || cpu.mos_ack))
        $fatal(1,"MOS operation during refresh");
      if (cpu.clkenEX && cpu.uDROM.loadIR) begin
        if (cpu.dbus==36'oLOOPWORD) begin
          if (groups==0) first_clock=phase_count;
          groups=groups+1;
        end else if (cpu.dbus==36'o344400035104)
          closes=closes+1;
        else if (cpu.dbus==36'o254200000000)
          handler_halts=handler_halts+1;
      end
      // PI50 fetches the interrupt instruction without LOAD IR.
      if (cpu.clkenEX && cpu.uUSEQ.uSTACK.currADDR==12'o3677) begin
        if (groups==0 || cpu.vmaREG[18:35]!=18'o42 ||
            cpu.adapter_data!=36'o264000030730)
          $fatal(1,"unexpected interrupt vector vma=%012o data=%012o",
                 cpu.vmaREG,cpu.adapter_data);
        if (vectors==0) vector_clock=phase_count;
        vectors=vectors+1;
        saved_cc=cpu.uRAMFILE.ram[8];
        $display("VECTOR %0d pc=%06o",phase_count,pc);
      end
""" .replace("LOOPWORD","%012o"%words[0]) + bench[b:]
    bench = bench.replace("integer n=0, phase_count=0, t_count=0;",
                          "integer n=0, phase_count=0, t_count=0;\n"
                          "  integer groups=0, closes=0, vectors=0, first_clock=0, vector_clock=0, wru_clocks=0, handler_halts=0, saved_cc=0;\n  reg last_timer=0;")
    bench = bench.replace('if (n>5000)', 'if (n>20000000)')
    bench = bench.replace("#20000000;", "#%d;" % ((2*args.milliseconds+10)*1000000))
    a = bench.index('    $display("FINAL HALT')
    b = bench.index("    $finish;",a)
    bench = bench[:a] + r"""
    if (vectors!=1 || groups<1 || vector_clock<=first_clock || wru_clocks<1 || handler_halts!=1)
      $fatal(1,"timer vector/handler not reached vectors=%0d groups=%0d halts=%0d wru=%0d pc=%06o saved=%012o",vectors,groups,handler_halts,wru_clocks,pc,mem[18'o30730]);
    if (mem[18'o30730][18:35] < 18'o35104 ||
        mem[18'o30730][18:35] > 18'o36000)
      $fatal(1,"saved PC outside timing loop");
    $display("TIMER PASS groups=%0d closes=%0d cc=%0d saved=%012o first=%0d vector=%0d wru=%0d iterations=%0d raw=%0d table=%012o",
      groups,closes,saved_cc,mem[18'o30730],first_clock,vector_clock,wru_clocks,cpu.uRAMFILE.ram[4],cpu.uRAMFILE.ram[5],mem[18'oTABLE]);
""".replace("TABLE","%06o"%table) + bench[b:]
    rtl = args.rtl.resolve()
    cpu = rtl / "fpga/ks10/cpu"
    rom = rtl / "microcode/V130R1/cram4k.mcr"
    env = os.environ.copy()
    if args.verilator_root:
        env["VERILATOR_ROOT"] = str(args.verilator_root.resolve())
    tmp = Path(env.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10perf-ks10-timex-v2.",dir=tmp) as name:
        d=Path(name)
        for kind in ("crom","drom"):
            argv=["gawk"] + (["-v","SERIALNUM=2020"] if kind=="crom" else [])
            with (d/(kind+"-v1.dat")).open("w") as stream:
                subprocess.run([*argv,"-f",str(cpu/"useq"/(kind+".awk")),str(rom)],
                               stdout=stream,check=True)
        b=d/"timer-v1.sv"
        b.write_text(bench,encoding="ascii")
        fixture=d/"timer-v1.mem"
        fixture.write_text("".join("@%x\n%09x\n"%(a,w) for a,w in sorted(memory.items())),encoding="ascii")
        files=[rtl/"fpga/ks10/ks10bus.sv",*sorted(cpu.glob("*.v")),
               *sorted(cpu.glob("*.sv")),*sorted((cpu/"useq").glob("*.v")),b]
        build=subprocess.run([args.verilator,"--binary","--timing","-Wno-fatal",
            "--top-module","tb","-j","2","--Mdir",str(d/"obj-v1"),
            "-I"+str(cpu),"-I"+str(cpu/"useq"),"-DCLKFRQ=6666667",
            '-DCROM_DAT="'+str(d/"crom-v1.dat")+'"','-DDROM_DAT="'+str(d/"drom-v1.dat")+'"',
            *map(str,files)],cwd=d,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        (args.evidence/"build-v1.txt").write_text(build.stdout,encoding="utf-8")
        build.check_returncode()
        proc=subprocess.run([str(d/"obj-v1/Vtb"),"+historical-speed","+fixture="+str(fixture)],
                            cwd=d,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        (args.evidence/"events-v1.txt").write_text(proc.stdout,encoding="ascii")
        print("\n".join(l for l in proc.stdout.splitlines() if not l.startswith("TICK ")))
        proc.check_returncode()
        line=next(l for l in proc.stdout.splitlines() if l.startswith("TIMER PASS "))
        values=dict(x.split("=") for x in line.split()[2:])
        pc=int(values["saved"],8)&0o777777
        cc=int(values["cc"])
        groups=int(values["groups"])
        expected=cc*loop["groups_per_loop"]+pc-start
        assert abs(groups-expected)<=1,(groups,expected)
        assert abs(int(values["closes"])-cc)<=1
        ns=(int(values["vector"])-int(values["first"]))*150
        assert abs(ns-args.milliseconds*1000000) < 1100000,(ns,args.milliseconds)
        report={"schema":"p10perf-ks10-timex-v2","calibrated":False,
                "interval_ms":args.milliseconds,"observed_ns":ns,
                "iterations":expected,"fetched_groups":groups,"saved_pc":"%06o"%pc,
                "extraction_sha256":digest}
        raw=tool.itrclk(row,"cache_allowed",start,cc,pc)
        assert int(values["iterations"])==expected
        assert int(values["raw"])==raw
        assert int(values["table"],8)==(raw<<18)|table_initial
        report["itrclk_raw_ns"]=raw
        report["table_word"]=values["table"]
        report["listing_sha256"]=hashlib.sha256(listing).hexdigest()
        ticks = [int(l.split()[1]) for l in proc.stdout.splitlines()
                 if l.startswith("TICK ")]
        assert len(ticks) == 2*args.milliseconds, len(ticks)
        spacing = [b-a for a,b in zip(ticks,ticks[1:])]
        assert min(spacing)>0
        report.update(timer_ticks=len(ticks),
                      min_tick_clocks=min(spacing),
                      max_tick_clocks=max(spacing),
                      mean_tick_ns=(ticks[-1]-ticks[0])*150/len(spacing))
        (args.evidence/"summary-v1.json").write_text(json.dumps(report,indent=2)+"\n",encoding="ascii")
        print(json.dumps(report,sort_keys=True))


if __name__=="__main__":
    main()
