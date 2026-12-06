#!/usr/bin/env python3
"""Mixed SF/DF/DI arithmetic in separate GCC translation units.

Check every intermediate physical result against an independent rational
oracle (Type 166 instruction oracle for SF addition). No host floats.
Run both integer ABIs and all four optimization levels on AAP/SIMH.
The selected private archive can be native or portable.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import random
import runpy
import subprocess
import sys
import tempfile

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
m=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-constants-v74.py'))
B=1<<35


def pair(n,bits):
    n%=1<<bits
    hi,lo=divmod(n,1<<(bits-36))
    return hi,lo|(hi&B) if bits==71 else lo


def cases(bits):
    rng=random.Random(16693)
    for i in range(192):
        def val(p,emin,emax):
            v=rng.randrange(1<<(p-1),1<<p)*m['power'](rng.randrange(emin,emax+1)-p)
            return v*rng.choice((-1,1))
        a=val(62,-8,8); b=val(62,-6,6); s=val(27,-8,8)
        n=rng.choice((-1,1))*rng.choice((0,1,3,511,262143,1<<35,(1<<36)+1,(1<<48)+3,rng.randrange(1<<32)))
        if i%16==0:a=-s
        if i%16==1:a=0
        if i%16==2:s=0
        aw,bw,sw=m['encode'](a,62),m['encode'](b,62),m['encode'](s,27)
        out=[]
        def rounddf(x):
            w=m['encode'](x,62);assert w is not None
            out.extend(w);return m['decode'](w,62)
        x=rounddf(a+s)
        x=rounddf(x-b)
        x=rounddf(x*n)
        x=rounddf(x/b)
        x=rounddf(-x)
        narrow=m['encode'](x,27); assert narrow is not None
        y=rounddf(m['decode'](narrow,27))
        sf=m['encode'](b,27)
        h,l,flags=m['fam'].result('fadr',sw[0],sf[0]);assert not flags
        assert -(1<<(bits-1))<=int(y)<(1<<(bits-1))
        yield aw+bw+sw+pair(n,bits)+tuple(out)+narrow+(h,)+pair(int(y),bits)+(int(x>b),)


OP='''typedef struct { double d[6]; float f[2]; long long n; unsigned relation; } Result;
void mixed(Result *out,double a,double b,float s,long long n)
{
    double x=a+s; out->d[0]=x;
    x=x-b; out->d[1]=x;
    x=x*n; out->d[2]=x;
    x=x/b; out->d[3]=x;
    x=-x; out->d[4]=x;
    out->f[0]=(float)x;
    out->d[5]=(double)out->f[0];
    out->f[1]=s+(float)b;
    out->n=(long long)out->d[5];
    out->relation=(x>b);
}
'''


def source(rows):
    c=['typedef union { double d; unsigned w[2]; } D;',
       'typedef union { float f; unsigned w; } S;',
       'typedef union { long long n; unsigned w[2]; } I;',
       'typedef struct { double d[6]; float f[2]; long long n; unsigned relation; } Result;',
       'extern void mixed(Result *,double,double,float,long long);',
       'volatile unsigned fail_id,observed_hi,observed_lo,expected_hi,expected_lo;',
       'static const unsigned rows[][24]={']
    c+=['{'+','.join('0%012oU'%v for v in r)+'},' for r in rows]
    c+=['};','static volatile D a,b; static volatile S s; static volatile I n;',
        'static Result out;',
        'int main(void) { unsigned i,j; const unsigned *r; D d; S f; I z;',
        'for(i=0;i<sizeof(rows)/sizeof(rows[0]);++i) { r=rows[i];',
        'a.w[0]=r[0]; a.w[1]=r[1]; b.w[0]=r[2]; b.w[1]=r[3]; s.w=r[4]; n.w[0]=r[5]; n.w[1]=r[6];',
        'mixed(&out,a.d,b.d,s.f,n.n);',
        'for(j=0;j<6;++j) { fail_id=16*i+j+1; d.d=out.d[j]; observed_hi=d.w[0]; observed_lo=d.w[1]; expected_hi=r[7+2*j]; expected_lo=r[8+2*j]; if(d.w[0]!=expected_hi || d.w[1]!=expected_lo) return j+1; }',
        'for(j=0;j<2;++j) { fail_id=16*i+7+j; f.f=out.f[j]; observed_hi=f.w; expected_hi=r[19+j]; if(f.w!=expected_hi) return 7+j; }',
        'fail_id=16*i+9; z.n=out.n; observed_hi=z.w[0]; observed_lo=z.w[1]; expected_hi=r[21]; expected_lo=r[22]; if(z.w[0]!=expected_hi || z.w[1]!=expected_lo) return 9;',
        'fail_id=16*i+10; if(out.relation!=r[23]) return 10;',
        '} fail_id=0; return 0; }']
    return '\n'.join(c)+'\n'


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--jobs',type=int,default=8);ap.add_argument('--arch',choices=('pdp6','base'),default='pdp6');args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve();gcc=prefix/'bin/pdp10-dec-none-gcc';tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-mixed-arithmetic-v93.',dir=tmp));print('Evidence:',work,flush=True);tasks=[]
    for bits in (71,72):
        rows=list(cases(bits));assert all(len(r)==24 for r in rows)
        for start in range(0,len(rows),32):
            batch=rows[start:start+32];base=work/('%d-%04d'%(bits,start));base.mkdir();(base/'case-v93.c').write_text(source(batch),encoding='ascii');(base/'op-v93.c').write_text(OP,encoding='ascii')
            for opt in ('0','1','2','s'):tasks.append((base,len(batch),bits,opt))
    def run(task):
        base,n,bits,opt=task;sub=base/('O'+opt);sub.mkdir();abi='-mlong-long-%dbit'%bits;env=dict(os.environ,PDP10_PREFIX=str(prefix));asms=[]
        for stem in ('case','op'):
            asm=sub/(stem+'-v93.s');p=subprocess.run([gcc,'-std=gnu99','-march='+args.arch,abi,'-O'+opt,'-S',base/(stem+'-v93.c'),'-o',asm],env=env,capture_output=True,text=True,timeout=60);(sub/(stem+'-compile.log')).write_text(p.stdout+p.stderr);assert p.returncode==0,(sub,p.stderr);asms.append(asm)
        images=[]
        for backend in ('aap','simh'):
            out=sub/backend;p=subprocess.run([prefix/'bin/p10run','--machine','pdp6','--emulator',backend,'--mode','deposit','--exec-mode','step','--step-limit','3000000','--timeout','40','--gcc-extra',abi,'--gcc-extra','-march='+args.arch,'--workdir',out,'--name','guest','--expect','__test_exit=0','--expect','fail_id=0','--examine','observed_hi','--examine','observed_lo','--examine','expected_hi','--examine','expected_lo',ROOT/'support/crt0-upstream-v1.s',*asms],env=env,capture_output=True,text=True,timeout=60);(sub/(backend+'.log')).write_text(p.stdout+p.stderr)
            if p.returncode or 'result=PASS\n' not in (out/'guest.report.txt').read_text():print('FAIL',sub,backend,p.stderr,flush=True);return 0
            images.append((out/'guest.dxr').read_bytes())
        assert images[0]==images[1]
        return 2*n
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:results=list(ex.map(run,tasks))
    print('Paired batches:',sum(bool(r) for r in results),'/',len(tasks),'mixed cases:',sum(results),'intermediate checks:',10*sum(results),flush=True)
    return int(not all(results))


if __name__=='__main__':raise SystemExit(main())
