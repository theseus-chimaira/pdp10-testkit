#!/usr/bin/env python3
"""Packed 54/62-bit double MUL/DIV feasibility, including signed words.

Complete prototypes for canonical operands, modulo exponent wrapping,
round-to-nearest-even, zero and the current zero-divisor policy. Both
precisions use the same two-word format, with 8 low zero bits at p=54.
Guest code preserves the GCC callee-saved ACs and uses no static scratch.
Not installed libgcc members: measure separate and combined prototypes
before selecting the actual native runtime implementation.
"""
import argparse
import importlib.util
import os
from pathlib import Path
import random
import sys
import tempfile

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location('digit_v68', Path(__file__).with_name('test-pdp6-df-digit-v68.py'))
digit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(digit)
limbs, base = digit.limbs, digit.base
B, MASK = digit.B, digit.MASK
WORD = 2*B-1
SAVED = ('010','011','012','013','014','015','016')
ROUND_AT = digit.DIV_QUOT.index(' move 7,6')
ROUND = ('dround:',)+digit.DIV_QUOT[ROUND_AT:]
MUL_ROUND = (
    'mulround:', ' pushj 017,mulmag', ' setz 013,0', ' tlnn 5,1', ' jrst mlow',
    ' move 011,7', ' lsh 011,-023', ' ashc 5,020', ' tlz 7,0777776', ' jrst mrstore',
    'mlow:', ' seto 013,0', ' move 011,7', ' lsh 011,-022', ' ashc 5,021', ' hrrz 7,7',
    'mrstore:', ' ior 6,011', ' move 1,7', ' move 2,010', ' jrst dround',
)
DECODE = (
    'decode:', ' jumpge 1,dpositive', ' movn 2,2', ' tlz 2,0400000',
    ' setcm 1,1', ' skipn 2,2', ' addi 1,1',
    'dpositive:', ' move 7,1', ' lsh 7,-033', ' andi 7,0377', ' tlz 1,0777000', ' popj 017,0',
)


def kernel(op,p):
    code=['.text','.globl proto','proto:']+[' push 017,'+r for r in SAVED]
    code += [' move 014,1',' xor 014,3',' jumpn 1,anotzero',' jumpe 2,zero',
             'anotzero:',' jumpn 3,bnotzero',' jumpe 4,zero','bnotzero:',
             ' pushj 017,decode',' move 015,7',' exch 1,3',' exch 2,4',
             ' pushj 017,decode',' exch 1,3',' exch 2,4']
    if op=='mul':
        code += [' add 015,7',' subi 015,0200',' pushj 017,mulround']
    else:
        code += [' sub 015,7',' addi 015,0200',' ashc 1,010',' ashc 3,010',' pushj 017,divmag']
    code += [' add 015,013',' ashc 5,-010',' andi 015,0377',' lsh 015,033',' ior 5,015',
             ' jumpge 014,retwords',' movn 6,6',' tlz 6,0400000',' setcm 5,5',
             ' skipn 6,6',' addi 5,1',' tlo 6,0400000','retwords:',
             ' move 1,5',' move 2,6',' jrst restore','zero:',' setz 1,0',' setz 2,0',
             'restore:']+[' pop 017,'+r for r in reversed(SAVED)]+[' popj 017,0']
    code += list(DECODE)
    if op=='mul':
        code += ['mulmag:']+[' '+s for s in limbs.MUL_KERNEL]+list(MUL_ROUND)
    else:
        code += list(digit.DIGIT)+list(digit.DIV_QUOT[:ROUND_AT])
    code += list(ROUND)
    for i,line in enumerate(code):
        for k,v in [('GUARDMASK',(1<<(70-p))-1),('HALF',1<<(69-p)),('ULP',1<<(70-p))]:
            line=line.replace(k,'0%o'%v)
        code[i]=line
    return code


def pack(m,e,negative,p):
    if not m:
        return 0,0
    bits=((e&255)<<62)|(m<<(62-p))
    if negative:
        bits=(-bits)% (1<<71)
    h,l=divmod(bits,B)
    return h,l|(h&B)


def expected(op,a,b,p):
    x,e,s=a; y,f,t=b
    if not x or not y:
        return 0,0
    if op=='mul':
        n=x*y; adjust=int(n<1<<(2*p-1)); shift=p-adjust
        q,r=divmod(n,1<<shift); d=1<<shift; exp=e+f-128-adjust
    else:
        adjust=int(x>=y); q,r=divmod(x<<(p-adjust),y); d=y; exp=e-f+128+adjust
    if 2*r>d or (2*r==d and q&1):
        q+=1
    if q==1<<p:
        q>>=1; exp+=1
    return pack(q,exp,s^t,p)


def vectors(p):
    lo=1<<(p-1); hi=(1<<p)-1
    vals=(lo,lo+1,lo+2,lo+3,3<<(p-2),hi-2,hi-1,hi)
    for i,x in enumerate(vals):
        for j,y in enumerate(vals):
            for s,t in ((0,0),(0,1),(1,0),(1,1)):
                yield (x,129,s),(y,129,t)
    for e,f in ((0,0),(0,255),(255,0),(255,255),(1,254),(254,1),(128,128)):
        for s,t in ((0,0),(0,1),(1,0),(1,1)):
            yield (lo+1,e,s),(hi,f,t)
    for a,b in (((0,0,0),(lo,129,0)),((lo,129,0),(0,0,0)),((0,0,0),(0,0,0))):
        yield a,b
    # Halfway and sticky cases derived from the exact product grid.
    mid=1<<((p-2)//2)
    for x,y in ((lo+mid,lo+mid),(lo+mid,lo+3*mid),(3<<(p-2),(3<<(p-2))+2),(3<<(p-2),(3<<(p-2))+6)):
        for delta in (-1,0,1):
            yield (x,129,0),(y+delta,129,1)
    rng=random.Random(166690+p)
    for _ in range(128):
        yield (rng.randrange(lo,hi+1),rng.randrange(256),rng.randrange(2)),(rng.randrange(lo,hi+1),rng.randrange(256),rng.randrange(2))


def fixture(work,op,p,cases):
    text=['.text','.globl __start']; data=['.data']; labels=[]; expected_words=[]
    for i,(a,b) in enumerate(cases):
        for tag,v in [('a',a),('b',b)]:
            h,l=pack(*v,p); data += ['%s%d: .word 0%012o'%(tag,i,h),'.word 0%012o'%l]
        for j,v in enumerate(expected(op,a,b,p)+(0,)):
            n='r%d_%d'%(i,j); labels.append(n); text.append('.globl '+n); data.append(n+': .word -1'); expected_words.append(v)
    data += ['stack: .word 0']+['.word 0']*15
    text += ['__start:',' move 017,[0777760,,stack-1]']
    for i,_ in enumerate(cases):
        text += [' movei %s,0%o'%(r,0o700+int(r,8)) for r in SAVED]
        text += [' move 1,a%d'%i,' move 2,a%d+1'%i,' move 3,b%d'%i,' move 4,b%d+1'%i,' pushj 017,proto',
                 ' movem 1,r%d_0'%i,' movem 2,r%d_1'%i,' setz 7,0']
        for r in SAVED:
            text += [' caie %s,0%o'%(r,0o700+int(r,8)),' movei 7,1']
        text += [' came 017,[0777760,,stack-1]',' movei 7,1',' movem 7,r%d_2'%i]
    text += [' jrst 4,0']+kernel(op,p)+data
    src=work/'rounded-v69.s'; src.write_text('\n'.join(text)+'\n',encoding='ascii')
    return src,labels,expected_words


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('--backend',choices=('aap','simh','both'),default='both'); args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']); tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp'); tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='pdp6-df-rounded-v69.',dir=tmp)); print('Evidence:',work,flush=True)
    backends=('aap','simh') if args.backend=='both' else (args.backend,); fails=0
    for p in (54,62):
        for op in ('mul','div'):
            vs=list(vectors(p)); count={be:0 for be in backends}
            for start in range(0,len(vs),16):
                cases=vs[start:start+16]; sub=work/('%s-%d-%03d'%(op,p,start)); sub.mkdir(); src,labels,want=fixture(sub,op,p,cases); images=[]
                for be in backends:
                    got,image=base.run(sub,src,labels,be,prefix); images.append(image)
                    bad=[(n,got[n],v) for n,v in zip(labels,want) if got[n]!=v]; fails+=len(bad); count[be]+=len(cases)-len({int(n[1:].split('_')[0]) for n,_,_ in bad})
                    for n,g,v in bad[:4]:print(be,op,p,start,n,'%012o != %012o'%(g,v),flush=True)
                assert all(i==images[0] for i in images)
            n=digit.words(kernel(op,p))-2 # two assembler directives
            print(op,p,'cases',len(vs),'pass',count,'instruction words',n,flush=True)
    print('Failures:',fails)
    return bool(fails)


if __name__=='__main__':
    raise SystemExit(main())
