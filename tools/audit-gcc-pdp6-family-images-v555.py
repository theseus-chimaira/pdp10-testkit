#!/usr/bin/env python3
"""Bind historical result oracles to exact current printer and link images.

Reassemble and relink existing no-library guest sources; no guest sweep.
A changed image or a stale artifact is an explicit unresolved case.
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
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-dynamic-family-v551.py'))
sha,read,require=(V[k] for k in ('sha','read','require'))
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
C=T['C']

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','replay','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p,b,w=arg.prefix.resolve(),arg.replay.resolve(),arg.work.resolve();w.mkdir()
    dep=read(M/'PDP6-GCC-PHASE-G-CURRENT-FAMILY-PRODUCER-20261209-V550.json','e0b6b32ccc10973ec564efc75164ac4586d7b1596b2efa6168944df37c27d837')
    sys=read(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    hist=read(M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json','a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986')
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';ccsha=dep['compiler_sha256']
    def bind():
        require(sha(cc)==ccsha,'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'installed '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
        for k in ('pdp6','pdp6-aap-batch-v1','dxrconvert'):require(sha(p/'bin'/k)==hist['tools_sha256'][k],'model '+k)
    bind()
    a=read(b/'family-v551.json');r=read(b/'range-v553.json')
    require(a['compiler_sha256']==r['compiler_sha256']==ccsha and a['counts']=={'PASS_EXACT':36} and r['counts']=={'PASS_EXACT':26},'replay results')
    require(a['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-dynamic-family-v551.py') and r['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-range-tlzn-rebind-v553.py'),'replay scripts')
    profiles={(x['family'],x['profile']):x for x in a['rows']}
    probes=Counter()
    for (f,n),x in profiles.items():
        d=b/'family-v551'/f/n
        require(sha(d/'gdb.log')==x['log_sha256'] and sha(d/'probe.gdb')==x['script_sha256'],'current probe')
        for z in x['rows']:
            require(z['status']=='EXACT','sequence delta')
            if z['sequence_sha256'] is not None:
                require(sha(d/('seq-%03d.s'%z['index']))==z['sequence_sha256']==z['old_sequence_sha256'],'current sequence')
                probes[z['code']]+=1
    old=read(M/'PDP6-GCC-COMBINED-REPAIR-20261208-V322.json','7514154c1dc11c09669674123834b8bb74754cddb150de10ee500a7169002e9e')
    base=Path(old['private_work']);jobs=[]
    for f,q in a['prior_reports'].items():
        src=Path(q['path']);t=read(src,q['sha256'])
        for g in t['guests']:
            require(g['status']=='PASS' and not g['selected'],'guest prior')
            contexts=[z for z in profiles[f,g['profile']]['rows'] if z['code']==g['code'] and z['sequence_sha256'] is not None and ('index' not in g or g['index']==z['index'])]
            require(contexts,'guest context')
            jobs.append((f,src.with_suffix('')/g['cell'],g,g['profile'].split('-')[1],contexts,False))
    q=read(base/'prior-repairs-v323.json',old['reports']['prior-repairs-v323.json'])
    prior=next(x for x in q['rows'] if x['suite']=='repair-v301')
    t=read(base/'prior-repairs-v323/repair-v301.json',prior['report_sha256'])
    for bits in (71,72):
        rr=next(x for x in r['rows'] if x['cell']=='range-printer-%d'%bits)
        gs=[g for g in t['results'] if g['phase']=='range' and g['bits']==bits]
        # Prior report results are asynchronous. Reuse the original
        # fixture order from the frozen probe, not completion order.
        import ast
        probe=(b/'range-v553/range'/rr['cell']/'probe.gdb').read_text()
        rows=None
        for line in probe.splitlines():
            if 'enumerate([' in line:
                expr=line[line.index('enumerate(')+10:line.rindex(')')]
                try:rows=ast.literal_eval(expr)
                except (ValueError,SyntaxError):continue
                if isinstance(rows,list):break
        # The source contains the exact ordered case list. If the
        # historical fixture layout differs, stop rather than guess.
        require(isinstance(rows,list) and len(rows)==len(gs)==98,'range case order')
        lookup={}
        for i,z in enumerate(rows):lookup.setdefault(json.dumps(z,sort_keys=True),[]).append(i)
        require(sum(map(len,lookup.values()))==98,'range extent')
        for indices in lookup.values():
            require(len({rr['sequences']['seq-%03d.s'%i] for i in indices})==1,'duplicate range sequence delta')
        for g in gs:
            indices=lookup[json.dumps(g['row'],sort_keys=True)];i=indices[0]
            seq=b/'range-v553/range'/rr['cell']/('seq-%03d.s'%i)
            require(sha(seq)==rr['sequences'][seq.name],'range sequence')
            jobs.append(('range',base/'prior-repairs-v323/repair-v301'/g['id'],dict(g,cell=g['id'],code=g['row']['code'],negative=False,checks=g['vectors'],aap_log_sha256=next(z['log_sha256'] for z in g['models'] if z['emulator']=='aap'),simh_log_sha256=next(z['log_sha256'] for z in g['models'] if z['emulator']=='simh')),str(bits),[dict(index=k,sequence_sha256=sha(seq)) for k in indices],True))
    t=read(base/'tlzn-v322.json',old['reports']['tlzn-v322.json'])
    for g in t['results']:
        rr=next(x for x in r['rows'] if x['cell']==g['cell'])
        require(rr['sequences']=={'seq-000.s':g['sequence_sha256']},'TLZN sequence')
        jobs.append(('TLZN',base/'tlzn-v322'/g['cell'],dict(g,code=390,negative=False),str(g['bits']),[dict(index=0,sequence_sha256=g['sequence_sha256'])],False))
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH'):env.pop(k,None)
    crt=w/'crt.dobj';subprocess.run([p/'bin/das','-c','-o',crt,ROOT/'support/crt0-upstream-v1.s'],env=env,check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    crtsha=sha(crt)
    def task(j):
        f,s,g,bits,contexts,isrange=j;d=w/f/g['cell'];d.mkdir(parents=True)
        a=dict(family=f,cell=g['cell'],code=g['code'],negative=g['negative'],checks=g['checks'],status='FAIL')
        try:
            require(g['status']=='PASS','old result')
            for n,k in [('oracle.s','source_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')]:require(sha(s/n)==g[k],'old artifact '+n)
            names=['obj-0-v300.dobj','obj-1-v300.dobj'] if isrange else ['0.dobj','1.dobj']
            require([sha(s/n) for n in names]==g['objects'] and crtsha==g['objects'][0],'old objects/startup')
            root=d/names[1]
            subprocess.run([p/'bin/das','-c','-o',root,s/'oracle.s'],cwd=d,env=env,check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
            require(sha(root)==g['objects'][1],'object delta')
            # Preserve basename of startup for consistent link command.
            startup=d/names[0];os.link(crt,startup)
            subprocess.run([p/'bin/dlink','--integer-abi='+bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',startup,root],cwd=d,env=env,check=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=60)
            require(sha(d/'guest.dxr')==g['image_sha256'] and sha(d/'guest.map')==g['map_sha256'],'link delta')
            _,link=C['replay']([startup,root],{},d,(),False)
            require(link['image_sha256']==g['image_sha256'] and not link['selected'],'independent link')
            a.update(status='PASS_RETAINED',source_sha256=g['source_sha256'],objects=g['objects'],image_sha256=g['image_sha256'],map_sha256=g['map_sha256'],aap_log_sha256=g['aap_log_sha256'],simh_log_sha256=g['simh_log_sha256'],contexts=[z['index'] for z in contexts])
        except Exception as e:a['error']=str(e)
        return a
    rows=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=4) as pool:
        for a in pool.map(task,jobs):
            rows.append(a);out.write(json.dumps(a,sort_keys=True)+'\n');out.flush()
            if len(rows)%100==0 or a['status']!='PASS_RETAINED':print(len(rows),a['family'],a['cell'],a['status'],a.get('error',''),flush=True)
    bind();ok=[r for r in rows if r['status']=='PASS_RETAINED']
    result=dict(schema='gcc-pdp6-family-images-v555',compiler_sha256=ccsha,script_sha256=sha(__file__),replay_sha256=sha(b/'family-v551.json'),range_sha256=sha(b/'range-v553.json'),counts=dict(Counter(r['status'] for r in rows)),rows=rows,retained_model_runs=2*len(ok),negative_model_runs=2*sum(r['negative'] for r in ok),positive_checks=2*sum(r['checks'] for r in ok if not r['negative']),guest_runs=0,qualification_complete=False)
    with arg.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('RESULT',result['counts'],result['retained_model_runs'],result['negative_model_runs'],result['positive_checks'],flush=True)
if __name__=='__main__':main()
