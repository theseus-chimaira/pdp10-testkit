#!/usr/bin/env python3
"""Execute the actual front-end integer FP routines as PDP-6 guest code."""
import importlib.util
import os
import pathlib
import random
import subprocess
import tempfile
from fractions import Fraction

ROOT=pathlib.Path(__file__).resolve().parents[2]
PREFIX=pathlib.Path(os.environ["PDP10_PREFIX"])
KCC=pathlib.Path(os.environ.get("KCC_SOURCE",str(pathlib.Path.home()/"git/kcc")))
spec=importlib.util.spec_from_file_location("oracle",pathlib.Path(__file__).with_name("test-kcc-exact-fp-v62c.py"))
oracle=importlib.util.module_from_spec(spec)
spec.loader.exec_module(oracle)

def cases():
    rng=random.Random(62003)
    edge=[Fraction(0),Fraction(1),Fraction(1)+Fraction(2)**-61,
          Fraction(1)-Fraction(2)**-62,Fraction(2)**-62,
          Fraction(2)**-100,Fraction(-1),-Fraction(1)-Fraction(2)**-61]
    pairs=[(a,b) for a in edge for b in edge]
    for _ in range(60):
        pairs.append(tuple(Fraction(rng.randrange(1<<61,1<<62),1<<62)*
            Fraction(2)**rng.randrange(-30,31)*rng.choice((-1,1))
            for i in range(2)))
    pairs.extend((a,b) for a,b in (
        (Fraction(2)**-129,Fraction(1)),
        (Fraction(2)**-128,Fraction(1,2)),
        (Fraction(2)**-129,Fraction(2)**-129),
        (Fraction(2)**-128,Fraction(2)**-129),
        (Fraction(2)**-129,Fraction(2)),
        (-Fraction(2)**-129,Fraction(1))))
    for a,b in pairs:
        for single in (0,1):
            bits=27 if single else 62
            x=oracle.from_image(oracle.image(a,bits))
            y=oracle.from_image(oracle.image(b,bits))
            for op,v in (("Q_PLUS",x+y),("Q_MINUS",x-y),("Q_MPLY",x*y),
                         ("Q_DIV",x/y if y else None)):
                if v is None: continue
                mode=1 if single else 0
                expected=oracle.image(v,bits,"positive" if single else "even")
                if expected is None: continue
                words=[oracle.image(z,bits) for z in (x,y)]
                words.append(expected)
                yield op,single,mode,tuple(w for image in words for w in
                     (image if len(image)==2 else image+(0,)))

def main():
    source=(KCC/"cceval.c").read_text()
    marker="/* Canonical target floating images."
    assert source.count(marker)==1
    core=source[source.index(marker):]
    rows=list(cases())
    tmp=pathlib.Path(os.environ.get("TMPDIR",str(pathlib.Path.home()/"tmp")))
    tmp.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="native-fp-core-v62c.",dir=tmp) as path:
        d=pathlib.Path(path)
        # Reuse the production implementation without copying or translating
        # its arithmetic. The only test-only code is the input/output driver.
        c=['#include "cc.h"','volatile unsigned fail_id;',
           'void error(char *s, ...) { (void)s; fail_id=0777777; }',core,
           'struct testcase { int op,single,mode; INT a[2],b[2],want[2]; };',
           'static const struct testcase tests[]={']
        for op,single,mode,w in rows:
            c.append("{%s,%d,%d,{%s},{%s},{%s}},"%(op,single,mode,
              ",".join("0%012oUL"%v for v in w[:2]),
              ",".join("0%012oUL"%v for v in w[2:4]),
              ",".join("0%012oUL"%v for v in w[4:])))
        c += ['};','int main(void) { unsigned i; INT w[2];',
              'for(i=0;i<sizeof(tests)/sizeof(tests[0]);++i) {',
              'const struct testcase *t=&tests[i]; fail_id=i+1;',
              'w[0]=t->a[0]; w[1]=t->a[1];',
              'fp_bin_v62c(w,t->b,t->op,t->single,t->mode);',
              'if(w[0]!=t->want[0] || w[1]!=t->want[1] || fail_id==0777777) return 1;',
              '} fail_id=0; return 0; }']
        src=d/"guest.c"; src.write_text("\n".join(c)+"\n",encoding="ascii")
        for opt in ("-O","-n"):
            asm=d/("guest"+opt+".s")
            subprocess.run([str(PREFIX/"bin/kcc"),"-Pgnu99","-S","-v=nostats",
                "-x=pdp6","-m=gas",opt,"-DHOST_DAIMOS=1","-DHOST_UNIX=0",
                "-I"+str(KCC),"-I"+str(KCC/"self/include")+"/",
                "-H"+str(KCC/"self/include")+"/","-o",str(asm),str(src)],
                cwd=d,check=True)
            subprocess.run([str(PREFIX/"bin/p10run"),"--machine","pdp6",
                "--mode","deposit","--exec-mode","step","--step-limit","100000000",
                "--timeout","60","--workdir",str(d/("run"+opt)),"--name","fp-core",
                "--expect","__test_exit=0","--expect","fail_id=0",
                str(ROOT/"support/crt0-upstream-v1.s"),str(asm)],check=True)
            print(opt,len(rows),"native arithmetic cases passed",flush=True)

if __name__=="__main__":
    main()
