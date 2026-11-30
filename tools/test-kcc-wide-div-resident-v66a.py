#!/usr/bin/env python3
"""Verify resident divider shapes, independent arithmetic and helper fallback."""
import os
from pathlib import Path
import re
import shlex
from concurrent.futures import ThreadPoolExecutor
import subprocess
import tempfile
from kcc_assembly_checks import failures, instruction, _functions

ROOT=Path(__file__).resolve().parents[1]
KCC=Path(os.environ["PDP10_PREFIX"])/"bin/kcc"
CHECK="dimode-div-register-fast"
FIX=ROOT/"tests/codegen/kcc-ported"
VECTOR=ROOT/"tests/semantic/regression/kcc-wide-div-resident-v66a.c"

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
    for fixture in (VECTOR,ROOT/"tests/semantic/regression/kcc-wide-div-pressure-v59h.c"):
        (work/"probe.c").write_bytes(fixture.read_bytes())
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
            if fixture==VECTOR:
                asm=(work/"probe.s").read_text()
                # The vector fixture has the four simple dividers but
                # not the named pressure function of the codegen fixture.
                assert not failures("dimode-div-one-scratch",asm),failures("dimode-div-one-scratch",asm)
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


def main():
    rows=re.findall(r"(?m)^\s*\{(0[0-7]+UL(?:, 0[0-7]+UL){11})\},",VECTOR.read_text())
    assert len(rows)==60
    mask=(1<<71)-1
    def signed(x):
        return x if x<1<<70 else x-(1<<71)
    for row in rows:
        words=[int(x[:-2],8) for x in row.split(", ")]
        a,b,q,r,sq,sr=[(words[i]<<35)|words[i+1] for i in range(0,12,2)]
        assert (q,r)==divmod(a,b)
        x,y=signed(a),signed(b)
        quot=abs(x)//abs(y)*(-1 if (x<0)!=(y<0) else 1)
        assert (sq,sr)==(quot&mask,(x-quot*y)&mask)
    tmp=Path(os.environ.get("TMPDIR") or Path.home()/"tmp")
    tmp.mkdir(parents=True,exist_ok=True)
    total=0
    with tempfile.TemporaryDirectory(prefix="kcc-divider-v66a.",dir=tmp) as path:
        work=Path(path)
        for cpu in ("pdp6","ka10","ki10","ks10"):
            for opt in ("-O","-n"):
                asm=compile_asm(work,FIX/"dimode-div-register-fast.c",cpu,opt)
                assert not failures(CHECK,asm),failures(CHECK,asm)
                assert not failures("dimode-div-one-scratch",asm),failures("dimode-div-one-scratch",asm)
                start=asm.index("sq:")
                stop=asm.index("sr:")
                body=asm[start:stop]
                mutations=(
                    body.replace("push\t17,010","push\t17,1",1),
                    body.replace("push\t17,010\n","",1).replace("pop\t17,010\n","",1),
                    body.replace("pop\t17,011","pop\t17,012",1),
                    body.replace("SKIPGE\t2","SKIPGE\t1",1),
                    body.replace(" IORI\t1,1"," IORI\t2,1",1),
                    body.replace("IORI\t2,1","IORI\t3,1",1),
                    body.replace("MOVE\t10,05","MOVE\t11,05",1),
                    body.replace("TLZ\t2,0400000","MOVE\t2,-1(17)",1),
                )
                for bad in mutations:
                    assert bad!=body,(cpu,opt,bad)
                    assert failures(CHECK,asm[:start]+bad+asm[stop:]),(cpu,opt,bad)
                    total+=1
                asm=compile_asm(work,FIX/"dimode-mod-no-quotient.c",cpu,opt)
                assert not failures("dimode-mod-no-quotient",asm),failures("dimode-mod-no-quotient",asm)
                bad=re.sub(r"(?m)^(%DIDIV[0-9]+NS:)",r"\tIORI\t2,1\n\1",asm,count=1)
                assert failures("dimode-mod-no-quotient",bad)
                total+=1
                asm=compile_asm(work,FIX/"dimode-div-single-sign.c",cpu,opt)
                assert not failures("dimode-div-single-sign-v66a",asm)
                bad=re.sub(r"(?m)^\s*XOR\s+[^\n]+","",asm,count=1)
                assert failures("dimode-div-single-sign-v66a",bad)
                total+=1
                asm=compile_asm(work,VECTOR,cpu,opt)
                bodies=_functions(asm.splitlines())
                for name in ("twice","repeated"):
                    body="\n".join(bodies[name])
                    assert len(re.findall(r"(?im)^\s*pushj\s+17,__kcc_udivdi3$",body))==2,(name,body)
                    assert re.search(r"(?im)^\s*pop\s+17,0*6$",body),(name,body)
                assert not failures(CHECK,compile_asm(work,FIX/"dimode-div-register-fast.c",cpu,opt))
        print("60 independent vectors, 24 real assembly positives, %d rejected mutations, 16 helper fallback checks PASS"%total,flush=True)
        split_checks(work)

if __name__=="__main__":
    main()
