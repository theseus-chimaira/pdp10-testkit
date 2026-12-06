#!/usr/bin/env python3
"""Qualify the shared KCC-private conversion members without changing ABI.

The 71-bit DI member is excluded from raw72 libc. The two optional
36-bit/DF archives are KCC-owned, not GCC compiler-helper substitutes.
Check canonical in-range operands against exact rational conversions,
all preserved accumulators and SP, and actual archive extraction.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import os
from pathlib import Path
import random
import runpy
import sys
import tempfile

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
shared=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-library-abi-v103.py'))
audit=shared['audit']; oracle=shared['oracle']; run=shared['run']; link_and_run=shared['link_and_run']
B=1<<35; WORD=2*B-1
FP36=('__kcc_floatunssisf','__kcc_floatunsidf','__kcc_fixunssfsi',
      '__kcc_fixunsdfsi','__kcc_floatsisf','__kcc_fixsfsi')
SIGNED=('__kcc_floatsidf','__kcc_fixdfsi')
DI=('__kcc_floatdidf','__kcc_fixdfdi')


def integer_words(n,width):
    if width==36:return (n&WORD,)
    h,l=divmod(n%(1<<71),B)
    return h,l|(h&B)


def conversion_rows(symbol):
    rng=random.Random(166104)
    width=71 if symbol in DI else 36
    signed=symbol not in FP36[:4]
    p=27 if symbol.endswith('sf') or 'sfsi' in symbol else 62
    low,high=(-(1<<(width-1)),1<<(width-1)) if signed else (0,1<<width)
    values={0,1,high-1,low}
    for bit in (0,1,25,26,27,34,35,36,60,61,62,69,70):
        for delta in (-1,0,1):
            v=(1<<bit)+delta
            values.update((v,-v))
    values.update(rng.randrange(low,high) for _ in range(64))
    values=sorted(v for v in values if low<=v<high)
    if 'float' in symbol:
        return [(integer_words(n,width),oracle['encode'](Fraction(n),p)) for n in values]
    inputs={oracle['encode'](Fraction(n)+delta,p) for n in values for delta in (Fraction(0),Fraction(1,2),Fraction(-1,2))}
    inputs.discard(None)
    rows=[]
    for bits in sorted(inputs):
        x=oracle['decode'](bits,p);n=int(x)
        # Do not test out-of-domain unsigned negative or signed overflow.
        if low<=n<high and (signed or x>=0):rows.append((bits,integer_words(n,width)))
    return rows


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--jobs',type=int,default=8);args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve();bin=prefix/'bin';gcc=bin/'pdp10-dec-none-gcc';env=dict(os.environ,PDP10_PREFIX=str(prefix))
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-conversion-archives-v104.',dir=tmp));print('Evidence:',work,flush=True)
    directory=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/freestanding';raw=directory.parent/'raw72/freestanding';kcc=prefix/'lib/kcc/freestanding'
    names={'signed':'libp10fp36-signed-df-pdp6-v1.a','fp36':'libp10fp36-pdp6-v1.a','libc':'libp10c-v2.a'}
    paths={k:directory/n for k,n in names.items()};arcs={k:audit.archive(p) for k,p in paths.items()}
    for key,syms in (('signed',SIGNED),('fp36',FP36),('libc',DI)):
        ar=arcs[key];assert set(s for s in ar['index'] if s.startswith('__kcc_'))==set(syms)
        assert len({ar['index'][s] for s in syms})==1
        obj=ar['members'][ar['index'][syms[0]]];assert not obj['integer_abi'] and not obj['data'] and not obj['bss']
        assert paths[key].read_bytes()==(kcc/names[key]).read_bytes()
        print(key,len(obj['text']),'words',','.join(syms),flush=True)
    assert {s for s,k,_,_ in arcs['signed']['members'][arcs['signed']['index'][SIGNED[0]]]['symbols'] if k==2}=={'__kcc_fixunsdfsi','__kcc_floatunsidf'}
    assert not any(s.startswith('__kcc_') for s in audit.archive(raw/names['libc'])['index'])
    assert all(not (raw/names[k]).exists() for k in ('fp36','signed'))
    libs={}
    for arch in ('base','pdp6'):
        for bits in (71,72):
            lib=Path(run([gcc,'-march='+arch,'-mlong-long-%dbit'%bits,'-print-libgcc-file-name'],work/('lib-%s-%d.log'%(arch,bits)),env));libs[arch,bits]=lib
            assert not any(s.startswith('__kcc_') for s in audit.archive(lib)['index'])
    crt=work/'crt-v104.dobj';run([bin/'das','-F','-C','-O',crt,ROOT/'support/crt0-upstream-v1.s'],work/'crt.log',env)
    tasks=[]
    for key,syms in (('signed',SIGNED),('fp36',FP36),('libc',DI)):
        for sym in syms:
            rows=conversion_rows(sym);print(sym,len(rows),'vectors',flush=True)
            for i in range(0,len(rows),64):
                batch=rows[i:i+64];s=work/('%s-%03d-v104.s'%(sym,i));s.write_text(shared['common']['assembly'](sym,batch),encoding='ascii')
                obj=s.with_suffix('.dobj');run([bin/'das','-F','-C','-O',obj,s],obj.with_suffix('.log'),env)
                for arch in ('base','pdp6'):tasks.append((key,sym,i,arch,obj,len(batch)))
    def task(t):
        key,sym,i,arch,obj,n=t;d=work/('%s-%03d-%s'%(sym,i,arch));d.mkdir()
        # Native71 private KCC calls only. No raw72 retagging or aliasing.
        p={**paths,'libgcc':libs[arch,71]};required=[(key,sym)]
        if key=='signed':required.append(('fp36','__kcc_fixunsdfsi' if 'fix' in sym else '__kcc_floatunsidf'))
        link_and_run(bin,d,[crt,obj],p,required,71,env)
        return n*2
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:results=list(ex.map(task,tasks))
    print('PASS',len(results),'links,',2*len(results),'guest runs,',sum(results),'exact calls',flush=True)


if __name__=='__main__':main()
