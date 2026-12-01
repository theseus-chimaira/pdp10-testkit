#!/usr/bin/env python3
"""Check optional KCC math archive extraction with genuine DOBJ linkage."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = Path(os.environ["PDP10_PREFIX"])
BIN = PREFIX / "bin"
LIB = PREFIX / "lib/kcc"
ARCHIVE = LIB / "freestanding/libp10math-v1.a"


def run(work, *args):
    r = subprocess.run([str(a) for a in args], cwd=work, capture_output=True,
                       text=True, timeout=30)
    assert r.returncode == 0, (args, r.stdout, r.stderr)
    return r.stdout


def main():
    tmp = Path(os.environ.get("TMPDIR") or Path.home()/"tmp")
    tmp.mkdir(parents=True, exist_ok=True)
    cases = (
        ("floor", "volatile double x=1.5; int main(void){return floor(x)!=1.0;}", {"floor"}),
        ("pow", "volatile double x=2.0; int main(void){return pow(x,3.0)!=8.0;}", {"pow","errno"}),
        ("errno", "int main(void){errno=17; return errno!=17;}", {"errno"}),
        ("provided-errno", "int errno; volatile double x=2.0; int main(void){return pow(x,3.0)!=8.0;}", {"pow","errno"}),
    )
    with tempfile.TemporaryDirectory(prefix="kcc-math-archive-v65w.", dir=tmp) as path:
        work = Path(path)
        # Software D-format arithmetic is provided independently of libm.
        # Build real objects from the installed compiler's runtime.
        sources = [ROOT/"support/crt0-upstream-v1.s"]
        sources += [LIB/("kccrt-df"+op+"-v62a.s")
                    for op in ("add","mul","div","core")]
        objects = []
        for source in sources:
            obj = work/(source.stem+".dobj")
            run(work, BIN/"das","-F","-C","-O",obj,source)
            objects.append(obj)
        for tag,body,expected in cases:
            (work/"unit.c").write_text("#include <math.h>\n#include <errno.h>\n"+body+"\n")
            for opt in ("-O","-n"):
                run(work,BIN/"kcc","-Pc99",opt,"-x=pdp6","-m=gas",
                    "-I"+str(LIB/"include"),"-S","unit.c","-o","unit.s")
                run(work,BIN/"das","-F","-C","-O","unit.dobj","unit.s")
                # Include optional conversion archives, not their entire
                # members, so floor and errno do not drag in pow helpers.
                run(work,BIN/"dlink","-b","01000","-o","out.dxr","-M","out.map",
                    objects[0],"unit.dobj",ARCHIVE,*objects[1:],
                    LIB/"freestanding/libp10fp36-signed-df-pdp6-v1.a",
                    LIB/"freestanding/libp10fp36-pdp6-v1.a")
                mapping=(work/"out.map").read_text()
                for sym in ("floor","pow","errno"):
                    count=len(re.findall(r"^"+sym+r"\s+[0-7]+\s*$",mapping,re.M))
                    assert count==int(sym in expected),(tag,opt,sym,count)
                if "pow" not in expected:
                    assert "__kcc_fixdfsi" not in mapping, mapping
                run(work,BIN/"dxrcheck","out.dxr")
    print("8/8 KCC math archive extraction checks PASS")

if __name__=="__main__":
    main()
