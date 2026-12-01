#!/usr/bin/env python3
"""Real producer/consumer tests of constant returns, skips and AC-memory aliases."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from importlib.machinery import SourceFileLoader
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"misc/kcc-regression"
GEN=SourceFileLoader("gen_v65k",str(ROOT/"tools/test-kcc-finalizer-v65k.py")).load_module()
OPT=SourceFileLoader("opt_v65j",str(ROOT/"tools/test-kcc-finalized-block-v65j.py")).load_module()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline",action="store_true")
    args=parser.parse_args()
    source=Path(os.environ.get("KCC_SOURCE",Path.home()/"git/kcc")).resolve()
    tmp=Path(os.environ.get("TMPDIR") or Path.home()/"tmp")
    tmp.mkdir(parents=True,exist_ok=True)
    flags=[os.environ.get("HOSTCC","cc"),"-std=c99","-funsigned-char",
           "-DHOST_DAIMOS=1","-DHOST_UNIX=0","-I"+str(source)]
    p10run=Path(os.environ["PDP10_PREFIX"])/"bin/p10run"
    with tempfile.TemporaryDirectory(prefix="kcc-return-constant-both-v66g.",dir=tmp) as path:
        work=Path(path)
        gen,opt=work/"kgen",work/"kopt"
        subprocess.run(flags+["-O2","-DKCC_PHASE_OPT=1",
            *[str(source/s) for s in OPT.SOURCES],str(FIX/"host-daimos-path-v1.c"),
            "-o",str(opt)],check=True)
        gflags=flags+["-DKCC_PHASE_GEN=1","-DMAXCODE=64"]
        driver=work/"driver.o"
        subprocess.run(gflags+["-O2","-Dmain=kcc_unused_main","-c",
            str(source/"cc.c"),"-o",str(driver)],check=True)
        subprocess.run(gflags+["-O0",str(FIX/"kcc-return-constant-both-v66g.c"),
            str(FIX/"kcc-finalizer-ring-v65k.c"),str(driver),
            *[str(source/(s+".c")) for s in GEN.SOURCES],
            str(FIX/"host-daimos-path-v1.c"),"-o",str(gen)],check=True)
        cases=[]
        for case in range(16):
            for mode in (0,1):
                tag="%d-%d"%(case,mode)
                kp,asm=work/(tag+".kp"),work/(tag+".s")
                subprocess.run([str(gen),str(kp),str(case),str(mode)],check=True)
                subprocess.run([str(opt),str(kp),"-o",str(asm)],check=True)
                if mode and not args.baseline:
                    text=asm.read_text().split("probe:")[1]
                    if case < 6:
                        expected=1 if case < 2 else 2
                        assert re.search(r"(?im)^\s*TRNE\s+0*%d,"%expected,text),text
                    else:
                        expected=1 if case < 14 else 2
                        assert re.search(r"(?im)^\s*SET[ZO]B\s+0*%d,"%expected,text),text
                for cpu in ("pdp6","ka10","ki10","ks10"):
                    cases.append((case,mode,cpu,asm))
        def execute(c):
            case,mode,cpu,asm=c
            tag="%d-%d-%s"%(case,mode,cpu)
            expect=0
            r=subprocess.run([str(p10run),"--machine",cpu,"--mode","deposit",
                "--start","1000","--exec-mode","step","--step-limit","1000000",
                "--timeout","15","--workdir",str(work/("run-"+tag)),
                "--name","probe","--expect","__test_exit=%d"%expect,
                str(FIX/"semantic-crt0.s"),str(asm)],
                capture_output=True,text=True,timeout=30)
            assert r.returncode==0,(tag,r.stdout,r.stderr,asm.read_text())
            return tag
        with ThreadPoolExecutor(max_workers=4) as pool:
            for tag in pool.map(execute,cases):
                print("PASS",tag,flush=True)
        print("%d executions PASS"%len(cases))

if __name__=="__main__":
    main()
