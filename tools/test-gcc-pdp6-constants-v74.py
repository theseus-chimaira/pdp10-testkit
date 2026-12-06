#!/usr/bin/env python3
"""Exact rational oracle for GCC PDP-6 D-compatible literal encoding and folding.

Inspect assembled DOBJ data words, not assembler spelling. Compare native
SF arithmetic to the independently qualified Type 166 instruction model;
DF constants and arithmetic use canonical nearest-even packed storage.
Only normal finite values and zero enter the strict arithmetic domain.
"""
import argparse
import csv
from fractions import Fraction
import importlib.util
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile

sys.dont_write_bytecode=True

def load(name,file):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).with_name(file));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

fam=load('fam_v65','test-pdp6-fam-v65.py')
audit=load('audit_v7','audit-pdp6-gcc-price-forms-v7.py')
B=1<<35; WORD=2*B-1

def power(n):
    return Fraction(1<<n) if n>=0 else Fraction(1,1<<-n)

def encode(x,p):
    if not x:return (0,) if p==27 else (0,0)
    neg=x<0;x=abs(x);e=x.numerator.bit_length()-x.denominator.bit_length()+1
    if x<power(e-1):e-=1
    q=x*power(p-e);m,r=divmod(q.numerator,q.denominator)
    if 2*r>q.denominator or (2*r==q.denominator and m&1):m+=1
    if m==1<<p:m>>=1;e+=1
    if not -128<=e<=127: return None
    n=((e+128)<<p)|m
    if p==27:return ((-n if neg else n)&WORD,)
    if neg:n=(-n)% (1<<71)
    h,l=divmod(n,B);return h,l|(h&B)

def decode(w,p):
    n=w[0] if p==27 else (w[0]<<35)|(w[1]&(B-1))
    if not n:return Fraction(0)
    neg=w[0]&B
    if neg:n=(-n)%(1<<(p+9))
    return (-1 if neg else 1)*(n&((1<<p)-1))*power((n>>p)-128-p)

def literal(m,e,p,sign=1):
    # Exact hexadecimal constant for normalized integer significand.
    return ('-' if sign<0 else '')+'0x%xp%d%s'%(m,e-p,'f' if p==27 else '')

def decimal(x):
    # Exact decimal spelling of a dyadic fraction (no host floating point).
    sign='-' if x<0 else '';x=abs(x);n=x.denominator.bit_length()-1
    assert x.denominator==1<<n
    s=str(x.numerator*5**n).zfill(n+1)
    return sign+(s[:-n]+'.'+s[-n:] if n else s+'.0')

def directed_df_cases():
    """Construct values whose exact result lies within one bit of halfway.

    Random DF operands essentially never exercise double-rounding through
    the 80-bit internal arithmetic.  Modular inverses construct the low
    product/remainder bits directly, independent of the compiler.
    """
    p=62; lo=1<<(p-1);rng=random.Random(16676)
    for shift in (p-1,p):
        for delta in (-1,0,1):
            for i in range(10):
                for attempt in range(10000):
                    mod=1<<shift
                    if delta==0 and shift==p:
                        # An odd x would force y=lo, outside this normalized
                        # product range.  Use x with one factor of two.
                        x=(rng.randrange(lo,2*lo)//4)*4+2
                        y=((mod//4)*pow(x//2,-1,mod//2))%(mod//2)
                        y+=lo
                    else:
                        x=rng.randrange(lo,2*lo)|1
                        y=((mod//2+delta)*pow(x,-1,mod))%mod
                        if y<lo:y+=mod
                    if lo<=y<2*lo and (x*y>=1<<(2*p-1))==(shift==p):break
                else:raise AssertionError(('product construction',shift,delta))
                for sign in (-1,1):
                    a=sign*x*power(1-p);b=y*power(1-p)
                    yield p,'midpoint-mul','('+literal(x,1,p,sign)+')*('+literal(y,1,p)+')',encode(a*b,p)
    for shift in (p-1,p):
        for delta in (-1,0,1):
            for i in range(10):
                for attempt in range(10000):
                    y=rng.randrange(lo,2*lo)|1;r=y//2+delta
                    x=(r*pow(1<<shift,-1,y))%y
                    if x<lo:x+=y
                    if lo<=x<2*lo and (x>=y)==(shift==p-1):break
                else:raise AssertionError(('quotient construction',shift,delta))
                for sign in (-1,1):
                    a=sign*x*power(1-p);b=y*power(1-p)
                    yield p,'midpoint-div','('+literal(x,1,p,sign)+')/('+literal(y,1,p)+')',encode(a/b,p)
    for x in (lo,lo+1,lo+2,2*lo-1):
        for y in (lo,lo+1,lo+2,2*lo-1):
            for op in ('+','-'):
                for e in (-p+1,-p,-p-1):
                    a=x*power(1-p);b=y*power(e-p);v=a+b if op=='+' else a-b
                    yield p,'midpoint-addsub','('+literal(x,1,p)+')'+op+'('+literal(y,e,p)+')',encode(v,p)


def build_cases(native=True, bits=71):
    rng=random.Random(16674)
    cases=[]
    def add(p,kind,expr,want):
        if want is not None:cases.append((p,kind,expr,want))
    for p in (27,62):
        suf='f' if p==27 else '';half=1<<(p-1);hi=2*half-1
        for e in (-128,-127,-63,-1,0,1,2,63,126,127):
            for m in (half,half+1,half+2,hi-1,hi):
                for sign in (-1,1):
                    x=sign*m*power(e-p);want=encode(x,p)
                    add(p,'hex',literal(m,e,p,sign),want)
                    add(p,'decimal',decimal(x)+suf,want)
        for e in (-128,-100,-1,1,99,127):
            for m in (half,half+1,hi-1):
                for delta in (-1,0,1):
                    for sign in (-1,1):
                        x=sign*((m*8+4+delta)*power(e-p-3));want=encode(x,p)
                        add(p,'hex-round',literal(m*8+4+delta,e-3,p,sign),want)
                        add(p,'dec-round',decimal(x)+suf,want)
        for _ in range(128):
            m=rng.randrange(half,hi+1);e=rng.randrange(-127,128);sign=rng.choice((-1,1));x=sign*m*power(e-p)
            add(p,'decimal-random',decimal(x)+suf,encode(x,p))
        # The parser retains 192 decimal places.  Exact dyadic midpoint
        # boundaries fit in that grid; these tails test its sticky bit.
        for e in (-128,1,127):
            for m in (half,half+1,hi-1):
                mid=(2*m+1)*power(e-p-1)
                scaled=mid*10**240
                assert scaled.denominator==1
                for delta in (-1,0,1):
                    for sign in (-1,1):
                        n=int(scaled)+delta;digits=str(n).zfill(241)
                        d=('-' if sign<0 else '')+digits[:-240]+'.'+digits[-240:]
                        add(p,'decimal-sticky',d+suf,encode(sign*Fraction(n,10**240),p))
        # Check the shipped public precision/range constants as emitted words.
        name='FLT' if p==27 else 'DBL'
        for macro,value in (('MIN',power(-129)),('MAX',hi*power(127-p)),('EPSILON',power(1-p))):
            add(p,'float-h',name+'_'+macro,encode(value,p))
        # Integer-to-real constant conversion across native word sizes and
        # both integer ABI representations.  The integer casts precede
        # floating conversion, so this also exercises front-end folding.
        for typ,width,signed in (('signed char',9,True),('unsigned char',9,False),
              ('short',18,True),('unsigned short',18,False),('int',36,True),('unsigned int',36,False),
              ('long',36,True),('unsigned long',36,False),('long long',bits,True),('unsigned long long',bits,False)):
            lim=1<<(width-int(signed));lo=-lim if signed else 0;hi_i=lim-1
            vals={lo,hi_i,lo+1,hi_i-1,0,1}
            for shift in (p-1,p,p+1,35,36,61,62,70,71):
                for delta in (-1,0,1,3):
                    for sign in (-1,1):
                        n=sign*((1<<shift)+delta)
                        if lo<=n<=hi_i:vals.add(n)
            for n in sorted(vals):
                if n<0:
                    lit='(-%dLL-1LL)'%(-n-1)
                else:
                    lit=str(n)+('LL' if signed else 'ULL')
                add(p,'int-cast','(%s)((%s)%s)'%('float' if p==27 else 'double',typ,lit),encode(Fraction(n),p))
        # Literal conversion from the other floating mode; input literal
        # rounding must happen first, then the explicit cast.
        q=62 if p==27 else 27
        for e in (-128,-1,1,127):
            for m in ((1<<(q-1)),(1<<(q-1))+1,(1<<q)-2,(1<<q)-1):
                for sign in (-1,1):
                    x=sign*m*power(e-q)
                    add(p,'float-cast','(%s)(%s)'%('float' if p==27 else 'double',literal(m,e,q,sign)),encode(x,p))

        # Decimal values around the precision boundary and ordinary powers of 10.
        for d in ('0.1','0.3','1.2345678901234567890123456789','1e-38','1e38','3.141592653589793238462643383279','0.000000001','1.0','0.0'):
            for sign in ('','-'):
                add(p,'decimal-common',sign+d+suf,encode(Fraction(sign+d),p))
        for op in '+-*/':
            pairs=[(half,half,1,1),(half,half+1,1,1),(hi,hi,1,1),(half+1,hi,1,-1),(hi,half+1,-1,1),(half,7*half//4,-1,1)]
            pairs.extend((rng.randrange(half,hi+1),rng.randrange(half,hi+1),rng.choice((-1,1)),rng.choice((-1,1))) for _ in range(120))
            for i,(m,n,s,t) in enumerate(pairs):
                e,f=(1,3) if i<6 else (rng.randrange(-40,41),rng.randrange(-40,41))
                a=s*m*power(e-p);b=t*n*power(f-p)
                x={'+':lambda:a+b,'-':lambda:a-b,'*':lambda:a*b,'/':lambda:a/b}[op]();want=encode(x,p)
                if p==27 and native and want is not None:
                    aw,bw=encode(a,p)[0],encode(b,p)[0]
                    if op=='/':h,l,flags,ok=fam.fdv.result(aw,bw,True)
                    else:h,l,flags=fam.result({'+':'fadr','-':'fsbr','*':'fmpr'}[op],aw,bw);ok=True
                    if flags or not ok:continue
                    # Preserve hardware words, including nonideal rounding.
                    want=(h,)
                add(p,'fold'+op,'('+literal(m,e,p,s)+')'+op+'('+literal(n,f,p,t)+')',want)
    cases.extend(directed_df_cases())
    return cases

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--report-only',action='store_true');ap.add_argument('--arch',choices=('pdp6','base','ka10'),default='pdp6');args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve();gcc=prefix/'bin/pdp10-dec-none-gcc';tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-constants-v74.',dir=tmp));print('Evidence:',work,flush=True)
    counts={}; failures=0
    for bits in (71,72):
        cases=build_cases(args.arch=='pdp6',bits)
        for start in range(0,len(cases),128):
            batch=cases[start:start+128];sub=work/('%d-%04d'%(bits,start));sub.mkdir();src=sub/'constants-v74.c';obj=sub/'constants-v74.dobj'
            src.write_text('#include <float.h>\n'+'\n'.join('%s c%d=%s;'%('float' if p==27 else 'double',i,expr) for i,(p,k,expr,want) in enumerate(batch))+'\n',encoding='ascii')
            cp=subprocess.run([gcc,'-std=gnu99','-march='+args.arch,'-mlong-long-%dbit'%bits,'-O2','-c',src,'-o',obj],capture_output=True,text=True,timeout=60);(sub/'compile-v74.log').write_text(cp.stdout+cp.stderr)
            assert cp.returncode==0,(src,cp.stderr)
            d=audit.object_data(audit.words(obj));syms={s:(sec,v) for s,k,sec,v in d['symbols'] if k==1}
            assert d['integer_abi']==bits
            with (sub/'results-v74.tsv').open('w',encoding='ascii') as out:
                wr=csv.writer(out,delimiter='\t',lineterminator='\n');wr.writerow(('p','kind','expr','expected','actual'))
                for i,(p,k,expr,want) in enumerate(batch):
                    sec,v=syms['c%d'%i];assert sec in (1,2,3)
                    got=tuple(d['text' if sec==1 else 'data'][v:v+len(want)]) if sec!=3 else (0,)*len(want)
                    key=(p,k);n,bad=counts.get(key,(0,0));different=got!=want;counts[key]=(n+1,bad+different);failures+=different
                    wr.writerow((p,k,expr,' '.join('%012o'%w for w in want),' '.join('%012o'%w for w in got)))
    for key,(n,bad) in sorted(counts.items()):print(key,n-bad,'/',n,'PASS')
    print('Failures:',failures,flush=True);return int(failures!=0 and not args.report_only)


if __name__=='__main__':raise SystemExit(main())
