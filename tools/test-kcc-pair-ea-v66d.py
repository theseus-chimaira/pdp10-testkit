#!/usr/bin/env python3
"""Real KOPT PCODE replay and independent simulator checks of pair EA aliases."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT/"misc/kcc-regression"
SOURCES = "cckopt.c cckpread.c ccout.c ccoututil.c ccdata.c ccerr.c ccasmb.c".split()

def run_one(work, writer, optbin, p10run, case, optimized, cpu, number, baseline):
    tag="%d-%d-%s"%(case,optimized,cpu)
    kp,asm=work/(tag+".kp"),work/(tag+".s")
    subprocess.run([str(writer),str(kp),str(number),str(optimized),str(case)],check=True)
    subprocess.run([str(optbin),str(kp),"-o",str(asm)],check=True)
    body=asm.read_text()
    native=number>=3
    if optimized and native:
        combined=bool(re.search(r"(?im)^\s*dmove[m]?\s+",body))
        assert combined==(case in (3,4,5) or (baseline and case in (0,1,2,7))),(tag,body)
    head=".globl main\nmain:\nMOVEI 1,11\nMOVEI 2,22\nMOVEI 3,33\nMOVEI 4,44\n"
    head+="MOVEI 6,66\nMOVEI 7,77\n"
    if case<=2:
        head+="MOVEI 5,%o\n"%(1 if case==0 else 3)
    elif case in (3,7):
        head+="MOVEI 5,3000\nMOVEI 6,66\nMOVEM 6,3000\nMOVEI 7,77\nMOVEM 7,3001\n"
    elif case==4:
        # Keep the actual return PC intact. The tested slots are two
        # pushed words above it; clean them before returning.
        head+="PUSH 17,6\nPUSH 17,7\n"
    elif case==6:
        # MOVE 2,0(2) changes the address used by the second MOVE.
        head+="MOVEI 2,3000\nMOVEI 6,3010\nMOVEM 6,3000\nMOVEI 7,77\nMOVEM 7,3011\n"
    if case==0: checks=((2,0o11),(3,0o11))
    elif case==1: checks=((2,0o44),(3,0o44))
    elif case==2: checks=((3,0o22),(4,0o22))
    elif case==6: checks=((2,0o3010),(3,0o77))
    else: checks=((2,0o66),(3,0o77))
    tail="SUB 17,[2,,2]\n" if case==4 else ""
    for reg,val in checks:
        tail+="CAIE %o,%o\n JRST failed\n"%(reg,val)
    tail+="SETZ 1,\nPOPJ 17,\nfailed:\nMOVEI 1,1\nPOPJ 17,\n"
    asm.write_text(head+body+tail)
    expected=1 if baseline and native and optimized and case<=2 else 0
    result=subprocess.run([str(p10run),"--machine",cpu,"--mode","deposit",
        "--start","1000","--exec-mode","step","--step-limit","1000000",
        "--timeout","30","--workdir",str(work/("run-"+tag)),"--name","probe",
        "--expect","__test_exit=%d"%expected,str(ROOT/"support/crt0-upstream-v1.s"),
        str(asm)],capture_output=True,text=True,timeout=45)
    assert result.returncode==0,(tag,result.stdout,result.stderr,body)
    return tag

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline",action="store_true")
    args=parser.parse_args()
    source=Path(os.environ.get("KCC_SOURCE",Path.home()/"git/kcc")).resolve()
    tmp=Path(os.environ.get("TMPDIR") or Path.home()/"tmp")
    tmp.mkdir(parents=True,exist_ok=True)
    flags=[os.environ.get("HOSTCC","cc"),"-std=c99","-O2","-funsigned-char",
           "-DHOST_DAIMOS=1","-DHOST_UNIX=0","-I"+str(source)]
    p10run=Path(os.environ["PDP10_PREFIX"])/"bin/p10run"
    with tempfile.TemporaryDirectory(prefix="kcc-pair-ea-v66d.",dir=tmp) as path:
        work=Path(path)
        writer,optbin=work/"writer",work/"kopt"
        subprocess.run(flags+[str(FIX/"kcc-pair-ea-v66d.c"),str(source/"cckpwrite.c"),"-o",str(writer)],check=True)
        subprocess.run(flags+["-DKCC_PHASE_OPT=1",*[str(source/s) for s in SOURCES],
                              str(FIX/"host-daimos-path-v1.c"),"-o",str(optbin)],check=True)
        cases=[(case,optimized,cpu,n,args.baseline)
               for n,cpu in enumerate(("pdp6","ka10","ki10","ks10"),1)
               for case in range(8) for optimized in (0,1)]
        with ThreadPoolExecutor(max_workers=4) as pool:
            for tag in pool.map(lambda x:run_one(work,writer,optbin,p10run,*x),cases):
                print("PASS",tag,flush=True)
        print("%d executions PASS%s"%(len(cases)," (6 baseline wrong-result controls)" if args.baseline else ""))

if __name__=="__main__":
    main()
