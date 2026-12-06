#!/usr/bin/env python3
"""Check real cc1 local whole-word constant constructors at Y wrap.

Numeric inputs preserve all left-half bits. Symbolic inputs represent
ordinary direct relocations (I/X=0). Raw native IBP is separately
executed in the typed-wrap replay; it is not the typed coordinate oracle.
"""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import re
import subprocess

MASK=(1<<18)-1


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def probe(prefix, work, arch, bits, old=False):
    cc1=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    name='%s-%s-%d'%('old' if old else 'new',arch,bits)
    script=work/(name+'.gdb')
    lines=['set pagination off','set confirm off','break rest_of_compilation',
           'run -quiet -march=%s -mlong-long-%dbit -munextended -O2 %s -o %s'%
           (arch,bits,work/'probe-v142c.c',work/(name+'.s')),
           'set $sym=gen_rtx_SYMBOL_REF(SImode,"probe_v142c")']
    expected={}; inputs={}
    def cint(x):return 'gen_rtx_CONST_INT(VOIDmode,%dLL)'%x
    def ptr(x):return 'gen_rtx_CONST(SImode,gen_rtx_PLUS(SImode,$sym,%s))'%cint(x)
    if old:
        cases=[(6,0,MASK,0,1,False),(9,1,0,0,-1,False),
               (7,2,MASK,63,1,False)]
    else:
        cases=[(w,s,a,ix,q,sym) for w in (1,6,7,8,9,16,18)
               for s in sorted({0,36//w-1}) for a in (0,MASK)
               for q in (-262144,-131072,-1,0,1,131071,262143)
               for ix,sym in ((0,False),(63,False),(0,True))]
    for i,(w,s,a,ix,q,sym) in enumerate(cases):
        n=q*(36//w); value=((36-(s+1)*w)<<30)|(w<<24)|(ix<<18)|a
        want=(value&~MASK)|((a+q)&MASK)
        key='fold_%d'%i
        lines+=['set $p='+(ptr(value) if sym else cint(value)),
                'set $a='+cint(n),'set $r=pdp10_expand_addbp_units(%d,0,$p,$a)'%w,
                'set $e='+(ptr(want) if sym else cint(want)),
                'printf "CHECK %s %%d\\n", (int)($r != 0 && rtx_equal_p($r,$e))'%key]
        expected[key]=0 if old else 1
        inputs[key]=dict(width=w,slot=s,address=a,ix=ix,word_delta=q,symbolic=sym)
    script.write_text('\n'.join(lines)+'\n',encoding='ascii')
    r=subprocess.run(['gdb','-nx','-batch','-x',script,cc1],stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,text=True,timeout=240)
    (work/(name+'.log')).write_text(r.stdout)
    actual={k:int(v) for k,v in re.findall(r'^CHECK (\w+) (-?\d+)$',r.stdout,re.M)}
    if r.returncode or actual!=expected:
        raise ValueError('constructor mismatch '+name+' '+str([k for k in expected if actual.get(k)!=expected[k]][:12]))
    print(name,len(actual),'checks PASS',flush=True)
    return dict(name=name,cc1_sha256=sha(cc1),checks=actual,inputs=inputs,script_sha256=sha(script))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix','prefix','work'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();old,new,work=(v.resolve() for v in (a.old_prefix,a.prefix,a.work));work.mkdir(parents=True,exist_ok=False)
    (work/'probe-v142c.c').write_text('int f(int x){return x+1;}\n',encoding='ascii')
    profiles=[probe(old,work,'pdp6',71,True)]
    profiles += [probe(new,work,arch,bits) for arch,bits in itertools.product(('base','pdp6'),(71,72))]
    result=dict(schema='gcc-pdp6-typed-wrap-construct-v142c',tool_sha256=sha(Path(__file__)),profiles=profiles)
    with (work/'results-v142c.json').open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')


if __name__=='__main__':main()
