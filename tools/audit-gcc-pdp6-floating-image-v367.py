#!/usr/bin/env python3
"""Rebind exact FP translation units to actual current linked guest images.

Use the historical assembler profile and independent link replay. Preserve
historical guest result contracts, including nonzero expected words.
Only exact historical images and maps retain their execution evidence.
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
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-clean-context-v362.py'))
O,C,B,LIB,require,run=(V[k] for k in ('O','C','B','LIB','require','run'))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
ANCHORS={
 'PDP6-GCC-PHASE-G-CLEAN-CONTEXT-20261208-V364.json':'32337c783672fbc4c05d3fdf545520fd2c59f9c73eaeb9de27b2f7e1d40d41e5',
 'PDP6-GCC-PRODUCER-FLOATING-RUNTIME-REBIND-20261207-V307.json':'389b561518d15298077a2a04bd81bb677c8d91a29f429d97727179423cc0dc8b',
 'PDP6-GCC-FLOATING-GRID-20261206-V226.json':'62fe0426dea4aee47ca5ad2c361f6a1c38cc9b6b8e5ad50ad6a315bf503c9862',
}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','candidate','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,cand,w=(x.resolve() for x in (a.prefix,a.candidate,a.work));w.mkdir()
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    clean,prior,grid=[load(M/n,h) for n,h in ANCHORS.items()];cw=Path(clean['work']);ctx=load(cw/'context-v362.json',clean['reports']['context-v362.json']);current={x['cell']:x for x in ctx['rows'] if x['domain']=='floating'};old=load(Path(prior['private_work'])/'floating-runtime-r2-v307.json',prior['reports']['floating-runtime-r2-v307.json']);ref={(x['group'],x['cell']):x for x in old['rows']};require(len(current)==len(ref)==len(grid['rows'])==126,'profile extent')
    def bind():
        for k,h in clean['installed_sha256'].items():require(sha(prefix/k)==h and sha(cand/k)==(clean['candidate_cc1_sha256'] if k.endswith('/cc1') else h),'install '+k)
        for k,h in clean['tool_sha256'].items():require(sha(prefix/'bin'/k)==sha(cand/'bin'/k)==h,'tool '+k)
    bind();env=dict(os.environ,PDP10_PREFIX=str(cand),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    comp=Path.home()/'tmp/gcc-frame-v220.5RpypukQ/gcc-pdp6-composed-cost-v115.zi_7am_r';fold=Path.home()/'tmp/gcc-pdp6-fold-exec-v77.8ypu37me';arcs={k:O['archive'](cand/LIB/k) for k in clean['libgcc_sha256']}
    def task(r):
        group,n=r['group'],r['cell'];key=group+'/'+n;d=w/key;d.mkdir(parents=True);row=dict(cell=key,status='FAIL')
        try:
            q=current[key];z=ref[group,n];require(q['status']=='IDENTICAL' and z['status']=='RETAINED_IDENTITY','prior status');art=(comp if group=='composed' else fold)/n;crt=comp/'crt-v115.s' if group=='composed' else ROOT/'support/crt0-upstream-v1.s';actual=sorted((art/'aap').glob('p10run-*.dobj'));require(len(actual)==len(r['roots'])==z['root_count'],'root extent');compiled={x['name']:x for x in q['compiled']};roots=[];details=[]
            for i,(f,x,y) in enumerate(zip(actual,r['roots'],z['roots'])):
                stem=f.name.split('-',2)[2][:-5];src=crt if i==0 else cw/'context-v362/floating'/key/(stem+'.s');require(sha(src)==x['assembly_sha256']==y['source_sha256'],'assembly identity');require(sha(f)==sha(art/'simh'/f.name)==x['object_sha256']==y['object_sha256'],'historical root');
                if i:require(compiled[stem+'.c']['assembly_sha256']==sha(src),'current assembly')
                o=d/('%02d.dobj'%i);run([cand/'bin/das','-c','-o',o,src],d/('%02d.log'%i),d,env);require(sha(o)==sha(f),'current root');roots.append(o);details.append(dict(assembly_sha256=sha(src),object_sha256=sha(o)))
            lib=('pdp6/' if r['arch']=='pdp6' else '')+('raw72/' if r['bits']==72 else '')+'libgcc.a';run([cand/'bin/dlink','--integer-abi=%d'%r['bits'],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,cand/LIB/lib],d/'link.log',d,env);addr,link=C['replay'](roots,{lib:arcs[lib]},d,(),False);require(link['image_sha256']==r['image_sha256']==z['image_sha256'] and link['map_sha256']==r['map_sha256']==z['map_sha256'],'linked image/map delta');reports={}
            for model,b in r['reports'].items():
                f=art/model;require(sha(f/'guest.dxr')==link['image_sha256'] and sha(f/'guest.map')==link['map_sha256'] and sha(f/'guest.report.txt')==b['report_sha256'],'prior model');report=(f/'guest.report.txt').read_text();require('result=PASS\n' in report and 'rc=0\n' in report and (f/'guest.out').read_text().strip() in report,'prior PASS');reports[model]=b['report_sha256']
            row.update(status='RETAINED_IDENTITY',roots=details,root_count=len(roots),libgcc=lib,**link,report_sha256=reports)
        except Exception as e:row.update(error=str(e),traceback=traceback.format_exc())
        return row
    state=dict(state='RUNNING',planned=126,completed=0,passed=0,failed=0,pid=os.getpid());B['atomic_json'](w/'status.json',state);rows=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        for r in pool.map(task,grid['rows']):
            rows.append(r);state.update(completed=len(rows),passed=sum(x['status']=='RETAINED_IDENTITY' for x in rows),failed=sum(x['status']=='FAIL' for x in rows));B['atomic_json'](w/'status.json',state)
            if len(rows)%12==0 or r['status']=='FAIL':print(state,r['cell'],r.get('error',''),flush=True)
    bind();ok=[r for r in rows if r['status']=='RETAINED_IDENTITY'];out=dict(schema='gcc-pdp6-floating-image-v367',parent_sha256=ANCHORS,script_sha256=sha(__file__),candidate_cc1_sha256=clean['candidate_cc1_sha256'],rows=rows,counts=dict(Counter(x['status'] for x in rows)),root_count=sum(x['root_count'] for x in ok),retained_model_runs=2*len(ok),fresh_model_runs=0,classification_changed=False,full_context_complete=False)
    with a.output.open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    state.update(state='COMPLETE' if len(ok)==126 and out['root_count']==426 else 'REVIEW_REQUIRED',report_sha256=sha(a.output));B['atomic_json'](w/'status.json',state);print(state,flush=True)


if __name__=='__main__':main()
