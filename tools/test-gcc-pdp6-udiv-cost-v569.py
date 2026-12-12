#!/usr/bin/env python3
"""Check host-representation independence of existing PDP6 UDIV prices.

The V417 positive-divisor contract classifies the physical 36-bit
word, not the sign of a host CONST_INT. The existing V4 tick formula
and V7 price constants are retained; this test does not remeasure
timing or introduce another target cost model.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
SIGN=1<<35
MASK=(1<<36)-1
BASELINE='5d87b5750f9d5bbb2a8d95ba7e2a3c6d22b506480d608615a8318c7239d8ca7f'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)

def expected(n,code):
    # Existing V2/V3/V4/V7 constants; compare physical-word classes.
    if n==0:return -1
    if n==1:return 4351 if code=='UDIV' else 4831
    if n<SIGN:
        return 3*4351+7275+5150+43520+(9451 if n<=0o777777 else 12991)
    return 8471+5700+5150+3*4351+2*5150+6080+3971+5901+2*4150

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--cc1-sha256',required=True)
    ap.add_argument('--expect-defect',action='store_true')
    arg=ap.parse_args();p,w=arg.prefix.resolve(),arg.work.resolve();w.mkdir()
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';h=sha(cc);require(h==arg.cc1_sha256,'compiler')
    require(not arg.expect_defect or h==BASELINE,'baseline')
    inputs=(0,1,2,3,511,0o777776,0o777777,0o1000000,SIGN-1,SIGN,SIGN+1,MASK-1,MASK)
    rows=[]
    for n in inputs:
        for host in (n,n-(1<<36)) if n&SIGN else (n,):
            for op in ('UDIV','UMOD'):rows.append((n,host,op))
    def task(j):
        arch,bits,opt=j;name='%s-%d-%s'%j;d=w/name;d.mkdir()
        (d/'seed.c').write_text('unsigned f(unsigned x, unsigned y){return x/y;}\n')
        active=bits==71 and opt=='O2'
        flags='-march=%s -mtune=pdp6 -mlong-long-%dbit -%s'%j
        s=['set pagination off','set confirm off','break pdp10_speed_cost_v6','run -quiet '+flags+' seed.c -o seed.s','disable 1','set $a=gen_rtx_REG(SImode,1)']
        for i,(n,host,op) in enumerate(rows):
            s+=['set $b=gen_rtx_CONST_INT(VOIDmode,%d)'%host,
                'printf "CASE %d %%d %%d %%d\\n",pdp10_positive_word_divisor_p($b),pdp10_pdp6_udiv_ticks_v4(%s,$b),pdp10_speed_cost_v6(gen_rtx_fmt_ee(%s,SImode,$a,$b),SET)'%(i,op,op)]
        (d/'probe.gdb').write_text('\n'.join(s+['quit'])+'\n')
        with (d/'gdb.log').open('xb') as f:subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=120)
        actual={int(z[1]):list(map(int,z[2:])) for z in (l.split() for l in (d/'gdb.log').read_text().splitlines()) if z and z[0]=='CASE'}
        require(set(actual)==set(range(len(rows))),'probe extent')
        cases=[];bad=0
        for i,(n,host,op) in enumerate(rows):
            ticks=expected(n,op);pred=int(1<n<SIGN)
            want=[pred,ticks,(ticks*4+4350)//4351 if active and ticks>=0 else -1]
            got=actual[i];wrong=arg.expect_defect and n&SIGN and host>=0
            if wrong:
                oldticks=81989
                require(got==[pred,oldticks,(oldticks*4+4350)//4351 if active else -1],'exact baseline discrepancy')
                bad+=1
            else:require(got==want,'price '+str((j,n,host,op,got,want)))
            cases.append(dict(word='%012o'%n,host=host,op=op,expected=want,actual=got,baseline_defect=bool(wrong)))
        require(bad==(8 if arg.expect_defect else 0),'expected discrepancy extent')
        print('PASS',name,len(cases),'cases',bad,'old discrepancies',flush=True)
        return dict(cell=name,status='PASS',active=active,rows=cases,log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'),baseline_discrepancies=bad)
    jobs=list(itertools.product(('base','pdp6'),(71,72),('O2','Os')))
    with ThreadPoolExecutor(max_workers=4) as pool:out=list(pool.map(task,jobs))
    require(sha(cc)==h,'compiler drift')
    result=dict(schema='gcc-pdp6-udiv-cost-v569',compiler_sha256=h,script_sha256=sha(__file__),rows=out,counts=dict(Counter(r['status'] for r in out)),cases=sum(len(r['rows']) for r in out),baseline_discrepancies=sum(r['baseline_discrepancies'] for r in out),expected_defect=arg.expect_defect,guest_runs=0)
    with arg.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',result['counts'],result['cases'],result['baseline_discrepancies'],flush=True)
if __name__=='__main__':main()
