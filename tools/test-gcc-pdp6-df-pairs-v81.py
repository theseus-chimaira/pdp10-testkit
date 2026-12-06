#!/usr/bin/env python3
"""Canonical D-format pair moves, comparisons, negation, absolute value.

Use raw packed input words and exact rational expected results. Keep
operations in a separate translation unit. Check six comparisons, zero
comparisons, indexed loads/stores, overlapping copies, and live pair
arguments/returns across a separate non-inlined call.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('const_v74',Path(__file__).with_name('test-gcc-pdp6-constants-v74.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def cases():
    rng=random.Random(16681)
    edge=[m.Fraction(0)]
    for exp in (-128,-127,-1,1,126,127):
        for mant in (1<<61,(1<<61)+1,(1<<61)+2,(1<<62)-2,(1<<62)-1):
            v=mant*m.power(exp-62)
            edge.extend((v,-v))
    pairs={(a,b) for a,b in zip(sorted(edge),sorted(edge)[1:])}
    pairs|={(b,a) for a,b in pairs}
    pairs|={(a,a) for a in edge}|{(a,0) for a in edge}|{(0,a) for a in edge}
    pairs|={(a,-a) for a in edge}
    for _ in range(256):
        a,b=(rng.choice((-1,1))*rng.randrange(1<<61,1<<62)*m.power(rng.randrange(-128,128)-62) for j in range(2))
        pairs.add((a,b))
    for a,b in sorted(pairs):
        cmp=sum(int(v)<<i for i,v in enumerate((a==b,a!=b,a<b,a<=b,a>b,a>=b)))
        zcmp=sum(int(v)<<i for i,v in enumerate((a==0,a!=0,a<0,a<=0,a>0,a>=0)))
        yield m.encode(a,62)+m.encode(b,62)+m.encode(-a,62)+m.encode(abs(a),62)+(cmp,zcmp)

OP=r'''typedef struct { double v[4]; } Record;
extern void opaque(void);
unsigned relation(double a,double b) {
    unsigned r=0;
    if(a==b) r|=1; if(a!=b) r|=2;
    if(a<b) r|=4; if(a<=b) r|=8;
    if(a>b) r|=16; if(a>=b) r|=32;
    return r;
}
unsigned zero_relation(double a) {
    unsigned r=0;
    if(a==0.0) r|=1; if(a!=0.0) r|=2;
    if(a<0.0) r|=4; if(a<=0.0) r|=8;
    if(a>0.0) r|=16; if(a>=0.0) r|=32;
    return r;
}
double negative(double x) { return -x; }
double magnitude(double x) { return x<0.0 ? -x : x; }
double indexed(Record *p,unsigned n,unsigned i) { return p[n].v[i]; }
void assign(Record *p,unsigned n,unsigned i,double x) { p[n].v[i]=x; }
void swap(Record *p,unsigned n,unsigned i,unsigned j) {
    double a=p[n].v[i],b=p[n].v[j]; p[n].v[i]=b; p[n].v[j]=a;
}
/* More live DF pairs than the callee-saved ACs can accommodate.
 * The call's effects cannot be optimized away. */
void pressure(double *out,double a,double b,double c,double d,double e,double f) {
    opaque(); out[0]=f;out[1]=e;out[2]=d;out[3]=c;out[4]=b;out[5]=a;
}
'''


def source(rows):
    c=['typedef union { double d; unsigned int w[2]; } D;',
       'typedef struct { double v[4]; } Record;',
       'extern unsigned relation(double,double), zero_relation(double);',
       'extern double negative(double),magnitude(double),indexed(Record *,unsigned,unsigned);',
       'extern void assign(Record *,unsigned,unsigned,double),swap(Record *,unsigned,unsigned,unsigned);',
       'extern void pressure(double *,double,double,double,double,double,double);',
       'volatile unsigned fail_id,observed_hi,observed_lo,expected_hi,expected_lo,side_effect;',
       'void opaque(void) { ++side_effect; }',
       'static const unsigned int rows[][10]={']
    c+=['{'+','.join('0%012oU'%x for x in r)+'},' for r in rows]
    c+=['};','static volatile D a,b; static Record rec[2]; static double out[6];',
        'static int same(double v,unsigned h,unsigned l) { D d; d.d=v; observed_hi=d.w[0]; observed_lo=d.w[1]; expected_hi=h; expected_lo=l; return d.w[0]==h && d.w[1]==l; }',
        '#define CHECK(n,x) do { fail_id=16*i+(n); if(!(x)) return (n); } while(0)',
        'int main(void) { unsigned i,n,j; const unsigned *r;',
        'for(i=0;i<sizeof(rows)/sizeof(rows[0]);++i) { r=rows[i]; n=i&1; j=i&3;',
        'a.w[0]=r[0]; a.w[1]=r[1]; b.w[0]=r[2]; b.w[1]=r[3];',
        'CHECK(1,relation(a.d,b.d)==r[8]); CHECK(2,zero_relation(a.d)==r[9]);',
        'CHECK(3,same(negative(a.d),r[4],r[5])); CHECK(4,same(magnitude(a.d),r[6],r[7]));',
        'assign(rec,n,j,a.d); assign(rec,n,(j+1)&3,b.d);',
        'CHECK(5,same(indexed(rec,n,j),r[0],r[1])); CHECK(6,same(indexed(rec,n,(j+1)&3),r[2],r[3]));',
        'swap(rec,n,j,(j+1)&3); CHECK(7,same(indexed(rec,n,j),r[2],r[3])); CHECK(8,same(indexed(rec,n,(j+1)&3),r[0],r[1]));',
        'swap(rec,n,j,j); CHECK(9,same(indexed(rec,n,j),r[2],r[3]));',
        'pressure(out,a.d,b.d,negative(a.d),magnitude(a.d),indexed(rec,n,j),indexed(rec,n,(j+1)&3));',
        'CHECK(10,same(out[0],r[0],r[1])); CHECK(11,same(out[1],r[2],r[3])); CHECK(12,same(out[2],r[6],r[7]));',
        'CHECK(13,same(out[3],r[4],r[5])); CHECK(14,same(out[4],r[2],r[3])); CHECK(15,same(out[5],r[0],r[1]));',
        '} fail_id=0; return 0; }']
    return '\n'.join(c)+'\n'


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--jobs',type=int,default=6);args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve();gcc=prefix/'bin/pdp10-dec-none-gcc';tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-df-pairs-v81.',dir=tmp));print('Evidence:',work,flush=True)
    rows=list(cases());tasks=[];print('Pairs:',len(rows),flush=True)
    for start in range(0,len(rows),64):
        batch=rows[start:start+64];base=work/('%04d'%start);base.mkdir();(base/'case-v81.c').write_text(source(batch),encoding='ascii');(base/'op-v81.c').write_text(OP,encoding='ascii')
        for bits in (71,72):
            for opt in ('0','1','2','s'):tasks.append((base,len(batch),bits,opt))
    def run(task):
        base,n,bits,opt=task;sub=base/('%d-O%s'%(bits,opt));sub.mkdir();abi='-mlong-long-%dbit'%bits;env=dict(os.environ,PDP10_PREFIX=str(prefix));asms=[]
        for stem in ('case','op'):
            asm=sub/(stem+'-v81.s');p=subprocess.run([gcc,'-std=gnu99','-march=pdp6',abi,'-O'+opt,'-S',base/(stem+'-v81.c'),'-o',asm],env=env,capture_output=True,text=True,timeout=60);(sub/(stem+'-compile.log')).write_text(p.stdout+p.stderr);assert p.returncode==0,(sub,p.stderr);asms.append(asm)
        images=[]
        for backend in ('aap','simh'):
            out=sub/backend;p=subprocess.run([prefix/'bin/p10run','--machine','pdp6','--emulator',backend,'--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','40','--gcc-extra',abi,'--workdir',out,'--name','guest','--expect','__test_exit=0','--expect','fail_id=0','--examine','observed_hi','--examine','observed_lo','--examine','expected_hi','--examine','expected_lo',ROOT/'support/crt0-upstream-v1.s',*asms],env=env,capture_output=True,text=True,timeout=60);(sub/(backend+'.log')).write_text(p.stdout+p.stderr)
            if p.returncode or 'result=PASS\n' not in (out/'guest.report.txt').read_text():print('FAIL',sub,backend,p.stderr,flush=True);return 0
            images.append((out/'guest.dxr').read_bytes())
        assert images[0]==images[1]
        return 2*n
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:results=list(ex.map(run,tasks))
    print('Paired guest batches:',sum(bool(r) for r in results),'/',len(tasks),'pair cases:',sum(results),'PASS',flush=True)
    return int(not all(results))


if __name__=='__main__':raise SystemExit(main())
