#!/usr/bin/env python3
"""Exercise real KI-style paging on the prepared KS10 FPGA core.

This fixture records the original bus and VMA signals. It does not
enable the new cache or imply historical memory timing.
"""
import argparse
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
                        "bin/p10perf-ks10-seq-v2")
    args = parser.parse_args()
    p = Path(__file__).with_name("test-p10perf-ks10-rtl-v2.py")
    spec = importlib.util.spec_from_file_location("ksrtl", p)
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    bench = base.BENCH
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
""" + bench[b:]
    bench = bench.replace("mem[18'o200] !== 36'o5",
                          "(mem[18'o200] !== 36'o11 || mem[18'o2001] !== 36'o11)")
    bench = bench.replace("if (n>5000)", "if (n>20000)")
    needle = "      // Observe all phase-1 clocks"
    assert needle in bench
    bench = bench.replace(needle, """      $display("KSMEM %0d %04o %012o %012o %h %h %b %b %b %b %b %b %b %b %012o",
        phase_count,cpu.uUSEQ.uSTACK.currADDR,cpu.vmaREG,bus.busADDRO,
        cpu.pageFLAGS,cpu.pageADDR,cpu.aprFLAGS[23],cpu.clkenEX,
        cpu.uVMA.start_cycle,cpu.uVMA.wait_cycle,cpu.uVMA.abort_cycle,
        cpu.memory_cycle,bus.busREQO,bus.busACKI,bus.busDATAO);
""" + needle)
    rtl = args.rtl.resolve()
    src = rtl / "fpga"
    cpu = src / "ks10/cpu"
    rom = rtl / "microcode/V130R1/cram4k.mcr"
    env = os.environ.copy()
    if args.verilator_root:
        env["VERILATOR_ROOT"] = str(args.verilator_root.resolve())
    tmp = Path(env.get("TMPDIR") or (Path.home() / "tmp"))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="p10perf-ks10-paged-v1.", dir=tmp) as path:
        d=Path(path)
        for kind in ("crom","drom"):
            argv=["gawk"] + (["-v","SERIALNUM=2020"] if kind=="crom" else [])
            with (d/(kind+"-v1.dat")).open("w") as stream:
                subprocess.run([*argv,"-f",str(cpu/"useq"/(kind+".awk")),str(rom)],
                               stdout=stream,check=True,env=env)
        b=d/"tb-v1.sv"
        b.write_text(bench,encoding="ascii")
        files=[src/"ks10/ks10bus.sv",*sorted(cpu.glob("*.v")),
               *sorted(cpu.glob("*.sv")),*sorted((cpu/"useq").glob("*.v")),b]
        cmd=[args.verilator,"--binary","--timing","-Wno-fatal","--top-module","tb",
             "-j","2","--Mdir",str(d/"obj-v1"),"-I"+str(cpu),"-I"+str(cpu/"useq"),
             "-DCLKFRQ=12500000",'-DCROM_DAT="'+str(d/"crom-v1.dat")+'"',
             '-DDROM_DAT="'+str(d/"drom-v1.dat")+'"',*map(str,files)]
        proc=subprocess.run(cmd,cwd=d,env=env,stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT,text=True)
        if proc.returncode:
            print(proc.stdout[-10000:])
            proc.check_returncode()
        trace=d/"trace-v1.txt"
        with trace.open("w") as out:
            proc=subprocess.run([str(d/"obj-v1/Vtb"),"+historical-speed"],
                                cwd=d,env=env,stdout=out,stderr=subprocess.STDOUT)
        if proc.returncode:
            print(trace.read_text()[-5000:])
            proc.check_returncode()
        text=trace.read_text()
        assert "FINAL HALT" in text and "result=000000000011" in text
        report=subprocess.check_output([str(args.analyzer),str(d/"crom-v1.dat"),
                                        str(trace),"--fpga-drom",str(d/"drom-v1.dat")],
                                       text=True)
        # Observe actual translated reads and the write of the intended result.
        found=set()
        write_phases=[]
        for line in text.splitlines():
            if not line.startswith("KSMEM "):
                continue
            _,clock,ui,vma,bus,flags,page,on,enable,start,wait,abort,pending,req,ack,data=line.split()
            v,b=int(vma,8),int(bus,8)
            if on=="1" and req=="1" and ack=="1":
                va=v&0o777777
                pa=b&0o17777777
                if va in (0o1000,0o1001) and not (v & (1<<27)):
                    assert pa==va+0o1000,(line,oct(pa))
                    if v&(1<<32):
                        found.add(("read",va))
                    if va==0o1001 and enable=="1" and (v & (1<<31)):
                        write_phases.append(("write" if v&(1<<30) else "test",
                                             int(ui,8), int(data,8)))
                    if v&(1<<30) and int(data,8)==0o11:
                        found.add(("write",va))
        assert found=={("read",0o1000),("read",0o1001),("write",0o1001)},found
        assert write_phases==[("test",0o41,0o11),("test",0o1404,0),
                              ("write",0o1516,0o11)],write_phases
        print("PAGED PASS translated read/write set:",sorted(found))
        print("Write-test/write-data sequence:",write_phases)
        print(report,end="")
        if args.evidence:
            args.evidence.mkdir(parents=True,exist_ok=False)
            for name in ("trace-v1.txt","crom-v1.dat","drom-v1.dat"):
                shutil.copyfile(d/name,args.evidence/name)
            (args.evidence/"profile-v1.json").write_text(report,encoding="ascii")


if __name__=="__main__":
    main()
