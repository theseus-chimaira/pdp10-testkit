#!/usr/bin/env python3
"""Retain the already-qualified v334/v336 historical no-library guests.

Only relink exact roots; printer observations, operand classifications,
source identities and execution outcomes are inherited from their anchored
reports. No repeated assembly or emulator execution is needed.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
B=runpy.run_path(str(ROOT/'tools/run-gcc-pdp6-phase-g-batch-v335.py'))
G=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-tail-v309.py'))
D=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-dynamic-guests-v336.py'))
sha,require=B['sha'],B['require']
C=G['C']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','install-report','work','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin=prefix/'bin'
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(f.read_text())
    ins=load(a.install_report,'da782a33cd083b5924cf52c9b3b265ca799c506edcef079a52182c27024f6108')
    def bind():
        for k,h in ins['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
        for k,h in ins['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
    bind()
    v334=load(B['MANIFEST'],B['MANIFEST_SHA']);v336=load(M/'PDP6-GCC-PHASE-G-DYNAMIC-20261208-V336.json','bcdaf30974cfd56788de84208e13decfea05c388de5de5d5f5625608fda33627')
    s=load(Path(v334['work'])/'guests.json',v334['reports']['guests.json']);d=load(Path(v336['work'])/'dynamic-guests.json',v336['reports']['dynamic-guests.json']);jobs=[]
    focused=load(M/'PDP6-GCC-STATIC-SOURCE-REBIND-20261207-V295.json','c1080c0d9f03018dd574a0b00b0712116c675186375f32a66edfc0e94a0bda3b');fbase=Path(focused['private_work'])
    for r in s['rows']:
        domain,family,cell=(r[k] for k in ('domain','family','cell'))
        old=(Path.home()/'tmp'/V['SPECS'][family][1]/cell) if domain=='tail' else fbase/family/cell
        bits=72 if '-72-' in cell else 71
        # All original v334 guest names include their ABI, except the
        # historical divide groups, whose root objects carry the ABI.
        roots=[old/('%d.dobj'%i) for i in range(len(r['object_sha256']))]
        if family=='div':
            tagged={G['O']['object_data'](G['O']['words'](f))['integer_abi'] for f in roots}-{0}
            if tagged:require(len(tagged)==1,'divide ABI');bits=tagged.pop()
        jobs.append(('static',domain+'/'+family+'/'+cell,old,roots,r['object_sha256'],bits,r))
    parents={}
    for ver,name,h in ((297,'DYNAMIC-REBIND','7fab1666ec0d228730b97837ab5f9c74f4be9d41426035b6f58ab981dbbd4994'),(298,'DYNAMIC-LENGTH-STACK','647322e0c0c8192952b840775f9d9485c1f9d899158836903384f99ee38385ac')):
        parents[ver]=load(M/('PDP6-GCC-%s-20261207-V%d.json'%(name,ver)),h)
    origins={}
    for name,ver,_ in D['SPECS']:
        parent=parents[ver];f=Path(parent['private_work'])/name;r=load(f,parent['reports'][name]);origins.update({(name,g['cell']):(f.with_suffix('')/g['cell'],g) for g in r.get('guests',r.get('rows'))})
    for r in d['rows']:
        name,cell=r['report'],r['cell'];old,g=origins[name,cell];bits=int(g['profile'].split('-')[-1]);roots=[old/('%d.dobj'%i) for i in range(len(r['objects']))];jobs.append(('dynamic',name+'/'+cell,old,roots,r['objects'],bits,r))
    require(Counter(j[0] for j in jobs)=={'static':586,'dynamic':68},'guest domain')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH'):env.pop(k,None)
    def task(j):
        domain,n,old,roots,hashes,bits,r=j;require([sha(f) for f in roots]==hashes,'root identity '+n);require(sha(old/'guest.dxr')==r['image_sha256'] and sha(old/'guest.map')==r['map_sha256'],'prior image '+n);out=w/domain/n;out.mkdir(parents=True)
        with (out/'link.log').open('wb') as log:subprocess.run([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',out/'guest.dxr','-M',out/'guest.map',*roots],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        addr,link=C['replay'](roots,{},out,(),False);require(not link['selected'] and link['image_sha256']==r['image_sha256'] and link['map_sha256']==r['map_sha256'],'link delta '+n);G['verify_logs'](old,addr,('aap.log','simh.log'),r['expected'],[r['aap_log_sha256'],r['simh_log_sha256']]);return dict(domain=domain,cell=n,status='IDENTICAL',expected=r['expected'],objects=hashes,**link)
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(task,jobs))
    bind();report=dict(schema='gcc-pdp6-historical-links-v338',script_sha256=sha(__file__),install_sha256=sha(a.install_report),counts=dict(Counter(r['domain'] for r in rows)),rows=rows,retained_model_runs=2*len(rows),fresh_model_runs=0)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 654 exact historical guest links; 1308 retained outcomes',flush=True)

if __name__=='__main__':main()
