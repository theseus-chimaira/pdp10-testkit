#!/usr/bin/env python3
"""Qualify actual Type 166 libgcc MUL/DIV members, not prototype code.

Exact integer/rational oracle, normalized and noncanonical 62-bit
fractions, exponent wrap,
zero-divisor policy, both continuation sign states, both integer ABIs.
Verify callee saves, SP and actual archive extraction/link replay.
"""
import argparse
from itertools import chain
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import random
import re
import runpy
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
proto = runpy.run_path(str(ROOT/'tools/test-pdp6-df-rounded-v69.py'))
common = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-abi-v30.py'))
constant = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-constants-v74.py'))
audit = common['audit']
B = 1 << 35


def cases(op):
    rows = []
    for a,b in proto['vectors'](62):
        rows.append((proto['pack'](*a,62)+proto['pack'](*b,62),proto['expected'](op,a,b,62)))
    rng = random.Random(16686)
    for _ in range(512):
        a,b = [(rng.randrange(1<<61,1<<62),rng.randrange(256),rng.randrange(2)) for j in range(2)]
        rows.append((proto['pack'](*a,62)+proto['pack'](*b,62),proto['expected'](op,a,b,62)))
    # Directed near-midpoints from the independent F3 exact oracle.
    for p,k,expr,want in constant['directed_df_cases']():
        if k != 'midpoint-'+op: continue
        a,operator,b = re.fullmatch(r'\((.+)\)([*/])\((.+)\)',expr).groups()
        def words(s):
            sign = -1 if s.startswith('-') else 1
            mant,exp = s.lstrip('-')[2:].split('p')
            return constant['encode'](sign*int(mant,16)*constant['power'](int(exp)),62)
        rows.append((words(a)+words(b),want))
    # Also test all four redundant-sign variants. No change in payload.
    for args,want in rows:
        for variant in (0,1,2,3):
            a,b,c,d=args
            yield (a,b^(B if variant&1 else 0),c,d^(B if variant&2 else 0)),want


def noncanonical_cases(op):
    # Decode physical payload, not the normalized fraction assumed by
    # the original product and quotient algorithms.
    exact = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-native-addneg-v88.py'))
    pack,expected,decode = exact['pack'],exact['expected'],constant['decode']
    n=1<<61; rng=random.Random(16692)
    pairs=[]
    for bit in range(62):
        for exp in (0,129,255):
            for sign in (0,1):
                a=pack(1<<bit,exp,sign)
                b=pack(n+1,129,1-sign)
                pairs.extend(((a,b),(b,a),(a,a)))
    for exp in (0,1,128,255):
        for sign in (0,1):
            for mant in (0,1,2,B-1,B,B+1,n-1):
                a=pack(mant,exp,sign);b=pack(n,129,0)
                pairs.extend(((a,b),(b,a)))
    pairs.extend(((a,b) for a in ((0,0),(0,B),(B,0),(B,B)) for b in ((0,0),pack(n,129,0))))
    for _ in range(256):
        a,b=[pack(rng.randrange(1<<rng.randrange(62)),rng.randrange(256),rng.randrange(2)) for j in range(2)]
        pairs.append((a,b))
    for a,b in dict.fromkeys(pairs):
        x,y=decode(a,62),decode(b,62)
        want=expected(x*y if op=='mul' else x/y if y else constant['Fraction'](0))
        for variant in (0,1,2,3):
            yield (a[0],a[1]^(B if variant&1 else 0),b[0],b[1]^(B if variant&2 else 0)),want


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--jobs',type=int,default=8);ap.add_argument('--noncanonical',action='store_true',help='run only the noncanonical matrix');ap.add_argument('--canonical',action='store_true',help='run only the original canonical matrix');ap.add_argument('--portable',action='store_true',help='allow the larger portable members');args=ap.parse_args();assert not(args.canonical and args.noncanonical)
    prefix=Path(os.environ['PDP10_PREFIX']).resolve();gcc=prefix/'bin/pdp10-dec-none-gcc'
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-native-muldiv-v86.',dir=tmp));print('Evidence:',work,flush=True)
    arch='base' if args.portable else 'pdp6'
    tasks=[];env=dict(os.environ,PDP10_PREFIX=str(prefix));archives={}
    for bits in (71,72):
        abi='-mlong-long-%dbit'%bits;lib=Path(subprocess.check_output([gcc,'-march='+arch,abi,'-print-libgcc-file-name'],env=env,text=True).strip());archives[bits]=audit.archive(lib)
        for op in ('mul','div'):
            symbol='__'+op+'df3';ar=archives[bits];obj=ar['members'][ar['index'][symbol]]
            assert obj['integer_abi']==bits and len(obj['text'])<(400 if args.portable else 150) and not obj['data'] and not obj['bss']
            assert not any(k==2 for _,k,_,_ in obj['symbols'])
            rows=list(noncanonical_cases(op) if args.noncanonical else cases(op) if args.canonical else chain(cases(op),noncanonical_cases(op)));print(bits,op,'cases',len(rows),'text words',len(obj['text']),flush=True)
            tasks.extend((bits,op,i,rows[i:i+128]) for i in range(0,len(rows),128))
    def run(task):
        bits,op,start,rows=task;symbol='__'+op+'df3';sub=work/('%d-%s-%04d'%(bits,op,start));sub.mkdir()
        src=sub/'native-v86.s';src.write_text(common['assembly'](symbol,rows),encoding='ascii');images=[]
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
