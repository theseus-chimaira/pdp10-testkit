#!/usr/bin/env python3
"""Real call-edge assembly, value-flow mutations, and fallback controls."""
import os
from pathlib import Path
import re
import shlex
from concurrent.futures import ThreadPoolExecutor
import subprocess
import tempfile

from kcc_assembly_checks import failures, _functions

ROOT = Path(__file__).resolve().parents[1]
KCC = Path(os.environ["PDP10_PREFIX"])/"bin/kcc"
CHECK = "indirect-preserved-target-v65y"

def compile_asm(work, source, cpu, opt):
    r = subprocess.run([str(KCC),"-Pgnu99","-x="+cpu,"-m=gas",opt,
                        "-S",str(source),"-o","probe.s"],cwd=work,
                       capture_output=True,text=True,timeout=30)
    assert r.returncode==0,(source,cpu,opt,r.stdout,r.stderr)
    return (work/"probe.s").read_text()

def split_checks(work):
    # Compile the actual producer and consumer, not a surrogate model.
    # An explicitly supplied matched phase build can be reused by the
    # standard phase gate; otherwise build the same production sources.
    phase_dir = os.environ.get("KCC_PHASE_BIN")
    if phase_dir:
        phases = Path(phase_dir)
    else:
        phases = work
        source = Path(os.environ.get("KCC_SOURCE",Path.home()/"git/kcc")).resolve()
        fix = ROOT/"misc/kcc-regression"
        harness = (fix/"kcc-phase-byte-identity-20261006.sh").read_text()
        cc = os.environ.get("HOSTCC","cc")
        def build(pair):
            kind, phase = pair
            files = shlex.split(re.search("^"+kind+"_src='(.*)'$",harness,re.M)[1])
            subprocess.run([cc,"-std=c99","-funsigned-char","-O2",
                            "-DHOST_DAIMOS=1","-DHOST_UNIX=0",
                            "-DKCC_PHASE_"+phase+"=1",*files,
                            str(fix/"host-daimos-path-v1.c"),"-o",str(work/kind)],
                           cwd=source,check=True,timeout=300)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(build,(("cpp","CPP"),("kparse","PARSE"),
                                 ("kgen","GEN"),("kopt","OPT"))))
        (work/"cpp").rename(work/"kcpp")
    total=0
    for fixture in (ROOT/"tests/codegen/kcc-ported/indirect-call-byteptr.c",
                    ROOT/"tests/semantic/regression/kcc-indirect-target-v65y.c"):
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
            if fixture.name=="indirect-call-byteptr.c":
                asm=(work/"probe.s").read_text()
                assert not failures(CHECK,asm),failures(CHECK,asm)
            for cpu in ("pdp6","ka10","ki10","ks10"):
                cmd=[str(KCC.parent/"p10run"),"--machine",cpu,"--mode","deposit",
                     "--start","1000","--exec-mode","step","--step-limit","18000000",
                     "--timeout","30","--workdir",str(work/(fixture.stem[:9]+str(total))),
                     "--name","probe","--expect","__test_exit=0",
                     str(ROOT/"support/crt0-upstream-v1.s"),str(work/"probe.s")]
                r=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=45)
                assert r.returncode==0,(cpu,opt,r.stdout,r.stderr)
                total+=1
    print("%d actual split-pipeline executions PASS"%total)


def main():
    tmp=Path(os.environ.get("TMPDIR") or Path.home()/"tmp")
    tmp.mkdir(parents=True,exist_ok=True)
    total=0
    with tempfile.TemporaryDirectory(prefix="kcc-indirect-v65y.",dir=tmp) as name:
        work=Path(name)
        for opt in ("-O","-n"):
            for cpu in ("pdp6","ka10","ki10","ks10"):
                asm=compile_asm(work,ROOT/"tests/codegen/kcc-ported/indirect-call-byteptr.c",cpu,opt)
                assert not failures(CHECK,asm),failures(CHECK,asm)
                for old,new in (("move\t10,1","move\t10,2"),
                                ("move\t1,011","move\t1,012"),
                                ("move\t1,011","push\t17,1\n\tmove\t1,011"),
                                ("push\t17,010","move\t0,010"),
                                ("$callit:","$unrelated:")):
                    assert old in asm,old
                    bad=asm.replace(old,new,1) if old=="$callit:" else (
                        asm[:asm.index("$callit:")]+asm[asm.index("$callit:"):].replace(old,new,1))
                    assert failures(CHECK,bad),(cpu,opt,old)
                    total+=1
                # A nonvolatile preserved target stays reserved even
                # through scratch-using byte pointer arithmetic.
                # Other designators must still use the original stack
                # snapshot. The companion executes all these calls.
                asm=compile_asm(work,ROOT/"tests/semantic/regression/kcc-indirect-target-v65y.c",cpu,opt)
                bodies=_functions(asm.splitlines())
                for name in ("pure_call","nested_call","volatile_call","complex_call"):
                    body="\n".join(bodies["$"+name])
                    if name=="pure_call":
                        assert re.search(r"(?im)^\s*pushj\s+17,0\(1[0-6]\)",body),body
                    else:
                        assert re.search(r"(?im)^\s*move\s+16,-?0?[0-7]+\(17\)\s*\n\s*pushj\s+17,0\(16\)",body),body
        print("8 real call-edge positives, %d rejected mutations, 32 companion shape checks PASS"%total,flush=True)
        split_checks(work)

if __name__=="__main__":
    main()
