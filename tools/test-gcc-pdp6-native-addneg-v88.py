#!/usr/bin/env python3
"""Exact Type 166 archive ADD/SUB/NEG tests, including noncanonical input.

Decode the physical 71 payload bits into an exact rational, independently
round and wrap the result, and check both ABI archives on both emulators.
All exponent gaps, cancellation, rounding carry and redundant sign variants.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import random
import runpy
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
common = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-abi-v30.py'))
m = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-constants-v74.py'))
audit = common['audit']
B = 1 << 35
N = 1 << 61


def pack(mant, exp, sign):
    n = ((exp & 255) << 62) | mant
    if sign:
        n = -n % (1 << 71)
    h,l = divmod(n,B)
    return h,l|(h&B)


def expected(x):
    if not x:return (0,0)
    neg=x<0;x=abs(x)
    e=x.numerator.bit_length()-x.denominator.bit_length()+1
    if x<m['power'](e-1):e-=1
    q=x*m['power'](62-e);n,r=divmod(q.numerator,q.denominator)
    if 2*r>q.denominator or (2*r==q.denominator and n&1):n+=1
    if n==2*N:n//=2;e+=1
    return pack(n,e+128,neg)


def carry_pairs():
    # Near-halfway results after a carry forces one additional right
    # shift. The old portable encoder discarded the sticky bit here.
    for gap in range(1,60):
        for mant in (2*N-4,2*N-2):
            for delta in (-1,0,1,2,3):
                b=N+(1<<gap)+delta
                for sign in (0,1):
                    # Test both same-sign addition and opposite-sign
                    # subtraction with the exact same magnitude sum.
                    a=pack(mant,129,sign)
                    yield a,pack(b,129-gap,sign)
                    yield a,pack(b,129-gap,1-sign)


def cancellation_pairs():
    # The unnormalized operand may have an exponent dozens of bits
    # larger than the other operand, yet nearly equal numerical value.
    # Alignment before normalization loses meaningful cancellation bits.
    for bit in range(61):
        for exp in (61-bit,129,255):
            for delta in (-1,0,1):
                for sign in (0,1):
                    a=pack(1<<bit,exp,sign)
                    # The delta=-1 encoding is deliberately
                    # unnormalized, immediately below the power.
                    f=exp-(61-bit)
                    b=pack(N+delta,f,sign)
                    c=pack(N+delta,f,1-sign)
                    yield a,b;yield b,a;yield a,c;yield c,a


def pairs():
    rng=random.Random(16688)
    # Every possible exponent gap with both operand orders and all signs.
    for gap in range(256):
        for s,t in ((0,0),(0,1),(1,0),(1,1)):
            a=pack(N+(gap&1),255,s);b=pack(2*N-1,255-gap,t)
            yield a,b;yield b,a
    # Halfway neighbors and cancellation at each limb/exponent seam.
    for gap in (0,1,2,7,8,9,26,27,34,35,36,60,61,62,63,69,70,71,255):
        for e in (max(gap,128),255):
            for i,j in ((0,0),(0,1),(1,0),(1,1),(0,2),(N-1,0),(N-1,N-1),(N-2,N-1)):
                for s,t in ((0,0),(0,1),(1,1)):
                    yield pack(N+i,e,s),pack(N+j,e-gap,t)
    for e in (0,1,127,128,255):
        for f in (0,1,127,128,255):
            for mant in (0,1,2,B-1,B,B+1,N-1,N):
                for s,t in ((0,0),(1,0),(0,1),(1,1)):
                    yield pack(mant,e,s),pack(N,f,t)
    for _ in range(512):
        a,b=[pack(rng.randrange(1,2*N),rng.randrange(256),rng.randrange(2)) for j in range(2)]
        yield a,b
    # Physical zero and redundant-sign variants on exact near ties.
    for a,b in [(pack(N,129,1),pack(N,129,0)),(pack(N+1,129,0),pack(N+1,67,0)),((0,0),pack(N,129,1)),(pack(N,129,1),(0,0))]:
        for k in range(4):yield (a[0],a[1]^(B if k&1 else 0)),(b[0],b[1]^(B if k&2 else 0))


def cases(op,carry_only=False,cancel_only=False):
    if op=='negdf2':
        values={(0,0),(0,B)}
        for e in (0,1,127,128,255):
            for mant in (0,1,2,B-1,B,B+1,N-1,N,N+1,2*N-1):
                for s in (0,1):
                    h,l=pack(mant,e,s);values.add((h,l));values.add((h,l^B))
        rng=random.Random(16689)
        for _ in range(256):values.add(pack(rng.randrange(1,2*N),rng.randrange(256),rng.randrange(2)))
        for a in sorted(values):yield a,expected(-m['decode'](a,62))
    else:
        from itertools import chain
        vectors=carry_pairs() if carry_only else cancellation_pairs() if cancel_only else chain(pairs(),cancellation_pairs())
        for a,b in dict.fromkeys(vectors):
            x,y=m['decode'](a,62),m['decode'](b,62)
            yield a+b,expected(x+y if op=='adddf3' else x-y)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--jobs',type=int,default=8);ap.add_argument('--carry-only',action='store_true',help='check carry/sticky rounding on native or portable ADD/SUB');ap.add_argument('--cancel-only',action='store_true',help='check noncanonical cancellation');ap.add_argument('--portable',action='store_true');args=ap.parse_args();assert not(args.carry_only and args.cancel_only)
    prefix=Path(os.environ['PDP10_PREFIX']).resolve();gcc=prefix/'bin/pdp10-dec-none-gcc'
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-native-addneg-v88.',dir=tmp));print('Evidence:',work,flush=True)
    arch='base' if args.portable else 'pdp6'
    tasks=[];env=dict(os.environ,PDP10_PREFIX=str(prefix));archives={}
    for bits in (71,72):
        abi='-mlong-long-%dbit'%bits;lib=Path(subprocess.check_output([gcc,'-march='+arch,abi,'-print-libgcc-file-name'],env=env,text=True).strip());archives[bits]=audit.archive(lib)
        for op in (('adddf3','subdf3') if args.carry_only or args.cancel_only else ('adddf3','subdf3','negdf2')):
            symbol='__'+op;ar=archives[bits];obj=ar['members'][ar['index'][symbol]]
            assert obj['integer_abi']==bits and len(obj['text'])< (400 if args.carry_only or args.portable else 50 if op=='negdf2' else 200) and not obj['data'] and not obj['bss']
            assert not any(k==2 for _,k,_,_ in obj['symbols'])
            rows=list(cases(op,args.carry_only,args.cancel_only));print(bits,op,'cases',len(rows),'text words',len(obj['text']),flush=True)
            tasks.extend((bits,op,i,rows[i:i+128]) for i in range(0,len(rows),128))
    def run(task):
        bits,op,start,rows=task;symbol='__'+op;sub=work/('%d-%s-%04d'%(bits,op,start));sub.mkdir()
        src=sub/'native-v88.s';src.write_text(common['assembly'](symbol,rows),encoding='ascii');images=[]
        ar=archives[bits];abi='-mlong-long-%dbit'%bits
        for backend in ('aap','simh'):
            out=sub/backend;p=subprocess.run([prefix/'bin/p10run','--machine','pdp6','--emulator',backend,'--mode','deposit','--exec-mode','step','--step-limit','3000000','--timeout','40','--gcc-extra',abi,'--gcc-extra','-march='+arch,'--workdir',out,'--name','guest','--expect','__test_exit=0','--expect','fail_id=0',ROOT/'support/crt0-upstream-v1.s',src],env=env,capture_output=True,text=True,timeout=60)
            (sub/(backend+'.log')).write_text(p.stdout+p.stderr)
            if p.returncode:print('FAIL',sub,backend,p.stderr,flush=True);return 0
            roots=[audit.object_data(audit.words(f)) for f in sorted(out.glob('p10run-*.dobj'))];objs,selected,defs=audit.resolve(roots,{'libgcc':ar});assert selected==[('libgcc',ar['index'][symbol])],selected
            tw,dw,bw,addr,image=audit.replay_image(objs,defs,0o1000);actual={name:int(a,8) for name,a in (line.split() for line in (out/'guest.map').read_text().splitlines())};w=audit.words(out/'guest.dxr')
            assert actual==addr and w[2]>>18==tw and w[1]>>18==tw+dw and w[1]&audit.HALF==bw and list(w[3:3+tw+dw])==image
            assert audit.replay_entry(objs,addr,0o1000,tw+dw)==0o1000
            images.append(w)
        assert images[0]==images[1]
        return 2*len(rows)
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:results=list(ex.map(run,tasks))
    print('Paired batches:',sum(bool(r) for r in results),'/',len(tasks),'direct calls:',sum(results),'PASS',flush=True)
    return int(not all(results))


if __name__=='__main__':raise SystemExit(main())
