#!/usr/bin/env python3
"""Exercise terminal comparison, corrected power-of-two lowering and mode guards."""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from kcc_assembly_checks import failures

ROOT=Path(__file__).resolve().parents[1]
KCC=Path(os.environ["PDP10_PREFIX"])/"bin/kcc"
FIX=ROOT/"tests/codegen/kcc-ported"
FIXTURES=tuple(ROOT/("tests/semantic/regression/kcc-wide-"+n+"-v66b.c")
               for n in ("power2","compare-resident","identity"))
POLICIES=("dimode-negative-power2","dimode-signed-wide-power2",
          "dimode-unsigned-wide-power2","dimode-wide-identity")


def compile_asm(work,source,cpu,opt):
    r=subprocess.run([str(KCC),"-Pgnu99","-x="+cpu,"-m=gas",opt,
                      "-S",str(source),"-o","probe.s"],cwd=work,
                     capture_output=True,text=True,timeout=30)
    assert r.returncode==0,(cpu,opt,r.stderr)
    return (work/"probe.s").read_text()


def split_checks(work):
    phase_dir=os.environ.get("KCC_PHASE_BIN")
    if phase_dir:
        phases=Path(phase_dir)
    else:
        phases=work
        source=Path(os.environ.get("KCC_SOURCE",Path.home()/"git/kcc")).resolve()
        fix=ROOT/"misc/kcc-regression"
        harness=(fix/"kcc-phase-byte-identity-20261006.sh").read_text()
        cc=os.environ.get("HOSTCC","cc")
        def build(pair):
            kind,phase=pair
            files=shlex.split(re.search("^"+kind+"_src='(.*)'$",harness,re.M)[1])
            target="kcpp" if kind=="cpp" else kind
            subprocess.run([cc,"-std=c99","-funsigned-char","-O2",
                            "-DHOST_DAIMOS=1","-DHOST_UNIX=0",
                            "-DKCC_PHASE_"+phase+"=1",*files,
                            str(fix/"host-daimos-path-v1.c"),"-o",str(work/target)],
                           cwd=source,check=True,timeout=300)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(build,(("cpp","CPP"),("kparse","PARSE"),
                                 ("kgen","GEN"),("kopt","OPT"))))
    total=0
    for fixture in FIXTURES:
        text=fixture.read_text()
        # Flatten the one source include for short native phase paths.
        text=re.sub(r'#include "../../codegen/kcc-ported/([^"]+)"',
                    lambda m:(FIX/m[1]).read_text(),text)
        (work/"probe.c").write_text(text)
        for opt in ("-O","-n"):
            flags=["-Pgnu99",opt,"-x=pdp6","-m=gas"]
            with (work/"probe.kpt").open("wb") as stream:
                subprocess.run([str(phases/"kcpp"),*flags,"probe.c"],cwd=work,
                               stdout=stream,check=True,timeout=30)
            for phase,src,dst in (("kparse","probe.kpt","probe.kir"),
                                  ("kgen","probe.kir","probe.kp")):
                subprocess.run([str(phases/phase),*flags,"-S",src,"-o",dst],
                               cwd=work,check=True,timeout=30)
            subprocess.run([str(phases/"kopt"),"probe.kp","-o","probe.s"],
                           cwd=work,check=True,timeout=30)
            for cpu in ("pdp6","ka10","ki10","ks10"):
                cmd=[str(KCC.parent/"p10run"),"--machine",cpu,"--mode","deposit",
                     "--start","1000","--exec-mode","step","--step-limit","100000000",
                     "--timeout","30","--workdir",str(work/("run"+str(total))),
                     "--name","probe","--expect","__test_exit=0",
                     str(ROOT/"support/crt0-upstream-v1.s"),str(work/"probe.s"),
                     str(KCC.parent.parent/"lib/kcc/kccrt-dimode-div.s")]
                r=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=45)
                assert r.returncode==0,(cpu,opt,r.stdout,r.stderr)
                total+=1
    print("%d actual split-pipeline executions PASS"%total)


def controls(work):
    total=0
    for cpu in ("pdp6","ka10","ki10","ks10"):
        for mode,opt in (("opt","-O"),("noopt","-n")):
            for name in POLICIES:
                check=name+"-v66b" if name=="dimode-wide-identity" else name
                asm=compile_asm(work,FIX/(name+".c"),cpu,opt)
                assert not failures(check,asm,optname=mode),failures(check,asm,optname=mode)
                assert failures(check,asm), "missing mode accepted"
                if mode=="noopt":
                    mutations=[
                        re.sub(r"(?m)^(\s*SKIPGE\s+)([0-7]+)$",r"\g<1>0",asm,count=1),
                        re.sub(r"(?m)^%DIDIV[0-9]+L:","%BROKEN:",asm,count=1),
                    ]
                    bodyname="um35" if name=="dimode-wide-identity" else (
                        "m1" if name=="dimode-negative-power2" else "m35")
                    start=asm.index(bodyname+":")
                    tail=re.sub(r"(?m)^(%DIDIV[0-9]+NS:)",r"\tIORI\t2,1\n\1",asm[start:],count=1)
                    mutations.append(asm[:start]+tail)
                else:
                    mutations=[asm.replace("push\t17,016","push\t17,1",1)]
                    if name=="dimode-unsigned-wide-power2":
                        mutations.extend((asm.replace("MOVE\t2,1","MOVE\t2,3",1),
                                          asm.replace("TLZE\t2,400000","TLZE\t2,200000",1),
                                          asm.replace("LSH\t2,-43","LSH\t2,-42",1)))
                    elif name=="dimode-wide-identity":
                        mutations.extend((asm.replace("ASHC\t1,-43","ASHC\t1,-42",1),
                                          asm.replace("LSH\t3,-43","LSH\t3,-42",1),
                                          asm.replace("TLZE\t2,400000\n\t MOVEI\t1,1","TLZE\t2,400000\n\t MOVEI\t1,0",1)))
                    else:
                        shift="1" if name=="dimode-negative-power2" else "43"
                        mutations.extend((asm.replace("ASHC\t1,-"+shift+"\n","ASHC\t1,-2\n",1),
                                          re.sub(r"(?m)^\s*ADD\s+2,\[[0-7]+\]","\tADD\t2,[0]",asm,count=1),
                                          asm.replace("MOVN\t1,1","MOVE\t1,1",1)))
                for bad in mutations:
                    assert bad!=asm,(cpu,mode,name)
                    assert failures(check,bad,optname=mode),(cpu,mode,name,bad)
                    total+=1
    print("32 actual assembly positives; %d rejected mutations; 32 missing-mode rejects PASS"%total,flush=True)


def main():
    tmp=Path(os.environ.get("TMPDIR") or Path.home()/"tmp")
    tmp.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kcc-terminal-v66b.",dir=tmp) as path:
        work=Path(path)
        controls(work)
        split_checks(work)

if __name__=="__main__":
    main()
