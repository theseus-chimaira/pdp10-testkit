#!/usr/bin/env python3
"""Locate the first failed historical assertion without changing its predicate.

The original sources remain frozen. Diagnostic copies change only
the failure action (exit with source line) and record device value.
The successful target ports have their own matrix rows.
"""
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
PREFIX=Path(os.environ["PDP10_PREFIX"])
ORIGINALS=(
    ("tests/todo/generic/bf64-1.c",36),
    ("tests/todo/generic/991118-1.c",68),
    ("tests/todo/generic/bf-sign-2.c",57),
    ("tests/todo/generic/991014-1.c",46),
    ("tests/todo/generic/980526-2.c",21),
    ("tests/semantic/upstream/extensions/eeprof-1.c",22),
)

def main():
    tmp=Path(os.environ.get("TMPDIR") or Path.home()/"tmp")
    tmp.mkdir(parents=True,exist_ok=True)
    total=0
    with tempfile.TemporaryDirectory(prefix="kcc-triage-v66c.",dir=tmp) as path:
        work=Path(path)
        for source,line in ORIGINALS:
            text=(ROOT/source).read_text()
            if source.endswith("eeprof-1.c"):
                assert text.count("abort ();")==1
                text=text.replace("abort ();","exit (__LINE__);")
            else:
                text="\n".join(re.sub(r"\babort\s*\(\s*\)",
                                     "exit (%d)"%i,s)
                               for i,s in enumerate(text.splitlines(),1))+"\n"
            extras=[]
            if source.endswith("980526-2.c"):
                text="volatile unsigned int observed_dev;\n"+text
                old="if (dev==0x15800078)"
                assert text.count(old)==1
                text=text.replace(old,"observed_dev=dev;\n\t"+old)
                extras=["--expect","observed_dev=%o"%0xd15800078]
            (work/"probe.c").write_text(text)
            for opt in ("-O","-n"):
                r=subprocess.run([str(PREFIX/"bin/kcc"),"-Pgnu99","-x=pdp6",
                                  "-m=gas",opt,"-S","probe.c","-o","probe.s"],
                                 cwd=work,capture_output=True,text=True,timeout=30)
                assert r.returncode==0,(source,opt,r.stderr)
                if source.endswith("eeprof-1.c"):
                    asm=(work/"probe.s").read_text()
                    assert not re.search(r"(?im)^\s*pushj\s+17,__(?:cpfn|cpfx|cyg_profile_func_enter|cyg_profile_func_exit)",asm)
                cmd=[str(PREFIX/"bin/p10run"),"--machine","pdp6","--mode","deposit",
                     "--start","1000","--exec-mode","step","--step-limit","100000000",
                     "--timeout","30","--workdir",str(work/("run"+str(total))),
                     "--name","probe","--expect","__test_exit=%o"%line,*extras,
                     str(ROOT/"support/crt0-upstream-v1.s"),
                     str(work/"probe.s"),str(ROOT/"support/exit-v1.s")]
                r=subprocess.run(cmd,cwd=work,capture_output=True,text=True,timeout=45)
                assert r.returncode==0,(source,opt,r.stdout,r.stderr)
                print(source,opt,"first failing source line",line,flush=True)
                total+=1
    print("%d historical first-failure probes PASS"%total)

if __name__=="__main__":
    main()
