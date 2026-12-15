#!/usr/bin/env python3
"""Exercise the experimental KS10 memory adapter with real KI-style paging.

Run with cache disabled and enabled; verify architectural results and
one-shot transfer events. Not a historical timing calibration.
"""
import argparse
import json
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rtl", type=Path, required=True)
    parser.add_argument("--verilator", default="verilator")
    parser.add_argument("--verilator-root", type=Path)
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--analyzer", type=Path, default=Path(os.environ["PDP10_PREFIX"]) /
                        "bin/p10perf-ks10-seq")
    parser.add_argument("--write-test", choices=("bus", "local"), required=True,
                        help="prepared model: bus transaction or local permission test")
    args = parser.parse_args()
    p = Path(__file__).with_name("test-p10perf-ks10-rtl.py")
    spec = importlib.util.spec_from_file_location("ksrtl", p)
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    bench = base.BENCH
    bench = bench.replace("reg ks_speed=0;", "reg ks_speed=0;\n  reg cache_on=0;")
    bench = bench.replace(".cslCACHEEN(1'b0)", ".cslCACHEEN(cache_on)")
    bench = bench.replace('ks_speed=$test$plusargs("historical-speed");',
                          'ks_speed=$test$plusargs("historical-speed");\n'
                          '    cache_on=$test$plusargs("cache");')
    # Exercise retained response and actual stalls with a synthetic
    # three-clock ACK delay. This is not a historical MOS-memory model.
    old = "  assign bus.busACKI=bus.busREQO && (!bus.busADDRO[10] || cir_read);"
    assert bench.count(old)==1
    bench = bench.replace(old, r"""  reg [2:0] ack_delay=0;
  always @(posedge phase[1])
    if (rst || !bus.busREQO || bus.busACKI)
      ack_delay <= 0;
    else if (ack_delay < 3)
      ack_delay <= ack_delay+1;
  assign bus.busACKI=bus.busREQO &&
                     (bus.busADDRO[10] ? cir_read :
                      (!$test$plusargs("delayed") || ack_delay==3));""")
    # EPT at physical page zero, KI paging. Executive virtual page 0
    # maps to physical 0; virtual page 1 maps to physical 2.
    # DSKEB PMAPRT uses EPT+600+VP/2 and 520000+physical page.
    a = bench.index("    mem[18'o200]=")
    b = bench.index("    if ($value$plusargs", a)
    bench = bench[:a] + """    mem[18'o600]=36'o520000520002;
    mem[18'o2000]=36'o7;
    mem[18'o2001]=36'o777777777777;
    mem[18'o100]=36'o701200020000; // WREBR 20000
    mem[18'o101]=36'o200040001000; // MOVE 1,1000
    mem[18'o102]=36'o271040000002; // ADDI 1,2
    mem[18'o103]=36'o202040001001; // MOVEM 1,1001
    mem[18'o104]=36'o200100001001; // MOVE 2,1001
    mem[18'o105]=36'o202100000200; // MOVEM 2,200
    mem[18'o106]=36'o254200000000; // HALT
    if ($test$plusargs("rmw")) begin
      mem[18'o101]=36'o201040000002; // MOVEI 1,2
      mem[18'o102]=36'o272040001000; // ADDM 1,1000
      mem[18'o103]=36'o200100001000; // MOVE 2,1000
      mem[18'o104]=36'o202100000200; // MOVEM 2,200
      mem[18'o105]=36'o254200000000; // HALT
    end
""" + bench[b:]
    bench = bench.replace("mem[18'o200] !== 36'o5",
                          "(mem[18'o200] !== 36'o11 || "
                          "($test$plusargs(\"rmw\") ? mem[18'o2000] : mem[18'o2001]) !== 36'o11)")
    bench = bench.replace("if (n>5000)", "if (n>20000)")
    needle = "      // Observe all phase-1 clocks"
    assert needle in bench
    bench = bench.replace(needle, """      $display("KSMEM %0d %04o %012o %012o %h %h %b %b %b %b %b %b %b %b %012o",
        phase_count,cpu.uUSEQ.uSTACK.currADDR,cpu.vmaREG,bus.busADDRO,
        cpu.pageFLAGS,cpu.pageADDR,cpu.aprFLAGS[23],cpu.clkenEX,
        cpu.uVMA.start_cycle,cpu.uVMA.wait_cycle,cpu.uVMA.abort_cycle,
        cpu.memory_cycle,bus.busREQO,bus.busACKI,bus.busDATAO);
""" + needle)
    bench = bench.replace("      // Observe all phase-1 clocks", r"""      if (cpu.memory_rejected)
        $fatal(1,"memory adapter rejected cycle at %04o",cpu.uUSEQ.uSTACK.currADDR);
      $display("KSADAPT %0d %04o %012o %b%b%b%b%b%b%b%b%b %012o %012o %012o %012o",
        phase_count,cpu.uUSEQ.uSTACK.currADDR,cpu.vmaREG,
        cpu.cycle_loaded,cpu.raw_request,cpu.uHISTMEM.pending,cpu.uHISTMEM.ready,
        cpu.memory_complete,cpu.cache_fill,cpu.memory_rejected,cpu.adapter_stall,
        cpu.cache_accept,cpu.adapter_data,cpu.dbm,cpu.dp,bus.busDATAI);
      // Observe all phase-1 clocks""")
    rtl = args.rtl.resolve()
    src = rtl / "fpga"
    cpu = src / "ks10/cpu"
    rom = rtl / "microcode/V130R1/cram4k.mcr"
    env = os.environ.copy()
    if args.verilator_root:
        env["VERILATOR_ROOT"] = str(args.verilator_root.resolve())
    tmp = Path(env.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10perf-ks10-paged-adapter.", dir=tmp) as path:
        d=Path(path)
        for kind in ("crom","drom"):
            argv=["gawk"] + (["-v","SERIALNUM=2020"] if kind=="crom" else [])
            with (d/(kind+".dat")).open("w") as stream:
                subprocess.run([*argv,"-f",str(cpu/"useq"/(kind+".awk")),str(rom)],
                               stdout=stream,check=True,env=env)
        b=d/"tb.sv"
        b.write_text(bench,encoding="ascii")
        files=[src/"ks10/ks10bus.sv",*sorted(cpu.glob("*.v")),
               *sorted(cpu.glob("*.sv")),*sorted((cpu/"useq").glob("*.v")),b]
        cmd=[args.verilator,"--binary","--timing","-Wno-fatal","--top-module","tb",
             "-j","2","--Mdir",str(d/"obj"),"-I"+str(cpu),"-I"+str(cpu/"useq"),
             "-DCLKFRQ=12500000",'-DCROM_DAT="'+str(d/"crom.dat")+'"',
             '-DDROM_DAT="'+str(d/"drom.dat")+'"',*map(str,files)]
        proc=subprocess.run(cmd,cwd=d,env=env,stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT,text=True)
        if proc.returncode:
            print(proc.stdout[-10000:])
            proc.check_returncode()
        reports={}
        for delayed,rmw,cache in ((d,r,c) for d in (False,True)
                                  for r in (False,True) for c in (False,True)):
            mode=("rmw-" if rmw else "move-")+("cache-on" if cache else "cache-off")
            if delayed:
                mode+="-delayed"
            trace=d/("trace-"+mode+".txt")
            cmd=[str(d/"obj/Vtb"),"+historical-speed"]
            if cache:
                cmd.append("+cache")
            if rmw:
                cmd.append("+rmw")
            if delayed:
                cmd.append("+delayed")
            with trace.open("w") as out:
                proc=subprocess.run(cmd,cwd=d,env=env,stdout=out,stderr=subprocess.STDOUT)
            if args.evidence:
                args.evidence.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(trace,args.evidence/trace.name)
                shutil.copyfile(b,args.evidence/"tb.sv")
            if proc.returncode:
                print(trace.read_text()[-2500:])
                proc.check_returncode()
            text=trace.read_text()
            assert "FINAL HALT" in text and "result=000000000011" in text
            report=subprocess.check_output([str(args.analyzer),str(d/"crom.dat"),
                                            str(trace),"--fpga-drom",str(d/"drom.dat")],
                                           text=True)
            found=[]
            hit_data=[]
            # Inspect one-shot events, not held request or ACK.
            bus_rows={}
            for line in text.splitlines():
                if line.startswith("KSMEM "):
                    row=line.split()
                    bus_rows[int(row[1])]=row
                if not line.startswith("KSADAPT "):
                    continue
                _,clock,ui,vma,flags,result,dbm,dp,data=line.split()
                v=int(vma,8)
                va=v&0o777777
                if va not in (0o1000,0o1001) or v&(1<<27):
                    continue
                if flags[4]=="1":
                    row=bus_rows[int(clock)]
                    pa=int(row[4],8)&0o17777777
                    assert pa==va+0o1000,(line,row)
                    if v&(1<<30):
                        assert flags[5]=="1" and int(row[-1],8)==0o11,line
                        found.append(("write",va))
                    elif v&(1<<32):
                        assert flags[5]=="1"
                        found.append(("read-test" if v&(1<<31) else "read",va))
                    else:
                        assert v&(1<<31) and flags[5]=="0"
                        found.append(("test",va))
                if flags[8]=="1":
                    assert flags[4]=="0" and flags[5]=="0"
                    hit_data.append((va,int(result,8)))
            target=0o1000 if rmw else 0o1001
            if rmw:
                expected=[("read-test",0o1000),("write",0o1000)]
            else:
                expected = [("read", 0o1000)]
                if args.write_test == "bus":
                    expected.append(("test", 0o1001))
                expected.append(("write", 0o1001))
            if not cache:
                expected.append(("read",target))
            assert found==expected,found
            assert hit_data==([(target,0o11)] if cache else []),hit_data
            print(mode,"PASS",found,"hits",hit_data)
            reports[mode]=json.loads(report)
            assert (reports[mode]["bus_wait_clocks"] > 0) == delayed
            if args.evidence:
                (args.evidence/("profile-"+mode+".json")).write_text(report,encoding="ascii")
        for kind in ("move","rmw"):
            off=reports[kind+"-cache-off-delayed"]
            on=reports[kind+"-cache-on-delayed"]
            assert on["bus_wait_clocks"] < off["bus_wait_clocks"],(off,on)
        print(json.dumps(reports,indent=2))


if __name__=="__main__":
    main()
