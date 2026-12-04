#!/usr/bin/env python3
"""Check real GCC small aligned block selection, with optional isolation baseline."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT/'tests/semantic/regression/gcc-pdp6-blt-crossover-v59.c'


def compile_source(prefix, work, name, arch, tune, opt, bits):
    out = work/(name+'.s')
    gcc = prefix/'bin/pdp10-dec-none-gcc'
    flags = ['-march='+arch,'-mtune='+tune,'-'+opt,'-mlong-long-%dbit'%bits]
    subprocess.run([gcc,'-S',*flags,'-o',out,SRC],check=True,timeout=60)
    return out.read_bytes()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--baseline-prefix',type=Path)
    args = ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX'])
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-blt-selection-v59.',dir=tmp))
    print('Evidence:',work,flush=True)
    checks=0
    for arch in ('166','base'):
        for opt in ('O2','Os'):
            for bits in (71,72):
                name='%s-%s-%d'%(arch,opt,bits)
                asm=compile_source(prefix,work,name,arch,'166',opt,bits).decode('ascii')
                for op in ('copy','zero','fill'):
                    for address in ('direct','indexed'):
                        for n in range(1,9):
                            symbol='%s_%s_%d'%(op,address,n)
                            body=re.search(r'^'+symbol+r':\n(.*?)(?=^\s*\.globl|^\s*\.data|\Z)',asm,re.M|re.S)
                            assert body,(name,symbol)
                            blt=bool(re.search(r'^\s*blt\s',body[1],re.M))
                            assert blt==(n>=(2 if op=='copy' else 5)),(name,symbol,body[1])
                            checks+=1
                print(name,'48 function selections PASS',flush=True)
    print(checks,'function-selection assertions',flush=True)
    if args.baseline_prefix:
        comparisons=0
        for arch,tune,opt in [('166','166','O0'),('base','166','O0'),('ka10','ka10','O2'),('ka10','ka10','Os')]:
            for bits in (71,72):
                name='%s-%s-%d'%(arch,opt,bits)
                a=compile_source(args.baseline_prefix,work,'old-'+name,arch,tune,opt,bits)
                b=compile_source(prefix,work,'new-'+name,arch,tune,opt,bits)
                assert a==b,name
                comparisons+=1
        print(comparisons,'unoptimized/KA10 exact assembly controls',flush=True)


if __name__=='__main__':main()
