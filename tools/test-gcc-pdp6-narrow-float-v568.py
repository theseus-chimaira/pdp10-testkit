#!/usr/bin/env python3
"""Replay the already-qualified V225 narrow float regression on V531.

Four MD definitions are outside the original 508-row integer/lowering
queue. Keep their existing independent oracle and sequence timing
domain, with explicit current compiler, tool and object identities.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import json
import os
from pathlib import Path
import re
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-narrow-float-v225.py'))
C,L,sha,require,guest=(V[k] for k in ('C','L','sha','require','guest'))

def read(p,h):
    require(sha(p)==h,'anchor '+str(p))
    return json.loads(p.read_text())

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p=arg.prefix.resolve();w=arg.work.resolve();w.mkdir()
    dep=read(M/'PDP6-GCC-PHASE-G-STATIC-FIELD-POLICY-20261209-V561.json','ff788ec534a0828c946b467117858161fc01c009afc18af756c2ffbf0f28fc44')
    sys=read(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    old=read(M/'PDP6-GCC-NARROW-FLOAT-REGRESSION-20261206-V225.json','0782d0ecaa17237a0f01f9440f8b35c4328efd012de2641ba325e996f67e1f91')
    price=read(M/'PDP6-GCC-NARROW-FLOAT-PRICE-20261206-V225.json','34b450f0f5d6f0e3ee86ad831859ec7b161ebb1cb8962b689e1ab65fdd9b51d2')
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';ccsha=dep['compiler_sha256']
    def bind():
        require(sha(cc)==ccsha,'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
    bind()
    price_sources={}
    for k,h in price['source_sha256'].items():
        f=ROOT.parent/k
        if f.is_file():price_sources[k]=dict(expected=h,current=sha(f),exact=sha(f)==h)
        else:price_sources[k]=dict(expected=h,exact=False)
    require(price_sources['pdp10-gcc/gcc/config/pdp10/pdp6-inline-float-prices-v225.h']['exact'],'price header')
    src=w/'narrow-v225.c';src.write_text(V['SOURCE'],encoding='ascii')
    require(sha(src)==old['source_sha256'],'source oracle')
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(k,None)
    jobs=[r for r in old['rows'] if r['version']=='new']
    require(len(jobs)==16,'profile extent')
    def task(r):
        arch,bits,opt=(r[k] for k in ('arch','bits','opt'));d=w/('%s-%d-%s'%(arch,bits,opt));d.mkdir()
        asm=d/'narrow.s'
        L['run']([p/'bin/pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-S',src,'-o',asm],d/'compile.log',env)
        txt=asm.read_text().lower()
        require(not re.findall(r'^\s*fadri\s',txt,re.M),'wrong PDP6 opcode')
        require(len(re.findall(r'^\s*fadr\s',txt,re.M))==4 and len(re.findall(r'^\s*fadr\s+[^,]+,\[0\]',txt,re.M))==2,'narrow FP family')
        harness=d/'oracle.s';harness.write_text(V['assembly'](opt=='O2'),encoding='ascii')
        require(sha(harness)==r['oracle_sha256'],'oracle identity')
        objects=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',asm,harness)):
            o=d/('%d.dobj'%i);L['run']([p/'bin/das','-F','-C','-O',o,s],d/('%d-as.log'%i),env);objects.append(o)
        L['run']([p/'bin/dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env)
        addr,link=C['replay'](objects,{},d,(),False)
        out=guest(p/'bin',d,addr,env,(0,0),False)
        checks=len(list(V['cases']()));require(checks==r['checks'],'oracle extent')
        z=dict(cell=d.name,status='PASS',arch=arch,bits=bits,opt=opt,checks=checks,assembly_sha256=sha(asm),object_sha256=sha(objects[1]),oracle_sha256=sha(harness),historical_assembly_identical=sha(asm)==r['assembly_sha256'],historical_object_identical=sha(objects[1])==r['object_sha256'],**link,**out)
        print('PASS',d.name,checks,'old object identical',z['historical_object_identical'],flush=True)
        return z
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(task,jobs))
    bind()
    out=dict(schema='gcc-pdp6-narrow-float-v568',compiler_sha256=ccsha,script_sha256=sha(Path(__file__)),source_sha256=sha(src),prior_sha256=sha(M/'PDP6-GCC-NARROW-FLOAT-REGRESSION-20261206-V225.json'),price_sha256=sha(M/'PDP6-GCC-NARROW-FLOAT-PRICE-20261206-V225.json'),price_sources=price_sources,rows=rows,counts=dict(Counter(r['status'] for r in rows)),model_runs=2*len(rows),checks=2*sum(r['checks'] for r in rows),historical_object_identities=sum(r['historical_object_identical'] for r in rows),source_complete=False)
    with arg.output.open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',out['counts'],out['model_runs'],out['checks'],out['historical_object_identities'],flush=True)
if __name__=='__main__':main()
