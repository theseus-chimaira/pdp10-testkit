#!/usr/bin/env python3
"""Matched ADD/SUB/NEG profile of actual native and portable members.

Use exact rational expected results, a common call/control sequence,
and the v87 stack sentinel and AAP V2 timing convention.
"""
import argparse
import os
from pathlib import Path
import runpy
import sys
import tempfile

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
profile=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-native-profile-v87.py'))
math=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-native-addneg-v88.py'))
N=math['N'];pack=math['pack'];expected=math['expected'];decode=math['m']['decode']
SENTINEL=profile['SENTINEL'];SAVED=tuple(range(8,15))


def cases(op):
    pairs=[((N,129,0),(N,129,0)),((N+1,129,0),(N,129,1)),
           ((2*N-1,129,0),(2*N-1,129,0)),((N+3,129,1),(N+1,129,1)),
           ((N,129,0),(2*N-1,128,1)),((N+1,129,0),(N,67,0)),
           ((N+2,129,0),(N,67,0)),((N+3,129,1),(N+1,67,0)),
           ((N+12345,129,0),(2*N-1,94,0)),((N+1,129,0),(N+3,59,1)),
           ((N,0,1),(N,255,0)),((0,0,0),(N,129,1))]
    for a,b in pairs:
        aw,bw=pack(*a),pack(*b);x,y=decode(aw,62),decode(bw,62)
        if op=='negdf2':yield aw,expected(-x)
        else:yield aw+bw,expected(x+y if op=='adddf3' else x-y)


def fixture(work,op,kind):
    rows=list(cases(op));text=['.text','.globl __start','__start:',' move 017,[0777600,,stack-1]'];data=['.data'];code=[];labels=[];want=[]
    for i,(args,result) in enumerate(rows):
        for ac in SAVED:text.append(' movei %o,0%o'%(ac,0o700+ac))
        for ac,v in enumerate(args,1):text.append(' move %o,[0%012o]'%(ac,v))
        symbol='__'+op
        if kind=='control':
            symbol='control%d'%i
            code += [symbol+':',' move 1,[0%012o]'%result[0],' move 2,[0%012o]'%result[1],' popj 017,0']
        text += [' pushj 017,'+symbol,' movem 1,r%d_0'%i,' movem 2,r%d_1'%i,' setz 7,0']
        for ac in SAVED:text += [' caie %o,0%o'%(ac,0o700+ac),' movei 7,1']
        text += [' came 017,[0777600,,stack-1]',' movei 7,1',' movem 7,r%d_2'%i]
        for j,v in enumerate(result+(0,)):
            label='r%d_%d'%(i,j);labels.append(label);want.append(v);data += ['.globl '+label,label+': .word -1']
    text+=[' jrst 4,0']+code
    stacklabels=['stack%d'%i for i in range(128)];data+=['stack:']
    for name in stacklabels:data+=['.globl '+name,name+': .word 0%012o'%SENTINEL]
    src=work/'profile-v89.s';src.write_text('\n'.join(text+data)+'\n',encoding='ascii')
    return src,labels,want,stacklabels,len(rows)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--baseline-prefix',type=Path);args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve();baseline=(args.baseline_prefix or prefix).resolve();tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-addneg-profile-v89.',dir=tmp));print('Evidence:',work,flush=True)
    for bits in (71,72):
        for op in ('adddf3','subdf3','negdf2'):
            results={}
            for kind,p in (('native',prefix),('portable',baseline),('control',prefix)):
                sub=work/('%d-%s-%s'%(bits,op,kind));sub.mkdir();results[kind]=profile['run'](p,sub,op,kind,bits,fixture_fn=fixture)
            ci,ct,ch,n=results['control']
            for kind in ('native','portable'):
                i,t,h,n2=results[kind];assert n==n2
                ticks=t-ct+n*(2*8471+10240+6670);ins=i-ci+4*n
                print(bits,op,kind,'calls',n,'instructions',ins,'ticks',ticks,'average',ticks//n,'stack words written',h,flush=True)
    return 0


if __name__=='__main__':raise SystemExit(main())
