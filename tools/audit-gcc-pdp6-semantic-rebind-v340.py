#!/usr/bin/env python3
"""Rebind six remaining v261 semantic printer families, not classifications.

Require unchanged pattern bodies and exact printer/encoded observations.
Retain execution only for identical complete images and verified logs.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
R = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-semantic-reprint-v261.py'))
G = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
B = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-boolean-memory-v256.py'))
sha, require, C = R['sha'], R['require'], G['C']


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('prefix', 'work', 'output'):
        p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin=prefix/'bin';cc=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    def load(f,h):
        require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    live=load(M/'PDP6-GCC-PHASE-G-HOST-HALFWORD-20261208-V339.json','92e0b10708bd682d667b3f0acebac0ff9e95c610d86d1f259d34cb8bacf2e152')
    def bind():
        for k,h in live['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
        for k,h in live['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
    bind()
    v261=load(M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json','a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986')
    prior=load(M/'PDP6-GCC-SEMANTIC-REPRINT-20261207-V261.json',v261['manifests']['PDP6-GCC-SEMANTIC-REPRINT-20261207-V261.json'])
    oldinv=load(M/'PDP6-GCC-MD-INVENTORY-20261207-V252.json',v261['manifest_sha256']['PDP6-GCC-MD-INVENTORY-20261207-V252.json'])
    newinv=load(Path.home()/'tmp/gcc-phase-g-install-v333.1wHs0Pd0/inventory-v333.json','5a9e6e0a0ddc5d393dba3d073b088399153519db3efcfc73806bf45c29e1e8f8')
    require(newinv['cc1_sha256']==sha(cc),'inventory cc1')
    def defs(i):return {g['code']:d for d in i['definitions'] for g in d.get('generated',[])}
    olddefs,newdefs=defs(oldinv),defs(newinv)
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH','SIMH_PDP6','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    def run(cmd,log,cwd=None):
        with log.open('wb') as f:subprocess.run(cmd,cwd=cwd,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=300)
    jobs=[];guests=[];paths=[];refs={}
    for fam,anchor in prior['reports'].items():
        if fam=='halfword':continue
        parent=load(M/anchor['checkpoint'],anchor['checkpoint_sha256']);ref=load(M/anchor['report'],anchor['sha256']);base=Path(parent['private_work'])/R['SPECS'][fam][3];refs[fam]=ref
        require(ref['cc1_sha256']=='07e94c59a8589bc089b6f218e5aec012ddb28127d85f7c92cdc98d0600fe3864','historical compiler')
        keys=[(r['code'],r['alternative']) for r in ref.get('proofs',[])] or ref.get('paths',[]) or ([(274,0)] if fam=='xor' else [])
        for code,alt in keys:
            require(olddefs[code]['sha256']==newdefs[code]['sha256'],'definition changed '+str(code));require(any(t['index']==alt for t in newdefs[code]['alternatives']),'alternative missing');paths.append(dict(family=fam,code=code,alternative=alt,definition_sha256=newdefs[code]['sha256']))
        for pr in ref['profiles']:
            if fam=='xor' and not pr['profile'].startswith('new-'):continue
            jobs.append((fam,base,pr))
        for r in ref.get('guests',[]):
            if fam=='xor' and not r['profile'].startswith('new-'):continue
            guests.append((fam,base,r))
    require(len(jobs)==24 and len(paths)==66,'profile/proof domain')
    print('Bound 66 unchanged historical alternative witnesses',flush=True)
    def printer(j):
        fam,base,pr=j;n=pr['profile'];src=base/n;d=w/'printer'/fam/n;d.mkdir(parents=True)
        for name,key in (('probe.gdb','script_sha256'),('seed.s','seed_sha256'),('printer.s','printer_sha256'),('probe.dobj','object_sha256'),('gdb.log','log_sha256')):
            if pr.get(key) is not None:require(sha(src/name)==pr[key],'old artifact '+str(src/name))
        for name in ('probe.gdb','seed.c'):(d/name).write_bytes((src/name).read_bytes())
        run(['gdb','-nx','-batch','-x','probe.gdb',cc],d/'gdb.log',d)
        log=(d/'gdb.log').read_text();obs=R['cases'](log);require('exited normally' in log and 'Python Exception' not in log and obs==R['cases']((src/'gdb.log').read_text()),'recognizer delta '+fam+'/'+n)
        require(sha(d/'seed.s')==pr['seed_sha256'],'seed delta '+fam+'/'+n)
        count=sum(l.startswith('CASE ') for l in obs);require(count==pr.get('printer_cases',len(pr.get('observed',[]))) and count>0,'count')
        if 'printer_sha256' in pr:
            require(sha(d/'printer.s')==pr['printer_sha256'],'printer delta '+fam+'/'+n)
            if pr.get('object_sha256'):
                (d/'wrapped.s').write_bytes(b'.text\n'+(d/'printer.s').read_bytes());run([bin/'das','-c','-o',d/'probe.dobj',d/'wrapped.s'],d/'as.log');require(sha(d/'probe.dobj')==pr['object_sha256'],'encoding delta '+fam+'/'+n)
        print('PASS printer',fam,n,count,flush=True)
        return dict(family=fam,profile=n,cases=count,log_sha256=sha(d/'gdb.log'),printer_sha256=pr.get('printer_sha256'),object_sha256=pr.get('object_sha256'))
    with ThreadPoolExecutor(max_workers=2) as pool:profiles=list(pool.map(printer,jobs))
    require(sum(r['cases'] for r in profiles)==2952,'strict extent')
    for k,h in v261['tools_sha256'].items():
        if k in ('pdp6','pdp6-aap-batch-v1','dxrconvert'):require(sha(bin/k)==h,'historical model identity '+k)
    model=refs['boolean']['observer'];base=next(base for fam,base,_ in guests if fam=='boolean');ob=base/'observer'
    for n,h in model['input_sha256'].items():require(sha(ROOT.parent/n)==h,'observer source '+n)
    for n,k in (('apr-batch-core-v1.c','generated_cpu_sha256'),('batch-watch-v202.c','adapter_sha256'),('pdp6-aap-watch-v202','observer_sha256')):require(sha(ob/n)==model[k],'observer identity '+n)
    def cell(j):
        fam,base,r=j;n=r['cell'];src=base/n;d=w/'guest'/fam/n;d.mkdir(parents=True);roots=[src/('%d.dobj'%i) for i in range(len(r['objects']))]
        require([sha(f) for f in roots]==r['objects'] and sha(src/'oracle.s')==r['source_sha256'],'original roots '+n);require(sha(src/'guest.dxr')==r['image_sha256'] and sha(src/'guest.map')==r['map_sha256'],'historical image')
        bits=r['profile'].split('-')[-1];run([bin/'dlink','--integer-abi='+bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots],d/'link.log');addr,link=C['replay'](roots,{},d,(),False);require(all(link[k]==r[k] for k in link),'linked delta '+n)
        G['verify_logs'](src,addr,('aap.log','simh.log'),r['expected'],[r['aap_log_sha256'],r['simh_log_sha256']]);out=dict(family=fam,cell=n,status='IDENTICAL',expected=r['expected'],objects=r['objects'],**link)
        if fam=='boolean':
            trace=src/'watch.log';require(sha(trace)==r['watch_sha256'],'trace identity '+n);B['inspect'](trace,r['intervals']);text=trace.read_text();require('P10RUN_STOP_V1 HALT' in text,'observer stop');require(all('P10RUN_WORD_V1 %d %06o %012o'%(i,addr[name],v) in text for i,(name,v) in enumerate(zip(('__test_exit','fail_id'),r['expected']))),'observer result');out.update(watch_sha256=sha(trace),intervals=r['intervals'])
        return out
    result=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for row in pool.map(cell,guests):
            result.append(row)
            if len(result)%100==0:print('PASS guest identity',len(result),'/',len(guests),flush=True)
    require(len(result)==len(guests)==625,'guest extent');bind()
    report=dict(schema='gcc-pdp6-semantic-rebind-v340',script_sha256=sha(__file__),tool_sha256=live['tool_sha256'],cc1_sha256=sha(cc),paths=paths,profiles=profiles,guests=result,guest_counts=dict(Counter(r['family'] for r in result)),strict_cases=sum(r['cases'] for r in profiles),retained_model_runs=2*len(result),retained_negative_runs=2*sum(r['expected']!=[0,0] for r in result),retained_intervals=sum(r.get('intervals',0) for r in result),fresh_model_runs=0,full_context_complete=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 625 guest identities, 1250 retained model outcomes, 7056 ordered request intervals',flush=True)


if __name__=='__main__':main()
