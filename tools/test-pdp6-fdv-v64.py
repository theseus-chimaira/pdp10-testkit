#!/usr/bin/env python3
"""Type 166 division: independent exact quotient/remainder and NRT oracle.

DEC F-67 vol. 2 DST/FDT/EMNF, as modeled in pdp6-fp-price-v1.h.
Integer division gives the finite 28-bit-scaled quotient and signed
remainder; a signed fixed-point integer models the combined shifts.
Verify AC, AC+1, E and flags for all eight instruction forms.
"""
import argparse
import csv
import importlib.util
import os
from pathlib import Path
import random
import sys
import tempfile

# The v61 module provides the guest runner and single-word decoder.
sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('long_fp_v61', Path(__file__).with_name('test-pdp6-long-fp-v61.py'))
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
SIGN, MASK, UNIT = base.SIGN, base.MASK, base.UNIT
OPS = ('fdv', 'fdvl', 'fdvm', 'fdvb', 'fdvr', 'fdvrl', 'fdvrm', 'fdvrb')
SEED = 0o123456701234


def result(a, b, rounded):
    """Return physical AR/MQ, overflow, and whether destination is stored."""
    e, x = base.signed_fraction(a)
    f, y = base.signed_fraction(b)
    if not y or abs(x) >= 2*abs(y):
        return a, SEED, 0o400000, False
    q, r = divmod(abs(x) << 28, abs(y))
    if (x < 0) != (y < 0):
        q = -q
    if x < 0:
        r = -r
    n = (q << 35) | (r & (SIGN-1))
    # FDT1 and NRT0 each shift the combined registers right once.
    n >>= 2
    e = e-f+129
    overflow = 0
    did_round = False
    while True:
        hi = n >> 35
        if hi == 0 and not (n & (SIGN >> 1)):
            return 0, n & (SIGN-1), overflow, True
        while (hi & (UNIT-1)) != UNIT//2 and bool(hi & (UNIT//2)) == (hi < 0):
            n <<= 1
            e -= 1
            hi = n >> 35
        if not 0 <= e <= 255:
            overflow = 0o400000
        if rounded and not did_round and n & (SIGN >> 1):
            n = (n+SIGN) >> 1
            e += 1
            did_round = True
            continue
        word = ((SIGN if hi < 0 else 0) | (((255-e if hi < 0 else e)&255)<<27)
                | (hi & (UNIT-1)))
        return word, (n & (SIGN-1)) | (SIGN if hi < 0 else 0), overflow, True


def encode(e, m):
    assert 0 <= e <= 255 and -UNIT <= m < UNIT
    return ((SIGN if m < 0 else 0) | ((255-e if m < 0 else e)<<27)
            | (m & (UNIT-1)))


def vectors():
    # Exhaustive cross of representative fraction boundaries, all signs.
    mags = (UNIT//2, UNIT//2+1, 3*UNIT//4, UNIT-1)
    for i,x in enumerate(mags):
        for j,y in enumerate(mags):
            for sx in (1,-1):
                for sy in (1,-1):
                    yield 'mant_%d_%d_%d_%d'%(i,j,sx,sy),encode(129,sx*x),encode(129,sy*y)
    # Exponent endpoints and crossings, with inexact division.
    for e,f in ((0,0),(0,128),(0,255),(1,129),(127,255),(128,0),(129,0),(254,1),(255,0),(255,128),(255,255)):
        for sx in (1,-1):
            for sy in (1,-1):
                yield 'exp_%d_%d_%d_%d'%(e,f,sx,sy),encode(e,sx*(UNIT//2+1)),encode(f,sy*(3*UNIT//4+1))
    for j,(a,b) in enumerate(((0,0),(0,base.ONE),(base.ONE,0),(0,(-base.ONE)&MASK),
                            ((-base.ONE)&MASK,0),(encode(129,-UNIT),base.ONE),
                            (base.ONE,encode(129,-UNIT)),(encode(129,-UNIT),encode(129,-UNIT)),
                            (encode(129,1),base.ONE),(base.ONE,encode(129,1)),
                            (encode(129,-1),base.ONE),(base.ONE,encode(129,-1)),
                            (encode(129,0),base.ONE),(base.ONE,encode(129,0)))):
        yield 'edge_%d'%j,a,b
    rng = random.Random(16664)
    for i in range(32):
        x,y = (rng.randrange(UNIT//2, UNIT)*rng.choice((-1,1)) for _ in range(2))
        yield 'random_%d'%i,encode(rng.randrange(32,224),x),encode(rng.randrange(32,224),y)


def address_vectors():
    # Successful, rounding, overflow and zero-divisor paths, with E in
    # fast memory or reached through the three ordinary core EA forms.
    for op in OPS:
        for name,a,b in base.VECTORS:
            for addr in ('direct','indexed','indirect','indexed_indirect','ac'):
                for seed in (0,SEED):
                    yield op,name,a,b,addr,seed


def fixture(work, cases):
    text = ['.text','.globl __start']; data=['.data']; labels=[]
    for i,(op,name,a,b,addr,seed) in enumerate(cases):
        data += ['a%d: .word 0%012o'%(i,a),'b%d: .word 0%012o'%(i,b)]
        if addr in ('indirect','indexed_indirect'):
            data.append('p%d: .word b%d'%(i,i))
        for p in 'hlmf':
            label=p+str(i); labels.append(label); text.append('.globl '+label); data.append(label+': .word -1')
    text.append('__start:')
    for i,(op,name,a,b,addr,seed) in enumerate(cases):
        text.extend((' jfcl 17,.+1',' move 1,a%d'%i,' move 2,[0%012o]'%seed))
        operand = 'b%d'%i
        if addr == 'ac':
            text.append(' move 4,b%d'%i)
            operand = '4'
        elif addr == 'indexed':
            text.append(' movei 5,1')
            operand = 'b%d-1(5)'%i
        elif addr == 'indirect':
            operand = '@p%d'%i
        elif addr == 'indexed_indirect':
            text.append(' movei 5,1')
            operand = '@p%d-1(5)'%i
        text.extend((' %s 1,%s'%(op,operand),' movem 1,h%d'%i,' movem 2,l%d'%i))
        if addr != 'ac':
            text.append(' move 4,b%d'%i)
        text.extend((' movem 4,m%d'%i,' jsp 3,.+1',' hlrz 3,3',' movem 3,f%d'%i))
    text.append(' jrst 4,0'); src=work/'fdv-v64.s'; src.write_text('\n'.join(text+data)+'\n',encoding='ascii')
    return src,labels


def expected(op,a,b,seed):
    mode=OPS.index(op); h,l,f,store=result(a,b,bool(mode&4))
    if not store:
        return a,seed,b,f
    return (a if mode&3==2 else h, l if mode&3==1 else seed,
            h if mode&3>=2 else b, f)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--backend',choices=('aap','simh','both'),default='both')
    ap.add_argument('--report-only',action='store_true')
    ap.add_argument('--address-sweep',action='store_true',help='exercise EA forms and both AC+1 seeds')
    args=ap.parse_args(); prefix=Path(os.environ['PDP10_PREFIX'])
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp'); tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='pdp6-fdv-v64.',dir=tmp)); print('Evidence:',work,flush=True)
    cases=(list(address_vectors()) if args.address_sweep else
           [(op,name,a,b,'direct',SEED) for op in OPS for name,a,b in vectors()])
    backends=('aap','simh') if args.backend=='both' else (args.backend,)
    counts={b:0 for b in backends}; unequal=0
    with (work/'results-v64.tsv').open('w',encoding='ascii') as f:
        wr=csv.writer(f,delimiter='\t',lineterminator='\n'); wr.writerow(['opcode','case','address','seed','a','b','expected_h','expected_l','expected_m','expected_f']+[b+'_'+p for b in backends for p in 'hlmf'])
        for start in range(0,len(cases),128):
            batch=cases[start:start+128]; sub=work/('batch-%04d'%start); sub.mkdir(); src,labels=fixture(sub,batch)
            observed={}; images=[]
            for backend in backends:
                observed[backend],image=base.run(sub,src,labels,backend,prefix); images.append(image)
            assert all(i==images[0] for i in images)
            for i,(op,name,a,b,addr,seed) in enumerate(batch):
                want=expected(op,a,b,seed); vals=[tuple(observed[be][p+str(i)] for p in 'hlmf') for be in backends]
                unequal+=len(vals)==2 and vals[0]!=vals[1]
                for be,v in zip(backends,vals):
                    counts[be]+=v==want
                wr.writerow([op,name,addr]+['%012o'%v for v in (seed,a,b)+want+sum(vals,())])
            print('Cases:',min(start+128,len(cases)), '/',len(cases),counts,flush=True)
    print('Oracle cases:',counts,'of',len(cases),'cross-emulator disagreement:',unequal)
    return int(not args.report_only and (unequal or any(v!=len(cases) for v in counts.values())))


if __name__=='__main__':
    raise SystemExit(main())
