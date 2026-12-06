#!/usr/bin/env python3
"""Cross-TU public library ABI, exact finite formatting and floor tests.

Link installed archive members, replay DARC extraction independently,
then run the identical image on AAP and SIMH. The portable library
objects must work with either static arithmetic implementation.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, localcontext, ROUND_HALF_EVEN
from fractions import Fraction
import os
from pathlib import Path
import random
import re
import runpy
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
common = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-abi-v30.py'))
audit = common['audit']
oracle = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-constants-v74.py'))
fmt = runpy.run_path(str(ROOT/'tools/gen-p10stdio-float-oracle-v59v.py'))['fmt_decimal']
B = 1 << 35
MASK = 2*B-1

BRIDGE = r'''
#include <stdio.h>
#include <stdarg.h>
#include <stddef.h>
#include <math.h>
#include <errno.h>
typedef union { double d; unsigned long w[2]; } D;
static int words(double v, unsigned long h, unsigned long l)
{
    D u; u.d=v; return u.w[0]==h && u.w[1]==l;
}
int inspect(unsigned long sh, unsigned long dh, unsigned long dl,
            void *marker, ...)
{
    va_list ap;
    int ok;
    va_start(ap,marker);
    ok=va_arg(ap,int)==-7;
    ok &= words(va_arg(ap,double),sh,sh&0400000000000UL);
    ok &= va_arg(ap,unsigned long long)==~0ULL;
    ok &= words(va_arg(ap,double),dh,dl);
    ok &= va_arg(ap,void *)==marker;
    ok &= va_arg(ap,int)==123;
    ok &= words(va_arg(ap,double),sh,sh&0400000000000UL);
    va_end(ap);
    return ok;
}
int forward(char *out, size_t n, const char *format, ...)
{
    va_list ap; int count;
    va_start(ap,format); count=vsnprintf(out,n,format,ap); va_end(ap);
    return count;
}
double math_floor(double x) { return floor(x); }
double math_pow(double x,double y) { return pow(x,y); }
'''
CALLER = r'''
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <float.h>
#include <limits.h>
#include <math.h>
#include <errno.h>
#include <stddef.h>
#if FLT_RADIX != 2 || FLT_MANT_DIG != 27 || DBL_MANT_DIG != 62
#error incorrect public float representation
#endif
#if FLT_MIN_EXP != -128 || DBL_MIN_EXP != -128 || FLT_MAX_EXP != 127 || DBL_MAX_EXP != 127
#error incorrect exponent range
#endif
#if FLT_DIG != 7 || DBL_DIG != 18 || DECIMAL_DIG != 20 || math_errhandling != MATH_ERRNO
#error incorrect public precision or math contract
#endif
typedef union { float f; unsigned long w; } S;
typedef union { double d; unsigned long w[2]; } D;
extern int inspect(unsigned long,unsigned long,unsigned long,void *,...);
extern int forward(char *,size_t,const char *,...);
extern double math_floor(double);
extern double math_pow(double,double);
volatile unsigned fail_id;
static volatile S sf;
static volatile D df;
static volatile signed char narrow=-7;
static volatile short small=123;
static volatile unsigned long long wide=~0ULL;
static char buffer[96];
static int marker;
static const struct row {unsigned long s,h,l,fh,fl; const char *out;} rows[]={
@ROWS@
};
static int dbits(double v,unsigned long h,unsigned long l)
{
    D u;u.d=v;return u.w[0]==h && u.w[1]==l;
}
static int sbits(float v,unsigned long w)
{
    S u;u.f=v;return u.w==w;
}
int main(void)
{
    unsigned i; int n; size_t len;
    fail_id=1;
    if (!sbits(FLT_MIN,0400000000UL) || !sbits(FLT_MAX,0377777777777UL) ||
        !sbits(FLT_EPSILON,0147400000000UL)) return 1;
    fail_id=2;
    if (!dbits(DBL_MIN,0400000000UL,0) ||
        !dbits(DBL_MAX,0377777777777UL,0377777777777UL) ||
        !dbits(HUGE_VAL,0377777777777UL,0377777777777UL) ||
        !dbits(DBL_EPSILON,0104400000000UL,0)) return 1;
    fail_id=3; errno=17;
    if (!dbits(math_pow(2.0,-129.0),0400000000UL,0) || errno!=17) return 1;
    fail_id=4;
    if (math_pow(-2.0,0.5)!=0.0 || errno!=EDOM) return 1;
    fail_id=5;
    if (math_pow(2.0,127.0)!=HUGE_VAL || errno!=ERANGE) return 1;
    /* Eight decimal digits do not always survive SF round trips. */
    fail_id=6;
    sf.f=9.9999997f;
    if (!sbits(sf.f,0204477777775UL) ||
        forward(buffer,sizeof buffer,"%.8g",sf.f)!=9 ||
        strcmp(buffer,"9.9999996")) return 1;
    sf.f=9.999997f;
    if (forward(buffer,sizeof buffer,"%.*g",FLT_DIG,sf.f)!=8 ||
        strcmp(buffer,"9.999997")) return 1;
    /* The next DF value above 1 needs twenty significant digits.
     * Nineteen digits lose the distinguishing low-word bit. */
    fail_id=7;df.w[0]=0201400000000UL;df.w[1]=1;
    if (forward(buffer,sizeof buffer,"%.19g",df.d)!=1 || strcmp(buffer,"1") ||
        forward(buffer,sizeof buffer,"%.*g",DECIMAL_DIG,df.d)!=21 ||
        strcmp(buffer,"1.0000000000000000004") ||
        !dbits(1.0000000000000000004,0201400000000UL,1)) return 1;
    for (i=0;i<sizeof rows/sizeof rows[0];++i) {
        sf.w=rows[i].s;df.w[0]=rows[i].h;df.w[1]=rows[i].l;
        fail_id=100+4*i;
        if (!inspect(sf.w,df.w[0],df.w[1],&marker,narrow,sf.f,wide,df.d,
                     (void *)&marker,small,sf.f)) return 1;
        ++fail_id;
        n=forward(buffer,sizeof buffer,"%d|%.9g|%.21e|%u",narrow,sf.f,df.d,123U);
        len=strlen(rows[i].out);
        if (n!=(int)len || strcmp(buffer,rows[i].out)) return 1;
        ++fail_id; buffer[8]='X';
        n=forward(buffer,8,"%d|%.9g|%.21e|%u",narrow,sf.f,df.d,123U);
        if (n!=(int)len || buffer[7]!=0 || buffer[8]!='X' ||
            strncmp(buffer,rows[i].out,7)) return 1;
        ++fail_id; errno=17;
        if (!dbits(math_floor(df.d),rows[i].fh,rows[i].fl) || errno!=17) return 1;
    }
    fail_id=0;return 0;
}
'''


def cases():
    rng=random.Random(166103)
    # Normalized extrema, precision seams and both signs; canonical zero.
    pairs=[((0,),(0,0))]
    for e in (-128,-127,-61,-26,-1,0,1,2,26,27,28,35,36,61,62,63,126,127):
        for neg in (False,True):
            s=Fraction((1<<26)+rng.randrange(1<<26))*oracle['power'](e-27)
            d=Fraction((1<<61)+rng.randrange(1<<61))*oracle['power'](e-62)
            if neg:s,d=-s,-d
            pairs.append((oracle['encode'](s,27),oracle['encode'](d,62)))
    for e in (-128,127):
        for last in (False,True):
            for sign in (-1,1):
                pairs.append(tuple(oracle['encode'](sign*((1<<p)-1 if last else (1<<(p-1)))*oracle['power'](e-p),p) for p in (27,62)))
    with localcontext() as ctx:
        ctx.prec=250;ctx.rounding=ROUND_HALF_EVEN
        for s,d in pairs:
            x=oracle['decode'](s,27);y=oracle['decode'](d,62)
            f=oracle['encode'](Fraction(y.numerator//y.denominator),62)
            assert f is not None
            def decimal(v):return Decimal(v.numerator)/Decimal(v.denominator)
            expected='-7|'+fmt(decimal(x),'g',9)+'|'+fmt(decimal(y),'e',21)+'|123'
            yield '{%s,"%s"}'%(','.join('0%oUL'%n for n in (*s,*d,*f)),expected)


def run(cmd,log,env,error=None):
    p=subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=120)
    log.write_text(p.stdout+p.stderr)
    if error is None:assert p.returncode==0,(cmd,log,p.stderr[-800:])
    else:assert p.returncode!=0 and error in p.stderr,(cmd,log,p.stderr)
    return p.stdout.strip()


def execute(bin,d,dxr,addr,entry,env):
    labels=('__test_exit','fail_id')
    request=d/'batch-v103.txt';request.write_text('P10RUN_BATCH_V1\n%s\n1000\n%o\n100000000\n%s\n'%(dxr,entry,'\n'.join('%o'%addr[s] for s in labels)),encoding='ascii')
    out=run([bin/'pdp6-aap-batch-v1',request],d/'aap-v103.log',env).splitlines()
    assert re.fullmatch(r'P10RUN_STOP_V1 HALT [0-7]{6} [1-9][0-9]*',out[0]),(d,out[:3])
    for i,s in enumerate(labels):assert out[i+1]=='P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[s]),(d,out[:3])
    image=d/'guest-v103.simh';script=d/'guest-v103.ini'
    run([bin/'dxrconvert','--simh','-b','1000','--no-go',dxr,image],d/'convert.log',env)
    script.write_text('do %s\nbreak 20\ndeposit PC %o\nstep 100000000\n'%(image,entry)+''.join('echo CHECK %s\nexamine %o\n'%(s,addr[s]) for s in labels)+'quit\n',encoding='ascii')
    out=run([env.get('SIMH_PDP6',str(bin/'pdp6')),script],d/'simh-v103.log',env)
    assert 'HALT instruction, PC: 000000' in out,(d,out[-500:])
    for s in labels:assert re.search(r'^CHECK '+s+r'\s*\n0*%o:\s+000000000000\s*$'%addr[s],out,re.M),(d,out[-500:])


def link_and_run(bin,d,roots,paths,required,bits,env):
    dxr=d/'guest.dxr';mapping=d/'guest.map'
    run([bin/'dlink','--integer-abi=%d'%bits,'-b','01000','-o',dxr,'-M',mapping,*roots,*paths.values()],d/'link.log',env)
    arcs={k:audit.archive(p) for k,p in paths.items()}
    resolved,selected,defs=audit.resolve([audit.object_data(audit.words(p)) for p in roots],arcs)
    for k,s in required:assert (k,arcs[k]['index'][s]) in selected,(d,k,s)
    tw,dw,bw,addr,image=audit.replay_image(resolved,defs,0o1000);w=audit.words(dxr)
    assert dict((s,int(a,8)) for s,a in (line.split() for line in mapping.read_text().splitlines()))==addr
    assert w[2]>>18==tw and w[1]>>18==tw+dw and w[1]&audit.HALF==bw and list(w[3:3+tw+dw])==image
    entry=audit.replay_entry(resolved,addr,0o1000,tw+dw);assert entry==0o1000 and w[0]&audit.HALF==0
    execute(bin,d,dxr,addr,entry,env)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--jobs',type=int,default=8);args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve();bin=prefix/'bin';gcc=bin/'pdp10-dec-none-gcc';env=dict(os.environ,PDP10_PREFIX=str(prefix))
    for key in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH'):env.pop(key,None)
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-library-abi-v103.',dir=tmp));print('Evidence:',work,flush=True)
    rows=list(cases());(work/'caller-v103.c').write_text(CALLER.replace('@ROWS@',',\n'.join(rows)),encoding='ascii');(work/'bridge-v103.c').write_text(BRIDGE,encoding='ascii')
    crt=work/'crt-v103.dobj';run([bin/'das','-F','-C','-O',crt,ROOT/'support/crt0-upstream-v1.s'],work/'crt.log',env)
    paths={}
    for bits in (71,72):
        for arch in ('base','pdp6'):
            lib=Path(run([gcc,'-march='+arch,'-mlong-long-%dbit'%bits,'-print-libgcc-file-name'],work/('lib-%s-%d.log'%(arch,bits)),env))
            if arch=='base':directory=lib.parent/'freestanding'
            paths[arch,bits]={'stdio':directory/'libp10stdio-v3.a','math':directory/'libp10math-v1.a','libc':directory/'libp10c-v2.a','libgcc':lib}
    def task(t):
        bits,arch,other,opt=t;d=work/('%d-%s-%s-%s'%t);d.mkdir();roots=[crt]
        for stem,cpu in (('caller',arch),('bridge',other)):
            obj=d/(stem+'.dobj');run([gcc,'-std=c99','-ffreestanding','-fno-builtin','-fno-common','-march='+cpu,'-mlong-long-%dbit'%bits,'-'+opt,'-I',prefix/'pdp10-dec-none/include','-c',work/(stem+'-v103.c'),'-o',obj],d/(stem+'.log'),env);roots.append(obj)
        link_and_run(bin,d,roots,paths[arch,bits],[('stdio','vsnprintf'),('math','floor'),('math','pow'),('math','errno')],bits,env)
        print('PASS',t,flush=True);return 1
    tasks=[(b,a,c,o) for b in (71,72) for a in ('base','pdp6') for c in ('base','pdp6') for o in ('O0','O1','O2','Os')]
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:results=list(ex.map(task,tasks))
    print('PASS',sum(results),'links,',2*sum(results),'guest runs,',len(rows),'rows per guest',flush=True)


if __name__=='__main__':main()
