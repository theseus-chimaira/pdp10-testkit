#!/usr/bin/env python3
"""Check the real three-MUL expansion and its independent vector oracle."""
import os
from pathlib import Path
import re
import shlex
from concurrent.futures import ThreadPoolExecutor
import subprocess
import tempfile

from kcc_assembly_checks import failures, instruction, _functions

ROOT = Path(__file__).resolve().parents[1]
KCC = Path(os.environ["PDP10_PREFIX"])/"bin/kcc"
CHECK = "dimode-mul-ac-operands-v65z"
SOURCE = ROOT/"tests/codegen/kcc-ported/dimode-mul-ac-operands.c"
VECTORS = ROOT/"tests/semantic/regression/kcc-wide-mul-result-pair-v65z.c"


def split_checks(work):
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
            target = "kcpp" if kind=="cpp" else kind
            subprocess.run([cc,"-std=c99","-funsigned-char","-O2",
                            "-DHOST_DAIMOS=1","-DHOST_UNIX=0",
                            "-DKCC_PHASE_"+phase+"=1",*files,
                            str(fix/"host-daimos-path-v1.c"),"-o",str(work/target)],
                           cwd=source,check=True,timeout=300)
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(build,(("cpp","CPP"),("kparse","PARSE"),
                                 ("kgen","GEN"),("kopt","OPT"))))
    total=0
    # Flatten the one source include so short native phase paths work.
    vector_source=VECTORS.read_text().replace(
        '#include "../../codegen/kcc-ported/dimode-mul-ac-operands.c"',
        SOURCE.read_text())
    pressure=(ROOT/"tests/semantic/regression/kcc-wide-mul-pressure-v59i.c").read_text()
    for fixture in (vector_source,pressure):
        (work/"probe.c").write_text(fixture)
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
            if fixture==vector_source:
                asm=(work/"probe.s").read_text()
                assert not failures(CHECK,asm),failures(CHECK,asm)
            for cpu in ("pdp6","ka10","ki10","ks10"):
                cmd=[str(KCC.parent/"p10run"),"--machine",cpu,"--mode","deposit",
                     "--start","1000","--exec-mode","step","--step-limit","18000000",
                     "--timeout","30","--workdir",str(work/("run"+str(total))),
                     "--name","probe","--expect","__test_exit=0",
                     str(ROOT/"support/crt0-upstream-v1.s"),str(work/"probe.s")]
                r=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=45)
                assert r.returncode==0,(cpu,opt,r.stdout,r.stderr)
                total+=1
    print("%d actual split-pipeline executions PASS"%total)


def main():
    rows = re.findall(r"(?m)^\s*\{(0[0-7]+UL(?:, 0[0-7]+UL){5})\},", VECTORS.read_text())
    assert len(rows)==76,len(rows)
    for row in rows:
        a,b,c,d,e,f = (int(x[:-2],8) for x in row.split(", "))
        assert (((a<<35)|b)*((c<<35)|d)) % (1<<71) == ((e<<35)|f)
    tmp=Path(os.environ.get("TMPDIR") or Path.home()/"tmp")
    tmp.mkdir(parents=True,exist_ok=True)
    total=0
    with tempfile.TemporaryDirectory(prefix="kcc-mul-v65z.",dir=tmp) as path:
        work=Path(path)
        for cpu in ("pdp6","ka10","ki10","ks10"):
            for opt in ("-O","-n"):
                r=subprocess.run([str(KCC),"-Pgnu99","-x="+cpu,"-m=gas",opt,
                                  "-S",str(SOURCE),"-o","probe.s"],cwd=work,
                                 capture_output=True,text=True,timeout=30)
                assert r.returncode==0,(cpu,opt,r.stderr)
                asm=(work/"probe.s").read_text()
                assert not failures(CHECK,asm),failures(CHECK,asm)
                body=_functions(asm.splitlines())["smul"]
                mul=[i for i,line in enumerate(body) if instruction(line)[0]=="MUL"]
                assert len(mul)==3
                for index,replacement in (
                    (mul[0],body[mul[0]].replace("MUL","IMUL")),
                    (mul[0]-1,"\tMOVE\t5,0"),
                    (mul[0]+2,"\tTRNE\t0,1"),
                    (mul[1]+4,"\tADD\t0,0"),
                    (mul[2],body[mul[1]]),
                    (mul[2]+1,"\tADD\t0,0"),
                    (mul[0],"\tPUSH\t17,1\n"+body[mul[0]]),
                    (mul[0],"\tADJSP\t17,1\n"+body[mul[0]])):
                    # Change only the first function, not the companion.
                    lines=asm.splitlines()
                    start=lines.index("smul:")+1
                    assert lines[start+index]==body[index]
                    lines[start+index]=replacement
                    bad="\n".join(lines)
                    assert failures(CHECK,bad),(cpu,opt,index,replacement)
                    total+=1
        print("76 independent product vectors; 8 real assembly positives; %d rejected mutations PASS"%total,flush=True)
        split_checks(work)

if __name__=="__main__":
    main()
