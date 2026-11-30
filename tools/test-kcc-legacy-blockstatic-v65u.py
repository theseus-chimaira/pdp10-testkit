#!/usr/bin/env python3
"""Check GNU expired block-static declarations without weakening conflicts."""
import os
from pathlib import Path
import re
import shlex
from concurrent.futures import ThreadPoolExecutor
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
KCC = Path(os.environ["PDP10_PREFIX"]) / "bin/kcc"
CASES = (
    ("legacy", "void call(void){static void f(void);f();}\nf(){}\n", True),
    ("repeat", "void a(void){static void f(void);f();}\nvoid b(void){static void f(void);f();}\nf(){}\n", True),
    ("extern", "void a(void){extern void f(void);f();}\nf(){}\n", False),
    ("explicit", "void a(void){static void f(void);f();}\nint f(void){return 0;}\n", False),
    ("parameter", "void a(void){static void f(int);f(1);}\nf(x) int x; {}\n", False),
    ("visible", "void f(void);\nvoid a(void){static void f(void);f();}\nf(){}\n", False),
    ("mixed", "void a(void){static void f(void);f();}\nvoid b(void){extern void f(void);f();}\nf(){}\n", False),
    ("wrong_result", "void a(void){static double f(void);f();}\nf(){}\n", False),
    ("same_block", "void a(void){static void f(void);extern void f(void);f();}\nf(){}\n", False),
)
def split_checks(work):
    source = Path(os.environ.get("KCC_SOURCE", Path.home()/"git/kcc")).resolve()
    harness = (ROOT/"misc/kcc-regression/kcc-phase-byte-identity-20261006.sh").read_text()
    fix = ROOT/"misc/kcc-regression"
    cc = os.environ.get("HOSTCC", "cc")
    phases = (("cpp","CPP"),("kparse","PARSE"),("kgen","GEN"),("kopt","OPT"))
    def build(pair):
        kind, phase = pair
        files = shlex.split(re.search("^"+kind+"_src='(.*)'$",harness,re.M)[1])
        subprocess.run([cc,"-std=c99","-funsigned-char","-O2",
                        "-DHOST_DAIMOS=1","-DHOST_UNIX=0",
                        "-DKCC_PHASE_"+phase+"=1",*files,
                        str(fix/"host-daimos-path-v1.c"),"-o",str(work/kind)],
                       cwd=source,check=True,timeout=240)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(build,phases))
    fixture = ROOT/"tests/semantic/regression/kcc-legacy-blockstatic-v65u.c"
    (work/"probe.c").write_bytes(fixture.read_bytes())
    (work/"exitword.s").write_text(".bss\n.globl __test_exit\n__test_exit:\n.block 1\n")
    for opt in ("-O","-n"):
        common=["-Pgnu99",opt,"-x=pdp6","-m=gas"]
        with (work/"probe.kpt").open("wb") as stream:
            subprocess.run([str(work/"cpp"),*common,"probe.c"],cwd=work,
                           stdout=stream,check=True,timeout=30)
        r=subprocess.run([str(work/"kparse"),*common,"-S","probe.kpt","-o","probe.kir"],
                         cwd=work,capture_output=True,text=True,timeout=30)
        assert r.returncode==0 and "legacy block static void declaration" in r.stderr,r.stderr
        subprocess.run([str(work/"kgen"),*common,"-S","probe.kir","-o","probe.kp"],
                       cwd=work,check=True,timeout=30)
        subprocess.run([str(work/"kopt"),"probe.kp","-o","probe.s"],
                       cwd=work,check=True,timeout=30)
        asm=(work/"probe.s").read_text()
        assert re.search(r"(?m)^\s*\.globl\s+target\s*$",asm) and "$target" not in asm,asm
        for cpu in ("pdp6","ka10","ki10","ks10"):
            r=subprocess.run([str(KCC.parent/"p10run"),"--machine",cpu,
                "--mode","deposit","--start","1000","--exec-mode","step",
                "--step-limit","18000000","--timeout","30","--workdir",
                str(work/(opt[1:]+"-"+cpu)),"--name","probe","--expect",
                "__test_exit=0",str(fix/"semantic-crt0.s"),str(work/"probe.s"),
                str(work/"exitword.s")],capture_output=True,text=True,timeout=45)
            assert r.returncode==0,(cpu,opt,r.stdout,r.stderr)
    print("8 actual full split-pipeline executions PASS")


def main():
    tmp = Path(os.environ.get("TMPDIR") or Path.home()/"tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    total = 0
    with tempfile.TemporaryDirectory(prefix="kcc-blockstatic-v65u.", dir=tmp) as name:
        work = Path(name)
        for cpu in ("pdp6","ka10","ki10","ks10"):
            for mode in ("gnu89","gnu99","c89","c99"):
                for opt in ("-O","-n"):
                    for case, source, compat in CASES:
                        (work/"probe.c").write_text(source)
                        r = subprocess.run([str(KCC), "-P"+mode, opt, "-x="+cpu,
                                "-m=gas", "-S", "-o","probe.s","probe.c"],
                                cwd=work,capture_output=True,text=True,timeout=30)
                        log=r.stdout+r.stderr
                        accepted=compat and mode.startswith("gnu")
                        assert (r.returncode==0)==accepted,(case,cpu,mode,opt,log)
                        if accepted:
                            assert "legacy block static void declaration" in log, log
                            asm=(work/"probe.s").read_text()
                            assert re.search(r"(?m)^\s*\.globl\s+f\s*$",asm),asm
                            assert re.search(r"(?m)^f:",asm) and "$f" not in asm,asm
                        else:
                            assert "previously declared with different type" in log,(case,log)
                        total+=1
        print("%d GNU/strict block-static controls PASS"%total,flush=True)
        split_checks(work)

if __name__=="__main__":
    main()
