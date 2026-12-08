#!/usr/bin/env python3
"""Verify the original compile-time HI-to-QI failure and the repair."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-REBIND-FINAL-20261207-V259.json'
ANCHOR='5bf62ffa4e28faa1a547c7a424350f92b35b972d166c77d684e18da90ea6df7d'
CC='05c90a3705e0bdbd63c1807b64fb9b0f06f4f0a4e0733fd4345a03333b971009'
FIXTURE=ROOT/'tests/semantic/regression/gcc-pdp6-narrow-ice-v260.c'

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args()
    assert sha(PARENT)==ANCHOR
    p=json.loads(PARENT.read_text())
    a.work.mkdir()
    rows=[]
    for tag,prefix,h in (('old',Path(p['private_prefix']),p['cc1_sha256']),('new',a.prefix,CC)):
        cc=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
        assert sha(cc)==h
        for bits in (71,72):
            for arch in ('base','pdp6'):
                d=a.work/('%s-%d-%s'%(tag,bits,arch));d.mkdir()
                (d/'oracle.c').write_bytes(FIXTURE.read_bytes())
                cmd=[str(cc),'-march='+arch,'-mlong-long-%dbit'%bits,'-O0','-std=c99','-quiet','oracle.c','-o','oracle.s']
                r=subprocess.run(cmd,cwd=d,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
                (d/'compile.log').write_bytes(r.stdout)
                if tag=='old':
                    assert r.returncode!=0 and b'Internal compiler error in extract_insn' in r.stdout and b'zero_extract:SI (mem/f:HI' in r.stdout,r.stdout
                else:
                    assert r.returncode==0 and (d/'oracle.s').stat().st_size>0,r.stdout
                rows.append(dict(cell=d.name,compiler=h,returncode=r.returncode,command=cmd,
                                 log_sha256=sha(d/'compile.log'),assembly_sha256=sha(d/'oracle.s') if tag=='new' else None))
    result=dict(schema='gcc-pdp6-narrow-ice-v260',parent_sha256=ANCHOR,cc1_sha256=CC,
                fixture_sha256=sha(FIXTURE),script_sha256=sha(__file__),rows=rows,
                source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 4 original ICEs / 4 repaired compilations')
if __name__=='__main__':main()
