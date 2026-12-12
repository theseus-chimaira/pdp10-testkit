#!/usr/bin/env python3
"""Bind v429's natural corpus to exact linked images and retained costs.

Assemble the actual frozen v432 compiler output, independently resolve
archive members and reconstruct the image/map with the original linker
oracle. Retain ordinary emulator results only after exact identity.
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
O,C,LIB,require,run= (V[k] for k in ('O','C','LIB','require','run'))
ANCHORS={
 'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json':'b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042',
 'PDP6-GCC-PHASE-G-WIDE-COEFFICIENT-20261209-V443.json':'c6b4ee3fd0fb001e1344bbbe8a2f0b4d68ccdd6e086e02d5d5506b5c3b362bd7',
 'PDP6-GCC-PHASE-G-POINTER-SELECTION-20261208-V360.json':'0cf0c1b69599c60e23374669164f2f36763bb1fa445722f3c1062ad0eeb4f950',
 'PDP6-GCC-PHASE-G-CLEAN-CONTEXT-20261208-V364.json':'32337c783672fbc4c05d3fdf545520fd2c59f9c73eaeb9de27b2f7e1d40d41e5',
 'PDP6-GCC-PHASE-G-CORPUS-COST-20261208-V366.json':'eef4b8ba1532b3774b495be7cf8e3ea0584d70e7451855a2324a3099163a71a4',
 'PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json':'09100713f01779bcf3957eac764445de827ed6cc250bba1d71da006c7bc6f41c',
}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p,h):
    require(sha(p)==h,'anchor '+str(p));return json.loads(Path(p).read_text())
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();p=a.prefix.resolve();w=a.work.resolve();w.mkdir()
    sys,cur,sel,clean,cost,nat=[load(M/n,h) for n,h in ANCHORS.items()]
    b=Path(cur['work']);cw=Path(clean['work'])
    cc=p/LIB/'cc1'
    def bind():
        require(sha(cc)==sys['compiler_sha256'],'compiler')
        for k,h in sys['files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
    bind()
    cp=load(b/'corpus-v432.json',cur['reports']['corpus']['sha256'])
    current={x['cell']:x for x in cp['rows'] if x['domain']=='natural'}
    selected=load(Path(sel['work'])/'selection.json',sel['reports']['selection.json'])
    prior={x['cell']:x for x in selected['rows']}
    ctx=load(cw/'context-v362.json',clean['reports']['context-v362.json'])
    old={x['cell']:x for x in ctx['rows'] if x['domain']=='natural'}
    meta={x['cell']:x for x in load(Path(nat['work'])/'linked.json',nat['reports']['linked.json'])['rows']}
    oldcost=load(cw/'cost-v366.json',cost['report_sha256'])
    costs={x['cell']:x for x in oldcost['rows']}
    require(len(current)==len(prior)==len(old)==len(meta)==len(costs)==924 and set(current)==set(prior)==set(old)==set(meta)==set(costs),'extent')
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    arcs={}
    for bits in (71,72):
        for arch in ('base','pdp6'):
            raw='raw72/' if bits==72 else ''
            keys=[raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a']
            for k in keys:
                if k not in arcs:
                    f=p/LIB/k;require(sha(f)==sha(cw/'prefix-v361'/LIB/k),'historical archive '+k);arcs[k]=O['archive'](f)
    for n,f in [('crt','crt0-upstream-v1.s'),('abort','abort-v1.s')]:
        run([p/'bin/das','-F','-C','-O',w/(n+'.dobj'),ROOT/'support'/f],w/(n+'.log'),w,env)
    def task(n):
        d=w/n;d.mkdir();r=dict(cell=n,status='FAIL')
        try:
            q=current[n];s=prior[n];t=old[n];z=meta[n];c=costs[n];src=b/'corpus-v432/audit/natural'/n
            require(q['status']=='PASS' and sha(src/'oracle.c')==q['source_sha256']==s['source_sha256']==t['source_sha256'],'source')
            require(sha(src/'system.s')==q['assembly_sha256']['system'],'current assembly')
            run([p/'bin/das','-B','-F','-C','-o',d/'oracle.dobj',src/'system.s'],d/'assemble.log',d,env)
            require(sha(d/'oracle.dobj')==t['object_sha256']==s['object_sha256']==c['current_object_sha256'],'current root')
            raw='raw72/' if z['bits']==72 else ''
            keys=[raw+'freestanding/libp10c-v2.a',('pdp6/' if z['arch']=='pdp6' else '')+raw+'libgcc.a']
            roots=[w/'crt.dobj',d/'oracle.dobj',w/'abort.dobj']
            run([p/'bin/dlink','--integer-abi=%d'%z['bits'],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,*[p/LIB/k for k in keys]],d/'link.log',d,env)
            addr,link=C['replay'](roots,{k:arcs[k] for k in keys},d,(),False)
            require(link['image_sha256']==s['image_sha256']==c['new_image_sha256'] and link['map_sha256']==s['map_sha256']==c['new_map_sha256'],'image/map')
            art=Path(s['prior_artifact'])
            require(sha(art/'guest.dxr')==link['image_sha256'] and sha(art/'guest.map')==link['map_sha256'],'executed image')
            logs=C['verify_logs'](art,addr,0);require(logs==s['logs'],'model logs')
            words=O['words'](d/'guest.dxr');tot,bss=words[1]>>18,words[1]&0o777777;text=words[2]>>18
            sizes=[text,tot-text,bss];steps=int((art/'aap.log').read_text().splitlines()[0].split()[-1])
            require(sizes==c['new_words'] and steps==c['new_steps'],'cost')
            r.update(status='PASS',source_sha256=q['source_sha256'],assembly_sha256=q['assembly_sha256']['system'],object_sha256=s['object_sha256'],**link,logs=logs,image_words=sizes,steps=steps,words_delta=c['words_delta'],steps_delta=c['steps_delta'])
        except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
        return r
    rows=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=3) as pool:
        for r in pool.map(task,sorted(current)):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if len(rows)%50==0 or r['status']!='PASS':print(len(rows),r['cell'],r['status'],r.get('error',''),flush=True)
    bind();ok=[r for r in rows if r['status']=='PASS']
    result=dict(schema='gcc-pdp6-natural-link-rebind-v450',parents=ANCHORS,compiler_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,counts=dict(Counter(r['status'] for r in rows)),retained_model_runs=2*len(ok),resident_words=sum(sum(r['image_words']) for r in ok),aap_steps=sum(r['steps'] for r in ok),words_delta=sum(r['words_delta'] for r in ok),steps_delta=sum(r['steps_delta'] for r in ok),full_cost_complete=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',result['counts'],result['resident_words'],result['aap_steps'],flush=True)
    require(len(ok)==924,'link failures')
if __name__=='__main__':main()
