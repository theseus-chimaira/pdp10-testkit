#!/usr/bin/env python3
"""Type 166 FAD/FSB/FMP, including physical MQ and arithmetic flags.

Use signed fixed-point host integers for FAT alignment, exact signed
products for FMT, and the historical EMNF normalization return. Based
on the DEC F-67 stages already checked by the v1 timing references.
Not an ideal mathematical floating-point oracle for the rounded forms.
"""
import argparse
import csv
import importlib.util
import os
from pathlib import Path
import sys
import tempfile

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('fdv_v64', Path(__file__).with_name('test-pdp6-fdv-v64.py'))
fdv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fdv)
base = fdv.base
SIGN, MASK, UNIT = fdv.SIGN, fdv.MASK, fdv.UNIT
OPS = tuple(prefix+suffix for prefix in ('fad','fsb','fmp')
            for suffix in ('','l','m','b','r','rl','rm','rb'))
SEED = fdv.SEED


def normalize(n, e, rounded):
    """Normalize signed AR:MQ at the NRT0.1 decision.

    n has 35 low fraction bits; the redundant MQ sign is excluded.
    e is the unbiased-within-field (excess-128) integer exponent.
    """
    flags = 0
    did_round = False
    while True:
        hi = n >> 35
        if hi == 0 and not (n & (SIGN >> 1)):
            return 0, n & (SIGN-1), flags
        while (hi & (UNIT-1)) != UNIT//2 and bool(hi & (UNIT//2)) == (hi < 0):
            n <<= 1
            e -= 1
            hi = n >> 35
        if not 0 <= e <= 255:
            flags = 0o400000
        if rounded and not did_round and n & (SIGN>>1):
            n = (n+SIGN) >> 1
            e += 1
            did_round = True
            continue
        word = ((SIGN if hi < 0 else 0) | (((255-e if hi < 0 else e)&255)<<27)
                | (hi & (UNIT-1)))
        return word, (n & (SIGN-1)) | (SIGN if hi < 0 else 0), flags


def result(op,a,b):
    idx=OPS.index(op); rounded=bool(idx&4)
    if idx<16:
        # FSB negates the complete encoded E word, not just its fraction.
        if idx>=8:
            b=(-b)&MASK
        e,x=base.signed_fraction(a); f,y=base.signed_fraction(b)
        if e<f:
            e,f,x,y=f,e,y,x
        gap=e-f
        n=(x<<35)+((y<<35)>>gap if gap<=63 else 0)
        return normalize(n>>1,e+1,rounded)
    e,x=base.signed_fraction(a); f,y=base.signed_fraction(b)
    # FMT leaves eight bits of E sign extension in MQ. The product
    # of two signed 27-bit fractions is exact in the host integer.
    n=(x*y<<8)|(255 if y<0 else 0)
    return normalize(n,e+f-128,rounded)


def expected(op,a,b,seed):
    mode=OPS.index(op)&3; h,l,f=result(op,a,b)
    return (a if mode==2 else h, l if mode==1 else seed,
            h if mode>=2 else b, f)


def vectors():
    yield from fdv.vectors()
    yield from base.rounded_vectors()
    # Near cancellation at the bottom of the fraction and exponent range.
    for e in (0,1,128,255):
        for bit in (0,1,13,25):
            a=fdv.encode(e,UNIT//2+(1<<bit)); b=fdv.encode(e,UNIT//2)
            yield 'cancel_%d_%d'%(e,bit),a,b
            yield 'cancel_neg_%d_%d'%(e,bit),a,(-b)&MASK
    for e,f in ((0,0),(0,128),(1,127),(127,129),(128,128),(129,255),(255,255)):
        for sx in (1,-1):
            for sy in (1,-1):
                yield 'mul_exp_%d_%d_%d_%d'%(e,f,sx,sy),fdv.encode(e,sx*(UNIT-1)),fdv.encode(f,sy*(UNIT-1))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--backend',choices=('aap','simh','both'),default='both')
    ap.add_argument('--report-only',action='store_true')
    ap.add_argument('--address-sweep',action='store_true')
    ap.add_argument('--family',choices=('fad','fsb','fmp','all'),default='all')
    args=ap.parse_args(); prefix=Path(os.environ['PDP10_PREFIX'])
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp'); tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='pdp6-fam-v65.',dir=tmp)); print('Evidence:',work,flush=True)
    ops=[op for op in OPS if args.family=='all' or op.startswith(args.family)]
    if args.address_sweep:
        cases=[(op,name,a,b,addr,seed) for op in ops for name,a,b in base.VECTORS
               for addr in ('direct','indexed','indirect','indexed_indirect','ac') for seed in (0,SEED)]
    else:
        cases=[(op,name,a,b,'direct',SEED) for op in ops for name,a,b in vectors()]
    backends=('aap','simh') if args.backend=='both' else (args.backend,)
    counts={b:0 for b in backends}; unequal=0
    with (work/'results-v65.tsv').open('w',encoding='ascii') as f:
        wr=csv.writer(f,delimiter='\t',lineterminator='\n'); wr.writerow(['opcode','case','address','seed','a','b','expected_h','expected_l','expected_m','expected_f']+[b+'_'+p for b in backends for p in 'hlmf'])
        for start in range(0,len(cases),128):
            batch=cases[start:start+128]; sub=work/('batch-%04d'%start); sub.mkdir(); src,labels=fdv.fixture(sub,batch)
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
            if start%1024==0 or start+128>=len(cases):
                print('Cases:',min(start+128,len(cases)),'/',len(cases),counts,flush=True)
    print('Oracle cases:',counts,'of',len(cases),'cross-emulator disagreement:',unequal)
    return int(not args.report_only and (unequal or any(v!=len(cases) for v in counts.values())))


if __name__=='__main__':
    raise SystemExit(main())
