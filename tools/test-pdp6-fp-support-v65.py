#!/usr/bin/env python3
"""Type 166 FSC and shifts used by software double arithmetic.

FSC changes the encoded exponent without normalizing the fraction.
ASHC is a signed 71-bit shift with redundant low-word sign; LSHC
shifts a raw 72-bit pair. ASH/LSH are the single-word controls.
Check physical words and arithmetic flags.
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


def expected(op,a,b,k):
    if op=='fsc':
        e,_=base.signed_fraction(a); e+=k
        return ((a & (SIGN|UNIT-1)) | (((255-e if a&SIGN else e)&255)<<27),
                b,0 if 0<=e<=255 else 0o400000)
    if not k:
        return a,b,0
    if op=='lsh':
        return (a<<k if k>0 else a>>-k)&MASK,b,0
    if op=='ash':
        n=a-(1<<36) if a&SIGN else a
        shifted=n<<k if k>0 else n>>-k
        overflow=not -SIGN<=shifted<SIGN
        return (shifted&(SIGN-1))|(a&SIGN),b,0o400000 if overflow else 0
    if op=='lshc':
        n=(a<<36)|b
        n=(n<<k if k>0 else n>>-k)&((1<<72)-1)
        return n>>36,n&MASK,0
    n=((a-(1<<36) if a&SIGN else a)<<35)|(b&(SIGN-1))
    shifted=n<<k if k>0 else n>>-k
    overflow=not -(1<<70)<=shifted<(1<<70)
    # Arithmetic left shift retains AR0 even when other bits overflow.
    shifted=(shifted&((1<<70)-1))|(-(1<<70) if a&SIGN else 0)
    return ((shifted>>35)&MASK,(shifted&(SIGN-1))|(a&SIGN),0o400000 if overflow else 0)


def vectors():
    seed=fdv.SEED
    for a in (0,base.ONE,(-base.ONE)&MASK,fdv.encode(0,UNIT//2),fdv.encode(255,UNIT-1),fdv.encode(0,-UNIT//2),fdv.encode(255,-UNIT//2),fdv.encode(129,1),fdv.encode(129,0),fdv.encode(129,-UNIT)):
        for k in (-256,-255,-129,-128,-27,-1,0,1,27,127,128,255):
            yield 'fsc',a,seed,k
    for op in ('ashc','lshc'):
        for a,b in ((0,0),(0,1),(0,SIGN),(1,SIGN-1),(SIGN,SIGN),(SIGN,0),(MASK,MASK),(MASK,0),(SIGN-1,MASK),(base.ONE,seed),((-base.ONE)&MASK,seed|SIGN),(seed,seed)):
            for k in (-256,-72,-71,-36,-35,-27,-8,-1,0,1,8,27,35,36,71,72,255):
                yield op,a,b,k
    for op in ('ash','lsh'):
        for a in (0,1,SIGN,SIGN-1,MASK,base.ONE,(-base.ONE)&MASK,seed):
            for k in (-256,-72,-36,-35,-27,-1,0,1,27,34,35,36,71,72,255):
                yield op,a,seed,k


def fixture(work,cases):
    text=['.text','.globl __start']; data=['.data']; labels=[]
    for i,(op,a,b,k) in enumerate(cases):
        data += ['a%d: .word 0%012o'%(i,a),'b%d: .word 0%012o'%(i,b)]
        for p in 'hlf':
            label=p+str(i); labels.append(label); text.append('.globl '+label); data.append(label+': .word -1')
    text.append('__start:')
    for i,(op,a,b,k) in enumerate(cases):
        text.extend((' jfcl 17,.+1',' move 1,a%d'%i,' move 2,b%d'%i,
                     ' %s 1,%s'%(op,('-0%o'%-k) if k<0 else '0%o'%k),
                     ' movem 1,h%d'%i,' movem 2,l%d'%i,' jsp 3,.+1',' hlrz 3,3',' movem 3,f%d'%i))
    text.append(' jrst 4,0'); src=work/'support-v65.s'; src.write_text('\n'.join(text+data)+'\n',encoding='ascii')
    return src,labels


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--backend',choices=('aap','simh','both'),default='both')
    ap.add_argument('--report-only',action='store_true')
    args=ap.parse_args(); prefix=Path(os.environ['PDP10_PREFIX'])
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp'); tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='pdp6-fp-support-v65.',dir=tmp)); print('Evidence:',work,flush=True)
    cases=list(vectors()); backends=('aap','simh') if args.backend=='both' else (args.backend,)
    counts={b:0 for b in backends}; unequal=0
    with (work/'results-v65.tsv').open('w',encoding='ascii') as f:
        wr=csv.writer(f,delimiter='\t',lineterminator='\n'); wr.writerow(['opcode','a','b','shift','expected_h','expected_l','expected_f']+[b+'_'+p for b in backends for p in 'hlf'])
        for start in range(0,len(cases),128):
            batch=cases[start:start+128]; sub=work/('batch-%04d'%start); sub.mkdir(); src,labels=fixture(sub,batch)
            observed={}; images=[]
            for backend in backends:
                observed[backend],image=base.run(sub,src,labels,backend,prefix); images.append(image)
            assert all(i==images[0] for i in images)
            for i,(op,a,b,k) in enumerate(batch):
                want=expected(op,a,b,k); vals=[tuple(observed[be][p+str(i)] for p in 'hlf') for be in backends]
                unequal+=len(vals)==2 and vals[0]!=vals[1]
                for be,v in zip(backends,vals):
                    counts[be]+=v==want
                wr.writerow([op,'%012o'%a,'%012o'%b,k]+['%012o'%v for v in want+sum(vals,())])
    print('Oracle cases:',counts,'of',len(cases),'cross-emulator disagreement:',unequal)
    return int(not args.report_only and (unequal or any(v!=len(cases) for v in counts.values())))


if __name__=='__main__':
    raise SystemExit(main())
