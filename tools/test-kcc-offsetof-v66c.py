#!/usr/bin/env python3
"""Check real KCC offsetof diagnostics and execution in the split compiler."""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
PREFIX = Path(os.environ["PDP10_PREFIX"])
KCC = PREFIX/"bin/kcc"
INCLUDE = PREFIX/"lib/kcc/include"
FIXTURES = tuple(ROOT/("tests/semantic/regression/"+name+".c") for name in
                 ("kcc-offset-designator-v66c", "kcc-runtime-991014-1-v66c"))
CASES = (
    ("struct s { int a:3; };", "struct s,a", "Cannot use bitfield member"),
    ("struct s { int a; };", "struct s,missing", "Unknown member"),
    ("struct s;", "struct s,a", "Complete structure or union expected"),
    ("struct s { int a; };", "struct s,a[0]", "Array member expected"),
    ("struct s { int a[2]; };", "struct s,a[-1]", "Negative array index"),
    ("struct s { int a[2]; };", "struct s,a[2]", "Array index outside"),
    ("struct s { int a[2]; }; int i;", "struct s,a[i]", "Constant integer array index"),
    ("struct s { int a[2]; };", "struct s,a[68719476736ULL]", "Array index exceeds size_t"),
    ("struct s { unsigned pad:3; char a; } __attribute__((packed));",
     "struct s,a", "Member is not on a C-byte boundary"),
)

def diagnostics(work):
    count=0
    for cpu in ("pdp6","ka10","ki10","ks10"):
        for opt in ("-O","-n"):
            for decl,member,expected in CASES:
                (work/"bad.c").write_text("#include <stddef.h>\n"+decl+
                    "\nunsigned probe(void) { return offsetof("+member+"); }\n")
                cmd=[str(KCC),"-Pgnu99","-x="+cpu,"-m=gas",opt,
                     "-I"+str(INCLUDE),"-S","bad.c","-o","bad.s"]
                r=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=30)
                log=r.stdout+r.stderr
                assert r.returncode>0 and expected in log,(cpu,opt,member,r.returncode,log)
                assert not re.search(r"internal error|segmentation fault",log,re.I),log
                count+=1
    print("%d invalid offsetof designators rejected with expected diagnostics PASS"%count,flush=True)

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
    # Keep paths short for the production native-compatible phases.
    (work/"stddef.h").write_bytes((INCLUDE/"stddef.h").read_bytes())
    (work/"limits.h").write_bytes((INCLUDE/"limits.h").read_bytes())
    total=0
    for fixture in FIXTURES:
        (work/"probe.c").write_bytes(fixture.read_bytes())
        for opt in ("-O","-n"):
            flags=["-Pgnu99",opt,"-x=pdp6","-m=gas"]
            with (work/"probe.kpt").open("wb") as stream:
                subprocess.run([str(phases/"kcpp"),*flags,"-I./","probe.c"],cwd=work,
                               stdout=stream,check=True,timeout=30)
            for phase,src,dst in (("kparse","probe.kpt","probe.kir"),
                                  ("kgen","probe.kir","probe.kp")):
                subprocess.run([str(phases/phase),*flags,"-S",src,"-o",dst],
                               cwd=work,check=True,timeout=30)
            subprocess.run([str(phases/"kopt"),"probe.kp","-o","probe.s"],
                           cwd=work,check=True,timeout=30)
            for cpu in ("pdp6","ka10","ki10","ks10"):
                cmd=[str(PREFIX/"bin/p10run"),"--machine",cpu,"--mode","deposit",
                     "--start","1000","--exec-mode","step","--step-limit","100000000",
                     "--timeout","30","--workdir",str(work/("run"+str(total))),
                     "--name","probe","--expect","__test_exit=0",
                     str(ROOT/"support/crt0-upstream-v1.s"),str(work/"probe.s"),
                     str(ROOT/"support/abort-v1.s")]
                r=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=45)
                assert r.returncode==0,(cpu,opt,r.stdout,r.stderr)
                total+=1
    print("%d actual split-pipeline executions PASS"%total)

def main():
    tmp=Path(os.environ.get("TMPDIR") or Path.home()/"tmp")
    tmp.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="kcc-offset-v66c.",dir=tmp) as path:
        work=Path(path)
        diagnostics(work)
        split_checks(work)

if __name__=="__main__":
    main()
