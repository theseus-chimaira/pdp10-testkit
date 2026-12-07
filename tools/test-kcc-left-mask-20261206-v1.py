#!/usr/bin/env python3
"""Check host-width-independent TLZ output and execute target masks in SIMH."""
from pathlib import Path
import os
import re
import subprocess
import sys

w=Path(sys.argv[1])
kcc=Path(sys.argv[2])
w.mkdir()
prefix=Path(os.environ["PDP10_PREFIX"])
root=Path(__file__).resolve().parents[1]
half=(1<<18)-1
mask=(1<<36)-1
# Every possible single cleared bit, alternating halves, all bits,
# and arbitrary masks; retain at least one set bit in the left half.
lefts=sorted({half,1,half-1,0o525252,0o252525,0o400000,
    0o377777,*[half^(1<<i) for i in range(18)],
    *[1<<i for i in range(18)]})
vectors=(0,mask,0o525252252525,0o252525525252,
         0o400000000000,0o377777777777)
def constant(n):
    return "0%012oUL"%n
src=[]
decl=[]
main=["volatile int __test_exit;","int main(void) {"]
for i,left in enumerate(lefts):
    name="m%02d"%i
    value=(left<<18)|half
    src.append("unsigned long %s(unsigned long x) { return x & %s; }"%
               (name,constant(value)))
    decl.append("extern unsigned long %s(unsigned long);"%name)
    for x in vectors:
        main.append("    if (%s(%s) != %s) return %d;"%
                    (name,constant(x),constant(x&value),i+1))
main+=["    return 0;","}"]
(w/"masks.c").write_text("\n".join(src)+"\n")
(w/"main.c").write_text("\n".join(decl+main)+"\n")
def run(args):
    subprocess.run(list(map(str,args)),cwd=w,check=True)
for name in ("masks","main"):
    run([kcc,"-Pgnu99","-O","-x=pdp6","-m=gas","-S",
         w/(name+".c"),"-o",w/(name+".s")])
s=(w/"masks.s").read_text()
# Check every emitted TLZ immediate (not just low 18 bits).
for i,left in enumerate(lefts):
    name="m%02d"%i
    body=s.split("\n"+name+":",1)[1].split("\n\n",1)[0]
    m=re.search(r"\btlz\s+1,([0-7]+)\s*$",body,re.M|re.I)
    assert m,(name,body)
    n=int(m[1],8)
    assert n<=half and n==(left^half),(name,n,left)
print("%d exact TLZ immediate checks PASS"%len(lefts),flush=True)
run([prefix/"bin/p10run","--machine","pdp6","--emulator","simh",
     "--mode","deposit","--start","1000","--exec-mode","step",
     "--step-limit","18000000","--timeout","120","--workdir",
     w/"run","--name","mask","--expect","__test_exit=0",
     root/"misc/kcc-regression/semantic-crt0.s",w/"masks.s",w/"main.s"])
print("%d actual PDP-6 mask checks PASS"%(len(lefts)*len(vectors)))
