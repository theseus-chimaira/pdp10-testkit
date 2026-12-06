#!/usr/bin/env python3
"""Type 166 two-limb normalized division and rounded 54/62-bit magnitudes.

The hardware DIV estimates a radix-2**35 quotient digit, and MUL plus
at most two corrections yields the exact digit and remainder. The
full magnitude quotient uses two digits and round-to-nearest-even.
No host floating-point arithmetic, or target memory temporaries.
"""
import argparse
import importlib.util
import os
from pathlib import Path
import random
import sys
import tempfile

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('limbs_v67', Path(__file__).with_name('test-pdp6-df-limbs-v67.py'))
limbs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(limbs)
base = limbs.base
B, MASK = limbs.RADIX, limbs.MASK

# AC1:2 remainder < AC3:4 divisor; AC3 >= B/2. Result AC7 = digit,
# AC1:2 = new remainder. AC10:12 scratch. Each limb is unsigned 35
# bits. The quotient estimate cannot be too small; because the high
# divisor limb is normalized it exceeds the true digit by at most 2.
DIGIT = (
    'digit:',
    ' move 7,1', ' move 010,2', ' camge 7,3', ' jrst dhw',
    # rhi == dhi: DIV would overflow; clamp the estimate to B-1.
    ' move 7,[0377777777777]', ' add 010,3', ' jrst dprod',
    'dhw:', ' div 7,3',
    # Subtract qhat * low divisor limb from rhat*B. The high
    # remainder is signed until correction is complete.
    'dprod:', ' move 011,7', ' mul 011,4', ' sub 010,011',
    ' movn 2,012', ' jumpe 2,dtest', ' subi 010,1', ' tlz 2,0400000',
    'dtest:', ' jumpge 010,ddone',
    # qhat too large: add divisor once, propagate the base-B carry.
    ' subi 7,1', ' add 2,4', ' tlze 2,0400000', ' addi 010,1',
    ' add 010,3', ' jrst dtest',
    'ddone:', ' move 1,010', ' popj 017,0',
)

# AC1:2 and AC3:4 normalized to bit 69 (both positive, at least B**2/2).
# AC5:6 return magnitude in the original alignment. AC13 returns
# exponent correction (0 or 1, plus a possible rounding carry).
# Input low 8 (p=62) or 16 (p=54) bits are zero, so halving is exact.
# The quotient is normalized to [.5,1) before taking two radix digits.
DIV_QUOT = (
    'divmag:', ' setz 013,0', ' camge 1,3', ' jrst dstart',
    ' camg 1,3', ' caml 2,4', ' jrst dhalf', ' jrst dstart',
    'dhalf:', ' ashc 1,-1', ' movei 013,1',
    'dstart:', ' pushj 017,digit', ' move 5,7',
    ' pushj 017,digit', ' move 6,7',
    # Rounding at the requested precision, P=54 or 62. The fixture
    # specializes the two constants; the instruction count is the same.
    ' move 7,6', ' andi 7,GUARDMASK', ' trze 6,GUARDMASK', ' jrst drem',
    ' jrst dreturn',
    'drem:', ' cail 7,HALF', ' jrst dcheck', ' jrst dreturn',
    'dcheck:', ' caie 7,HALF', ' jrst dup', ' ior 1,2', ' jumpn 1,dup',
    ' trnn 6,ULP', ' jrst dreturn',
    'dup:', ' addi 6,ULP', ' tlze 6,0400000', ' addi 5,1',
    ' tlzn 5,0400000', ' jrst dreturn', ' move 5,[0200000000000]',
    ' addi 013,1',
    'dreturn:', ' popj 017,0',
)


def words(code):
    return sum(bool(x.strip()) and not x.endswith(':') for x in code)


def digit_vectors():
    rng=random.Random(166680)
    for dh in (B//2,B//2+1,B-2,B-1):
        for dl in (0,1,B//2,B-2,B-1):
            d=dh*B+dl
            for r in (0,1,d//2,d-2,d-1,(dh-1)*B+MASK,dh*B-1):
                if 0<=r<d:
                    yield r,d
    # Include deliberately selected estimates needing two corrections.
    found=0
    for _ in range(100000):
        dh=rng.randrange(B//2,B); dl=rng.randrange(B); d=dh*B+dl
        r=rng.randrange(d); q=(r*B)//d; qhat=min(MASK,r//dh)
        if qhat-q==2:
            yield r,d
            found+=1
            if found==16:
                break
    assert found==16
    for _ in range(128):
        d=rng.randrange(B*B//2,B*B); yield rng.randrange(d),d


def quotient_vectors(p):
    pad=70-p; lo=1<<(p-1); hi=(1<<p)-1
    vals=(lo,lo+1,lo+2,lo+3,3<<(p-2),hi-2,hi-1,hi)
    for a in vals:
        for b in vals:
            yield a<<pad,b<<pad
    rng=random.Random(166680+p)
    for _ in range(128):
        yield rng.randrange(lo,hi+1)<<pad,rng.randrange(lo,hi+1)<<pad


def expected_quot(a,b,p):
    e=int(a>=b)
    q,r=divmod(a<<(p-e),b)
    if 2*r>b or (2*r==b and q&1):
        q+=1
    if q==1<<p:
        q>>=1; e+=1
    n=q<<(70-p)
    return n>>35,n&MASK,e


def fixture(work, cases, p):
    code=['.text','.globl __start']; data=['.data']; labels=[]; expected=[]
    for i,(a,b) in enumerate(cases):
        for tag,n in [('a',a),('b',b)]:
            data += ['%s%d: .word 0%012o'%(tag,i,n>>35),'.word 0%012o'%(n&MASK)]
        if p:
            values=expected_quot(a,b,p)
        else:
            q,r=divmod(a*B,b); values=(q,r>>35,r&MASK)
        for j,value in enumerate(values):
            n='r%d_%d'%(i,j); labels.append(n); code.append('.globl '+n); data.append(n+': .word -1'); expected.append(value)
    data += ['stack: .word 0','.word 0','.word 0','.word 0']
    code += ['__start:',' move 017,[0777774,,stack-1]']
    for i,_ in enumerate(cases):
        code += [' move 1,a%d'%i,' move 2,a%d+1'%i,' move 3,b%d'%i,' move 4,b%d+1'%i]
        code += [' pushj 017,'+('divmag' if p else 'digit')]
        code += [' movem %s,r%d_%d'%(reg,i,j) for j,reg in enumerate(('5','6','013') if p else ('7','1','2'))]
    code += [' jrst 4,0']+list(DIGIT)
    if p:
        # 16 guard bits fit in the 18-bit immediate halfword.
        for line in DIV_QUOT:
            for k,v in [('GUARDMASK',(1<<(70-p))-1),('HALF',1<<(69-p)),('ULP',1<<(70-p))]:
                line=line.replace(k,'0%o'%v)
            code.append(line)
    src=work/'digit-v68.s'; src.write_text('\n'.join(code+data)+'\n',encoding='ascii')
    return src,labels,expected


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--backend',choices=('aap','simh','both'),default='both'); args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']); tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp'); tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='pdp6-df-digit-v68.',dir=tmp)); print('Evidence:',work,flush=True)
    backends=('aap','simh') if args.backend=='both' else (args.backend,); fails=0
    for p,vs in [(0,list(digit_vectors())),(54,list(quotient_vectors(54))),(62,list(quotient_vectors(62)))]:
        count={be:0 for be in backends}
        for start in range(0,len(vs),24):
            cases=vs[start:start+24]; sub=work/('%02d-%03d'%(p,start)); sub.mkdir(); src,labels,want=fixture(sub,cases,p); images=[]
            for be in backends:
                got,image=base.run(sub,src,labels,be,prefix); images.append(image)
                bad=[(n,got[n],v) for n,v in zip(labels,want) if got[n]!=v]; fails+=len(bad); count[be]+=len(cases)-len({int(n[1:].split('_')[0]) for n,_,_ in bad})
                for n,g,v in bad[:5]:print(be,p,start,n,'%012o != %012o'%(g,v),flush=True)
            assert all(i==images[0] for i in images)
        print('Precision',p,'cases',len(vs),'pass',count,flush=True)
    print('Digit:',words(DIGIT),'instructions; quotient:',words(DIV_QUOT),'additional; failures:',fails)
    return bool(fails)


if __name__=='__main__':
    raise SystemExit(main())
