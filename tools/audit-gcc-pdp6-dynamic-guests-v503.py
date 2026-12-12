#!/usr/bin/env python3
"""Reassemble and relink every v335 identity-retained dynamic guest.

Bind prior and current printer witnesses and independently reconstruct
complete images/maps using the live DAS/DLINK tools. Retain historical
execution results only for exact image and model identities.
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
sha,require,load=B['sha'],B['require'],B['read_json']
C=G['C']
PRIOR=None
SPECS=(
 ('signed-storehi-exec-v297-run-v297.json',297,'signed-storehi-length-v275-v297'),
 ('native-reg-exec-v276-run-v297.json',297,'native-reg-length-v276-v297'),
 ('byte-memory-exec-v277-run-v297.json',297,'byte-memory-length-v277-v297'),
 ('stack-r2-v298.json',298,'stack'),
)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','replay','work','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin=prefix/'bin'
    mf=M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json'
    require(sha(mf)=='b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042','system anchor');inst=load(mf)
    dep=M/'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json'
    require(sha(dep)=='fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f','current anchor')
    current_install=load(dep);inst['files']=current_install['installed_files'];inst['compiler_sha256']=current_install['compiler_sha256']
    def bind():
        for k,h in inst['files'].items():require(sha(prefix/k)==h,'installation drift '+k)
        for k,h in inst['tool_sha256'].items():
            if k!='kcc':require(sha(bin/k)==h,'tool drift '+k)
    bind()
    hist=M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json';require(sha(hist)=='a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986','historical model manifest');hist=load(hist)
    for k in ('pdp6','pdp6-aap-batch-v1','dxrconvert'):require(sha(bin/k)==hist['tools_sha256'][k],'model identity '+k)
    current=load(a.replay)
    require(current['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-dynamic-replay-v500.py') and current['cc1_sha256']==inst['compiler_sha256'],'replay binding')
    require(current['counts']=={'PASS':48} and current['cases']==5104 and current['rejects']==80,'replay extent')
    replaydir=a.replay.with_suffix('')
    profiles={(r['family'],r['profile']):r for r in current['rows']};guests={(r['report'],r['cell']):r for r in current['guests']};require(len(profiles)==48 and len(guests)==68,'replay extent')
    for (f,n),r in profiles.items():
        d=replaydir/f/n
        for name,k in (('probe.gdb','script_sha256'),('seed.s','seed_sha256'),('gdb.log','log_sha256')):require(sha(d/name)==r[k],'current profile '+name)
        require({p.name:sha(p) for p in d.glob('seq-*.s')}==r['sequence_sha256'],'current printer sequences')
    parents={}
    for ver,name,h in ((297,'DYNAMIC-REBIND','7fab1666ec0d228730b97837ab5f9c74f4be9d41426035b6f58ab981dbbd4994'),(298,'DYNAMIC-LENGTH-STACK','647322e0c0c8192952b840775f9d9485c1f9d899158836903384f99ee38385ac')):
        f=M/('PDP6-GCC-%s-20261207-V%d.json'%(name,ver));require(sha(f)==h,'historical parent');parents[ver]=load(f)
    jobs=[];oracles={}
    for name,ver,family in SPECS:
        parent=parents[ver];f=Path(parent['private_work'])/name;require(sha(f)==parent['reports'][name],'historical report');report=load(f)
        script={'signed-storehi-length-v275-v297':'test-gcc-pdp6-signed-storehi-exec-v275.py',
                'native-reg-length-v276-v297':'test-gcc-pdp6-native-reg-exec-v276.py',
                'byte-memory-length-v277-v297':'test-gcc-pdp6-byte-memory-exec-v277.py',
                'stack':'test-gcc-pdp6-stack-address-v298.py'}[family]
        oracle=runpy.run_path(str(ROOT/'tools'/script))
        # Historical rebound guest drivers can have a different compiler
        # binding; reconstruct their exact source using the original oracle.
        printer=report if family=='stack' else load(Path(parent['private_work'])/(family+'.json'))
        if family!='stack':require(sha(Path(parent['private_work'])/(family+'.json'))==parent['reports'][family+'.json'],'printer report')
        oracles[name]=(oracle,printer['rows'],family,sha(ROOT/'tools'/script))
        for g in report.get('guests',report.get('rows')):
            q=guests[name,g['cell']];require(q['status']=='RETAINED_IDENTITY' and q['image_sha256']==g['image_sha256'] and q['negative']==g['negative'] and q['checks']==g['checks'],'guest join')
            if 'sequence_sha256' in g:require(g['sequence_sha256'] in profiles[family,g['profile']]['sequence_sha256'].values(),'guest sequence join')
            jobs.append((name,f.with_suffix('')/g['cell'],g))
    require(len(jobs)==68,'guest domain')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH'):env.pop(k,None)
    def task(j):
        name,old,g=j;d=w/name.removesuffix('.json')/g['cell'];d.mkdir(parents=True)
        for f,k in (('oracle.s','source_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):require(sha(old/f)==g[k],'old guest artifact '+f)
        oracle,cases,family,_=oracles[name]
        profile=profiles[family,g['profile']]
        def sequence(i):
            f=replaydir/family/g['profile']/('seq-%03d.s'%i)
            require(sha(f)==profile['sequence_sha256'][f.name],'current sequence')
            return f.read_text()
        if family=='signed-storehi-length-v275-v297':
            i=g['row'];vv=list(oracle['vectors'](cases[i]))
            if g['negative']:vv=vv[:1]
            text=oracle['harness'](sequence(i),vv,g['negative']);n=len(vv)
        else:
            indices=g['indices'] if family!='stack' else [i for i,c in enumerate(cases) if c['code']==g['code'] and c['a']==g['ac']]
            group=[(cases[i],sequence(i)) for i in indices]
            text,n=oracle['harness'](group,g['negative'])
        require(n==g['checks'] and text.encode()==(old/'oracle.s').read_bytes(),'regenerated guest source '+g['cell'])
        (d/'oracle.s').write_text(text)
        roots=[old/('%d.dobj'%i) for i in range(len(g['objects']))];require(len(roots)==2 and not g['selected'] and [sha(p) for p in roots]==g['objects'],'historical roots')
        addr,link=C['replay'](roots,{},old,(),False);expected=[1,1] if g['negative'] else [0,0];G['verify_logs'](old,addr,('aap.log','simh.log'),expected,[g['aap_log_sha256'],g['simh_log_sha256']])
        new=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',d/'oracle.s')):
            obj=d/('%d.dobj'%i)
            with (d/('%d-as.log'%i)).open('wb') as log:subprocess.run([bin/'das','-c','-o',obj,s],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
            new.append(obj)
        require([sha(p) for p in new]==g['objects'],'current assembled roots differ '+g['cell'])
        bits=g['profile'].split('-')[-1];require(bits in ('71','72'),'ABI')
        with (d/'link.log').open('wb') as log:subprocess.run([bin/'dlink','--integer-abi='+bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*new],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        _,cur=C['replay'](new,{},d,(),False);require(cur==link,'live link differs')
        return dict(report=name,cell=g['cell'],expected=expected,checks=g['checks'],objects=g['objects'],**cur,aap_log_sha256=g['aap_log_sha256'],simh_log_sha256=g['simh_log_sha256'],status='RETAINED_IDENTITY')
    with ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(task,jobs))
    bind()
    report=dict(schema='gcc-pdp6-dynamic-guests-v503',script_sha256=sha(__file__),replay_sha256=sha(a.replay),compiler_sha256=inst['compiler_sha256'],oracle_sha256={k:v[3] for k,v in oracles.items()},profiles=48,rows=rows,retained_model_runs=136,negative_model_runs=2*sum(r['expected']!=[0,0] for r in rows),positive_checks=2*sum(r['checks'] for r in rows if r['expected']==[0,0]),fresh_model_runs=0)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',len(rows),'reassembled and relinked guests; 136 retained outcomes',flush=True)

if __name__=='__main__':main()
