#!/usr/bin/env python3
"""Check the cost-aware canonical local pointer specialization.

Every O0 object must match v354; optimized objects must match v358.
Exact identity permits reuse of prior semantic and linked image evidence.
A mismatch requires review rather than silently accepting a new object.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-natural-delta-v358.py'))
require,run,B,LIB=(V[k] for k in ('require','run','B','LIB'))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
CC1='48c501b113b387eec4bec240edcfffb40ae2b81bd27c097f516266366213f0f8'
SOURCE='15ab4444412dac8b4a81130bb9bf6120a3259823c3d30afbe5a9edfa3eb87107'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','candidate','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,cand,w=(x.resolve() for x in (a.prefix,a.candidate,a.work));w.mkdir()
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    m=load(M/'PDP6-GCC-PHASE-G-CONSTANT-POINTER-20261208-V357.json',V['PARENT']);d=load(M/'PDP6-GCC-PHASE-G-CLEAN-DELTA-20261208-V355.json',V['DELTA']);old=Path(d['work']);prev=load(old/'natural-delta.json',d['reports']['natural-delta.json']);v358=Path.home()/'tmp/gcc-phase-g-natural-delta-v358-r2.EwUZoN7H';new=load(v358/'delta.json','a5f11d3c9687606b9e97aba76187f9d67d7ea56c04c1dc30c22b93f5728ab127');require(new['counts']=={'RETAINED':792,'FRESH_PASS':132},'prior completion');newrows={x['cell']:x for x in new['rows']};p348=load(M/'PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json','09100713f01779bcf3957eac764445de827ed6cc250bba1d71da006c7bc6f41c');meta={x['cell']:x for x in load(Path(p348['work'])/'linked.json',p348['reports']['linked.json'])['rows']};require(len(meta)==len(newrows)==len(prev['rows'])==924,'extent')
    def bind():
        for k,h in m['installed_sha256'].items():require(sha(prefix/k)==h and sha(cand/k)==(CC1 if k.endswith('/cc1') else h),'install '+k)
        for k,h in m['tool_sha256'].items():require(sha(prefix/'bin'/k)==sha(cand/'bin'/k)==h,'tool '+k)
        for k,h in prev['support_sha256'].items():require(sha(k)==h,'support '+k)
        require(sha(cand.parent/'pdp10.c')==SOURCE,'candidate source')
    bind();env=dict(os.environ,PDP10_PREFIX=str(cand),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    gcc=cand/'bin/pdp10-dec-none-gcc';require(Path(subprocess.check_output([gcc,'-print-prog-name=cc1'],text=True,env=env).strip()).resolve()==(cand/LIB/'cc1').resolve(),'compiler selection')
    state=dict(state='RUNNING',planned=924,completed=0,passed=0,failed=0,pid=os.getpid());B['atomic_json'](w/'status.json',state)
    def task(x):
        n=x['cell'];z=meta[n];y=newrows[n];bits,arch,opt=(z[k] for k in ('bits','arch','opt'));s=old/'natural-delta'/n;ref=x if opt=='O0' else y;refdir=s if opt=='O0' else v358/'audit'/n;asm='clean.s' if opt=='O0' else 'oracle.s';t=w/n;t.mkdir();require(sha(s/'oracle.c')==x['source_sha256']==y['source_sha256'],'source');require(sha(refdir/'oracle.dobj')==ref['object_sha256'] and sha(refdir/asm)==ref['assembly_sha256'],'reference object/assembly');(t/'oracle.c').write_bytes((s/'oracle.c').read_bytes());args=['-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-S','oracle.c','-o','oracle.s'];run([gcc,*args],t/'compile.log',t,env);run([cand/'bin/das','-B','-F','-C','-o','oracle.dobj','oracle.s'],t/'assemble.log',t,env);oh=sha(t/'oracle.dobj');ah=sha(t/'oracle.s');exact=oh==ref['object_sha256'];row=dict(cell=n,opt=opt,status='PASS_IDENTICAL' if exact else 'REVIEW_REQUIRED',source_sha256=x['source_sha256'],object_sha256=oh,assembly_sha256=ah,reference_object_sha256=ref['object_sha256'],reference_assembly_sha256=ref['assembly_sha256'],assembly_identical=ah==ref['assembly_sha256'],reference='v354' if opt=='O0' else 'v358',resident_delta=sum(ref['image_words'])-sum(x['image_words']) if exact else None,steps_delta=ref['steps']-x['steps'] if exact else None,image_sha256=ref['image_sha256'] if exact else None,map_sha256=ref['map_sha256'] if exact else None,logs=ref['logs'] if exact else None)
        if exact:
            # Current installed startup and archive inputs are unchanged.
            if opt=='O0':art=s if x['status']=='FRESH_PASS' else Path(x['prior_artifact'])
            else:art=refdir if y['status']=='FRESH_PASS' else Path(y['prior_artifact'])
            require(sha(art/'guest.dxr')==ref['image_sha256'] and sha(art/'guest.map')==ref['map_sha256'],'reference image');addr={s:int(v,8) for s,v in (l.split() for l in (art/'guest.map').read_text().splitlines())};require(V['C']['verify_logs'](art,addr,0)==ref['logs'],'reference results');row['prior_artifact']=str(art)
        return row
    rows=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=4) as pool:
        for x in pool.map(task,prev['rows']):
            rows.append(x);out.write(json.dumps(x,sort_keys=True)+'\n');out.flush();state.update(completed=len(rows),passed=sum(r['status']=='PASS_IDENTICAL' for r in rows),failed=sum(r['status']!='PASS_IDENTICAL' for r in rows));B['atomic_json'](w/'status.json',state)
            if len(rows)%50==0 or x['status']!='PASS_IDENTICAL':print(state,x['cell'],flush=True)
    bind();ok=[r for r in rows if r['status']=='PASS_IDENTICAL'];counts=dict(Counter(r['status'] for r in rows));report=dict(schema='gcc-pdp6-pointer-selection-v359',parent_sha256=V['PARENT'],baseline_sha256=V['DELTA'],v358_sha256=sha(v358/'delta.json'),script_sha256=sha(__file__),candidate_cc1_sha256=CC1,candidate_source_sha256=SOURCE,rows=rows,counts=counts,reference_counts=dict(Counter(r['reference'] for r in ok)),retained_model_runs=2*len(ok),resident_delta=sum(r['resident_delta'] for r in ok),steps_delta=sum(r['steps_delta'] for r in ok),larger_cells=sum(r['resident_delta']>0 for r in ok),slower_cells=sum(r['steps_delta']>0 for r in ok),classification_changed=False,full_qualification_complete=False)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    state.update(state='COMPLETE' if len(ok)==924 else 'REVIEW_REQUIRED',counts=counts,report_sha256=sha(a.output));B['atomic_json'](w/'status.json',state);print(state,flush=True);require(len(ok)==924,'object mismatch')


if __name__=='__main__':main()
