#!/usr/bin/env python3
"""Independent wide coefficient/constant oracles around host precision.

Check numeric value bits and record (separately) noncanonical low signs.
Use small table-driven main functions to keep resident size and compile
time bounded. Every arithmetic expression is evaluated on volatile input.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def generate(bits,kind):
    mask=(1<<bits)-1
    lo_mask=(1<<(bits-36))-1
    def lit(n):
        return '0%oULL'%(n&mask)
    def pair(n):
        n&=mask
        h=n>>(bits-36)
        return h,(n&lo_mask)|((h&(1<<35)) if bits==71 else 0)
    # Large constants include both sides of the physical host boundary
    # (logical bit 62) and the signed host boundary (logical bit 63).
    powers=[35,36,61,62,63,64,bits-2,bits-1]
    vals=sorted({0,1,2,3,7,mask,mask-1,1<<35,(1<<35)-1,
                 (1<<62)-1,1<<62,(1<<63)-1,1<<63,1<<64,
                 (1<<(bits-1))-1,1<<(bits-1)})
    rows=[]
    if kind=='coeff':
        for k in powers:
            for a,b in [(1<<k,1),(1<<k,3),(1<<k,1<<k),
                        (1<<k,1<<(k-1)),(1<<k,-1),
                        (1<<k,-(1<<(k-1)))]:
                rows.append(('(x*%s)+(x*%s)'%(lit(a),lit(b)),
                             lambda x,a=a,b=b:x*(a+b)))
                rows.append(('(x*%s)-(x*%s)'%(lit(a),lit(b)),
                             lambda x,a=a,b=b:x*(a-b)))
            rows.append(('(x<<%d)+x'%k,lambda x,k=k:(x<<k)+x))
            rows.append(('(x<<%d)-(x<<%d)'%(k,k-1),
                         lambda x,k=k:(x<<k)-(x<<(k-1))))
    else:
        for c in sorted({v for k in powers for v in
                         (1<<k,(1<<k)-1,(1<<k)+1) if 0<v<=mask}):
            for op,fn in [('*',lambda x,c:x*c),('/',lambda x,c:x//c),
                          ('%',lambda x,c:x%c),('+',lambda x,c:x+c),
                          ('-',lambda x,c:x-c),('&',lambda x,c:x&c)]:
                rows.append(('x%s%s'%(op,lit(c)),lambda x,c=c,fn=fn:fn(x,c)))
    lines=['typedef unsigned long long D;',
           'typedef union { D value; struct { unsigned long hi,lo; } word; } Pair;',
           'volatile unsigned fail_id, low_sign_count;',
           'static volatile Pair in,out;',
           '#define NI __attribute__((noinline))',
           'struct entry { unsigned long ih,il,oh,ol; };']
    for i,(expr,fn) in enumerate(rows):
        lines.append('static D NI f%d(D x) { return %s; }'%(i,expr))
    lines.append('static D (*const fs[])(D)={'+','.join('f%d'%i for i in range(len(rows)))+'};')
    lines.append('static const struct entry vectors[]={')
    for expr,fn in rows:
        for x in vals:
            lines.append(' {'+','.join('0%oUL'%n for n in (*pair(x),*pair(fn(x))))+'},')
    lines+=['};','int main(void) { unsigned i,j,k=0;',
            ' for(i=0;i<sizeof(fs)/sizeof(fs[0]);++i) {',
            ' for(j=0;j<%d;++j,++k) {'%len(vals),
            '  in.word.hi=vectors[k].ih; in.word.lo=vectors[k].il;',
            '  fail_id=k+1; out.value=fs[i](in.value);',
            '  if(out.word.hi!=vectors[k].oh || (out.word.lo&0%oUL)!=(vectors[k].ol&0%oUL)) return 1;'%(lo_mask,lo_mask),
            '  if(out.word.lo!=vectors[k].ol) ++low_sign_count;',
            ' }} fail_id=0; return 0; }']
    meta=[dict(expr=e,input=x,expected=fn(x)&mask) for e,fn in rows for x in vals]
    return '\n'.join(lines)+'\n',meta

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','work','output'):
        ap.add_argument('--'+key,type=Path,required=True)
    a=ap.parse_args();p=a.prefix.resolve();w=a.work.resolve();w.mkdir()
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';csha=sha(cc)
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH'):
        env.pop(k,None)
    driver=p/'bin/pdp10-dec-none-gcc'
    assert Path(subprocess.check_output([driver,'-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==cc.resolve()
    support=[ROOT/'support'/n for n in ('crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]
    def task(job):
        kind,bits,arch,opt=job;d=w/('%s-%d-%s-%s'%job);d.mkdir()
        src=d/'oracle.c';s,meta=generate(bits,kind);src.write_text(s,encoding='ascii')
        row=dict(kind=kind,bits=bits,arch=arch,opt=opt,checks=len(meta),source_sha256=sha(src),models={},status='FAIL')
        flags=['-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-ffreestanding']
        try:
            with (d/'compile.log').open('wb') as f:
                subprocess.run([driver,*flags,'-S',src,'-o',d/'oracle.s'],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=120)
            row['assembly_sha256']=sha(d/'oracle.s')
            for model in ('aap','simh'):
                out=d/model
                cmd=[p/'bin/p10run','--machine','pdp6','--emulator',model,'--mode','deposit','--exec-mode','step','--step-limit','10000000','--timeout','60','--workdir',out,'--name','wide-v426','--expect','__test_exit=0','--expect','fail_id=0','--expect','low_sign_count=0','--gcc-extra',flags[0],'--gcc-extra',flags[1],support[0],d/'oracle.s',*support[1:]]
                proc=subprocess.run(cmd,cwd=d,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=100)
                log=d/(model+'.log');log.write_text(proc.stdout)
                # The redundant sign is reported independently of numeric
                # correctness; the existing ABI policy must be reviewed.
                import re
                fail=re.search(r'FAIL: fail_id: got ([0-7]+)',proc.stdout)
                sign=re.search(r'FAIL: low_sign_count: got ([0-7]+)',proc.stdout)
                bad=int(fail[1],8) if fail else 0
                low=int(sign[1],8) if sign else 0
                rep=out/'wide-v426.report.txt'
                status='PASS' if proc.returncode==0 else 'LOW_SIGN' if low and not bad and 'FAIL: __test_exit:' not in proc.stdout and rep.exists() and 'termination=HALT' in rep.read_text() or low and not bad and 'FAIL: __test_exit:' not in proc.stdout and rep.exists() and 'HALT instruction, PC: 000000' in rep.read_text() else 'FAIL'
                row['models'][model]=dict(status=status,fail_id=bad,low_sign_count=low,failed_case=meta[bad-1] if 0<bad<=len(meta) else None,log_sha256=sha(log),report_sha256=sha(rep) if rep.exists() else None,diagnostic=proc.stdout)
            if all(x['status'] in ('PASS','LOW_SIGN') for x in row['models'].values()):row['status']='PASS_NUMERIC'
        except Exception as e:row['error']=str(e)
        print(job,row['status'],[(m,x['status'],x['fail_id'],x['low_sign_count'],x['failed_case']) for m,x in row['models'].items()],row.get('error',''),flush=True)
        return row
    jobs=list(itertools.product(('coeff','constant'),(71,72),('base','pdp6'),('O0','O1','O2','Os')))
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(task,jobs))
    result=dict(schema='gcc-pdp6-wide-host-boundary-v426',compiler_sha256=csha,script_sha256=sha(__file__),rows=rows)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    assert all(r['status']=='PASS_NUMERIC' for r in rows)
if __name__=='__main__':main()
