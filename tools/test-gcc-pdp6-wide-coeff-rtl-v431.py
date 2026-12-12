#!/usr/bin/env python3
"""Check exact RTL coefficient simplification at target and host widths.

Invoke the real simplifier in a live, normally initialized cc1. The
independent evaluator decodes physical native/raw pairs, and checks the
returned expression modulo the target width. A NULL result is a legal
decision to retain the original expression, not evidence of folding.
"""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import re
import subprocess

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def cases(bits):
    rows=[]
    for k in (0,1,34,35,36,61,62,63,64,bits-2,bits-1):
        for other in (('mult',3),('mult',-3),('mult',(1<<62)-1),
                      ('mult',1<<63),('mult',(1<<bits)-1),
                      ('shift',k),('shift',max(k-1,0)),('reg',1)):
            rows.append((('shift',k),other))
    for a,b in itertools.product((1,-1,3,-3,(1<<62)-1,1<<62,
                                   -(1<<62),1<<63,(1<<63)+3,
                                   1<<(bits-1),(1<<bits)-1),repeat=2):
        rows.append((('mult',a),('mult',b)))
    rows.extend([(('neg',-1),('mult',3)),(('reg',1),('reg',1))])
    return rows

def gdb_script(arch,bits,rows):
    return '''set pagination off
set confirm off
break output_asm_insn
run -quiet -march=%s -mlong-long-%dbit -O2 seed.c -o seed.s
disable 1
python
import gdb
bits=%d
mask=(1<<bits)-1
hmask=(1<<64)-1
word=(1<<36)-1
def v(s):return gdb.parse_and_eval(s)
def cmd(s):gdb.execute(s,to_string=True)
def const(n):
    n&=mask
    k=bits-36
    h=n>>k
    l=n&((1<<k)-1)
    if bits==71:l|=h&(1<<35)
    raw=(h<<36)|l
    if h&(1<<35):raw|=~((1<<72)-1)
    def signed(x):
        x&=hmask
        return x-(1<<64) if x>>63 else x
    cmd('set $c=immed_double_const((HOST_WIDE_INT)%%d,(HOST_WIDE_INT)%%d,DImode)'%%(signed(raw),signed(raw>>64)))
def make(term,name):
    tag,n=term
    if tag=='reg':cmd('set '+name+'=$x')
    elif tag=='neg':cmd('set '+name+'=gen_rtx_fmt_e(NEG,DImode,$x)')
    elif tag=='shift':
        cmd('set $c=gen_rtx_CONST_INT(VOIDmode,%%d)'%%n)
        cmd('set '+name+'=gen_rtx_fmt_ee(ASHIFT,DImode,$x,$c)')
    else:
        const(n)
        cmd('set '+name+'=gen_rtx_fmt_ee(MULT,DImode,$x,$c)')
def raw_const(r):
    code=str(r['code'])
    if code=='CONST_INT':return int(r['fld'][0]['rtwint'])
    if code=='CONST_DOUBLE':
        return (int(r['fld'][1]['rtwint'])&hmask)|(int(r['fld'][2]['rtwint'])<<64)
    raise RuntimeError('not a constant '+code)
def evaluate(r,x):
    code=str(r['code'])
    if code=='REG':
        if int(r['fld'][0]['rtuint'])!=4:raise RuntimeError('unexpected register')
        return x
    if code in ('CONST_INT','CONST_DOUBLE'):
        raw=raw_const(r)&((1<<72)-1)
        if bits==71:return (((raw>>36)<<35)|(raw&((1<<35)-1)))&mask
        return raw&mask
    if code=='NEG':return -evaluate(r['fld'][0]['rtx'],x)
    if code=='ASHIFT':return evaluate(r['fld'][0]['rtx'],x)<<raw_const(r['fld'][1]['rtx'])
    a=evaluate(r['fld'][0]['rtx'],x);b=evaluate(r['fld'][1]['rtx'],x)
    if code=='MULT':return a*b
    if code=='PLUS':return a+b
    if code=='MINUS':return a-b
    raise RuntimeError('unexpected '+code)
def coeff(t):
    return 1<<t[1] if t[0]=='shift' else t[1]
cmd('set $x=gen_rtx_REG(DImode,4)')
for i,(a,b) in enumerate(%r):
    make(a,'$lhs');make(b,'$rhs')
    cmd('set $z=simplify_binary_operation(PLUS,DImode,$lhs,$rhs)')
    result=v('$z')
    if not int(result):
        print('CASE',i,'RETAIN',0,0);continue
    want=(coeff(a)+coeff(b))&mask
    got=evaluate(result,1)&mask
    status='PASS' if got==want else 'FAIL'
    print('CASE',i,status,got,want)
print('DONE',%d)
end
continue
'''%(arch,bits,bits,rows,len(rows))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('compiler','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--expect-defect',action='store_true')
    a=ap.parse_args();cc=a.compiler.resolve();w=a.work.resolve();w.mkdir()
    profiles=[]
    for arch,bits in itertools.product(('base','pdp6'),(71,72)):
        rows=cases(bits);d=w/('%s-%d'%(arch,bits));d.mkdir()
        (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
        (d/'probe.gdb').write_text(gdb_script(arch,bits,rows))
        subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True)
        with (d/'gdb.log').open('wb') as f:
            subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=180)
        log=(d/'gdb.log').read_text()
        assert 'DONE %d\n'%len(rows) in log and 'exited normally' in log
        assert sha(d/'plain.s')==sha(d/'seed.s')
        parsed=re.findall(r'^CASE (\d+) (PASS|RETAIN|FAIL) (\d+) (\d+)$',log,re.M)
        assert len(parsed)==len(rows)
        rec=[dict(index=int(i),terms=rows[int(i)],status=status,got=int(g),expected=int(e)) for i,status,g,e in parsed]
        failures=[r for r in rec if r['status']=='FAIL']
        print(arch,bits,'folded',sum(r['status']=='PASS' for r in rec),'retained',sum(r['status']=='RETAIN' for r in rec),'wrong',len(failures),failures[:2],flush=True)
        profiles.append(dict(arch=arch,bits=bits,rows=rec,log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s')))
    r=dict(schema='gcc-pdp6-wide-coeff-rtl-v431',compiler_sha256=sha(cc),script_sha256=sha(__file__),profiles=profiles)
    with a.output.open('x') as out:json.dump(r,out,indent=2,sort_keys=True);out.write('\n')
    failures=[x for p in profiles for x in p['rows'] if x['status']=='FAIL']
    assert bool(failures)==a.expect_defect
if __name__=='__main__':main()
