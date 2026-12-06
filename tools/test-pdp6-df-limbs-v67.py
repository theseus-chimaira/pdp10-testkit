#!/usr/bin/env python3
"""Feasibility of native 35-bit magnitude limbs for 54/62-bit DF.

Test a four-MUL 124-bit product kernel and native DIV digit extraction.
This is not a floating runtime or ABI: no exponent, sign or rounding
implementation is implied. The host oracle uses exact arbitrary-width
integer arithmetic; the guest uses only Type 166 instructions.
"""
import argparse
import importlib.util
import os
from pathlib import Path
import random
import sys
import tempfile

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('long_fp_v61', Path(__file__).with_name('test-pdp6-long-fp-v61.py'))
base = importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)
RADIX = 1 << 35
MASK = RADIX-1

# AC1:2 and AC3:4 are positive magnitudes in radix 2**35.
# AC5:6:7:10 are the exact four output digits, AC11:12 scratch.
# No memory temporaries or local stack words. Carries between digits
# are detected by the sign bit of the ordinary 36-bit addition.
MUL_KERNEL = (
    'move 7,2', 'mul 7,4', 'move 5,1', 'mul 5,3',
    'move 011,1', 'mul 011,4', 'add 7,012', 'tlze 7,0400000',
    'addi 6,1', 'add 6,011', 'tlze 6,0400000', 'addi 5,1',
    'move 011,2', 'mul 011,3', 'add 7,012', 'tlze 7,0400000',
    'addi 6,1', 'add 6,011', 'tlze 6,0400000', 'addi 5,1', 'popj 017,0',
)


def mul_vectors():
    for precision in (54,62):
        # Align the 54-bit candidate to the physical 62-bit fraction.
        pad=62-precision
        vals=[(1<<(precision-1)),(1<<(precision-1))+1,(1<<precision)-1,
              (1<<precision)-2,(3<<(precision-2)),(3<<(precision-2))+1]
        for a in vals:
            for b in vals:
                yield a<<pad,b<<pad
    rng=random.Random(16667)
    for i in range(64):
        p=54 if i&1 else 62
        yield rng.randrange(1<<(p-1),1<<p)<<(62-p),rng.randrange(1<<(p-1),1<<p)<<(62-p)


def div_vectors():
    # Normalized high divisor digit and every critical quotient/remainder
    # boundary. Construct from q*d+r to avoid an out-of-range quotient.
    for d in (1,1<<26,(1<<27)-1,1<<34,(1<<34)+1,MASK):
        for q in (0,1,(1<<27)-1,1<<34,MASK):
            for r in (0,d-1):
                yield q*d+r,d
    rng=random.Random(16668)
    for _ in range(64):
        d=rng.randrange(1,RADIX); q=rng.randrange(RADIX); r=rng.randrange(d)
        yield q*d+r,d


def fixture(work, op, cases):
    text=['.text','.globl __start']; data=['.data']; labels=[]; expected=[]
    for i,(a,b) in enumerate(cases):
        data += ['a%d: .word 0%012o'%(i,a>>35), '.word 0%012o'%(a&MASK)]
        if op=='mul':
            data += ['b%d: .word 0%012o'%(i,b>>35), '.word 0%012o'%(b&MASK)]
            values=tuple((a*b>>s)&MASK for s in (105,70,35,0))
        else:
            data += ['b%d: .word 0%012o'%(i,b)]
            values=divmod(a,b)+(0,)
        for j,value in enumerate(values):
            label='r%d_%d'%(i,j); labels.append(label); text.append('.globl '+label); data.append(label+': .word -1'); expected.append(value)
    data += ['stack: .word 0','stackend: .word 0']
    text += ['__start:',' move 017,[0777776,,stack]']
    for i,(a,b) in enumerate(cases):
        text += [' jfcl 17,.+1',' move 1,a%d'%i,' move 2,a%d+1'%i]
        if op=='mul':
            text += [' move 3,b%d'%i,' move 4,b%d+1'%i,' pushj 017,mulmag']
            text += [' movem %s,r%d_%d'%(reg,i,j) for j,reg in enumerate(('5','6','7','010'))]
        else:
            text += [' div 1,b%d'%i,' movem 1,r%d_0'%i,' movem 2,r%d_1'%i,
                     ' jsp 3,.+1',' hlrz 3,3',' andi 3,0400000',' movem 3,r%d_2'%i]
    text += [' jrst 4,0','mulmag:']+[' '+s for s in MUL_KERNEL]
    src=work/'limbs-v67.s'; src.write_text('\n'.join(text+data)+'\n',encoding='ascii')
    return src,labels,expected


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--backend',choices=('aap','simh','both'),default='both'); args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']); tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp'); tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='pdp6-df-limbs-v67.',dir=tmp)); print('Evidence:',work,flush=True)
    backends=('aap','simh') if args.backend=='both' else (args.backend,)
    failures=0
    for op,vs in (('mul',list(mul_vectors())),('div',list(div_vectors()))):
        for start in range(0,len(vs),64):
            cases=vs[start:start+64]; sub=work/('%s-%03d'%(op,start)); sub.mkdir(); src,labels,want=fixture(sub,op,cases); images=[]
            for be in backends:
                got,image=base.run(sub,src,labels,be,prefix); images.append(image)
                bad=[(n,got[n],v) for n,v in zip(labels,want) if got[n]!=v]; failures+=len(bad)
                for n,g,v in bad[:8]:print(be,op,n,'%012o != %012o'%(g,v))
                print(be,op,start,len(cases),'PASS' if not bad else 'FAIL',flush=True)
            assert all(i==images[0] for i in images)
    print('MUL kernel:',len(MUL_KERNEL),'instruction words including return; failures:',failures)
    return bool(failures)


if __name__=='__main__':
    raise SystemExit(main())
