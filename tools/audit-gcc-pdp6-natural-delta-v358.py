#!/usr/bin/env python3
"""Compare v357 with the qualified private v354 corpus, not older v322.

Retain exact root and image/map results. For changed objects check RH18
preservation at each relocation and link independently at three bases.
Execute only changed images at the established guest base. Record the
additional form keys and exact words without reclassifying patterns.
"""
import argparse
from collections import Counter, defaultdict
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
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-natural-delta-v354.py'))
O,C,F,T,B,require,run,LIB=(V[k] for k in ('O','C','F','T','B','require','run','LIB'))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
PARENT='39837b0706dc46bd27aaa4be11058aaeb7cbe07d217ed8e97a94a3d7c5983ed9'
DELTA='f6bf5922340d892625e555ca6cec2b533ff3897409fd1c834c50682305149d1f'
HALF=0o777777


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','candidate','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,cand,w=(x.resolve() for x in (a.prefix,a.candidate,a.work));w.mkdir()
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    r=load(M/'PDP6-GCC-PHASE-G-CONSTANT-POINTER-20261208-V357.json',PARENT)
    d=load(M/'PDP6-GCC-PHASE-G-CLEAN-DELTA-20261208-V355.json',DELTA)
    old=Path(d['work']);oldp=old/'prefix-v354';prior=load(old/'natural-delta.json',d['reports']['natural-delta.json']);rows=prior['rows'];require(len(rows)==924,'extent')
    h=V['ANCHORS'];p348=load(M/'PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json',h['PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json']);meta={x['cell']:x for x in load(Path(p348['work'])/'linked.json',p348['reports']['linked.json'])['rows']};require(set(meta)=={x['cell'] for x in rows},'cell identities')
    rt=load(M/'PDP6-GCC-PHASE-G-RUNTIME-FORMS-20261208-V345.json',h['PDP6-GCC-PHASE-G-RUNTIME-FORMS-20261208-V345.json']);trace=Path(rt['work'])/'audit/das-trace-v345'
    known=set()
    for name in ('PDP6-GCC-IMAGE-FORMS-20261207-V261.json','PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json','PDP6-GCC-PHASE-G-RUNTIME-LINKED-PRICE-20261208-V347.json'):
        q=load(M/name,h[name]);known.update(tuple(x['form']) for x in q.get('forms',q.get('form_joins',[])))
    known.update(tuple(x['form']) for x in d['additional_form_keys'])
    def bind():
        for k,h in r['installed_sha256'].items():require(sha(prefix/k)==h and sha(cand/k)==(r['candidate_cc1_sha256'] if k.endswith('/cc1') else h) and sha(oldp/k)==(d['clean_cc1_sha256'] if k.endswith('/cc1') else h),'install '+k)
        for k,h in r['tool_sha256'].items():require(sha(prefix/'bin'/k)==sha(cand/'bin'/k)==h,'tool '+k)
        for k,h in prior['support_sha256'].items():require(sha(k)==h,'support '+k)
        require(sha(trace)==rt['trace_binary_sha256'],'DAS observer')
        require(sha(cand.parent/'pdp10.c')==r['candidate_source_sha256'],'candidate source')
    bind();env=dict(os.environ,PDP10_PREFIX=str(cand),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    gcc=cand/'bin/pdp10-dec-none-gcc';require(Path(subprocess.check_output([gcc,'-print-prog-name=cc1'],text=True,env=env).strip()).resolve()==(cand/LIB/'cc1').resolve(),'compiler selection')
    startup=[old/'natural-delta'/k for k in ('crt.dobj','abort.dobj')];start=len(O['object_data'](O['words'](startup[0]))['text']);archives={k.removeprefix(str(LIB)+'/'):O['archive'](prefix/k) for k in r['installed_sha256'] if k.startswith(str(LIB)+'/') and k.endswith('.a')}
    state=dict(state='RUNNING',planned=924,completed=0,passed=0,failed=0,changed=0,pid=os.getpid());B['atomic_json'](w/'status.json',state)
    def task(x):
        n=x['cell'];z=meta[n];s=old/'natural-delta'/n;t=w/n;t.mkdir();row=dict(cell=n,status='FAIL')
        try:
            require(sha(s/'oracle.c')==x['source_sha256'] and sha(s/'oracle.dobj')==x['object_sha256'] and sha(s/'clean.s')==x['assembly_sha256'],'prior root')
            prev=s if x['status']=='FRESH_PASS' else Path(x['prior_artifact']);require(sha(prev/'guest.dxr')==x['image_sha256'] and sha(prev/'guest.map')==x['map_sha256'],'prior image');addr={s:int(v,8) for s,v in (l.split() for l in (prev/'guest.map').read_text().splitlines())};require(C['verify_logs'](prev,addr,0)==x['logs'],'prior results')
            (t/'oracle.c').write_bytes((s/'oracle.c').read_bytes());bits,arch,opt=(z[k] for k in ('bits','arch','opt'));args=['-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-S','oracle.c','-o','oracle.s'];run([gcc,*args],t/'compile.log',t,env);run([cand/'bin/das','-B','-F','-C','-o','oracle.dobj','oracle.s'],t/'assemble.log',t,env);obj=t/'oracle.dobj';oh=sha(obj)
            row.update(source_sha256=x['source_sha256'],assembly_sha256=sha(t/'oracle.s'),object_sha256=oh,old_object_sha256=x['object_sha256'],old_image_sha256=x['image_sha256'],old_map_sha256=x['map_sha256'],old_image_words=x['image_words'],old_steps=x['steps'],root_changed=oh!=x['object_sha256'])
            if oh==x['object_sha256']:
                row.update(status='RETAINED',prior_artifact=str(prev),image_sha256=x['image_sha256'],map_sha256=x['map_sha256'],image_words=x['image_words'],steps=x['steps'],logs=x['logs'],unknown_forms=[],relocation_checks=0);return row
            run([trace,'-B','-F','-C','-o','trace.dobj','oracle.s'],t/'trace.log',t,env);require(sha(t/'trace.dobj')==oh,'observer encoding');o=O['object_data'](O['words'](obj));kinds,_=T['trace'](t/'trace.log',o['text']+o['data']);raw='raw72/' if bits==72 else '';keys=[raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'];arcs={k:archives[k] for k in keys};roots=[startup[0],obj,startup[1]];objects,_,defs=O['resolve']([O['object_data'](O['words'](f)) for f in roots],arcs);relocs=Counter();links=[]
            for base in (0o1000,0o20,0o20000):
                b=t if base==0o1000 else t/('%06o'%base);b.mkdir(exist_ok=True);tw,dw,bw,addresses,image=O['replay_image'](objects,defs,base);require(base+tw+dw+bw<=0o1000000,'address extent');run([cand/'bin/dlink','--integer-abi=%d'%bits,'-b','0%o'%base,'-o',b/'guest.dxr','-M',b/'guest.map',*roots,*[prefix/LIB/k for k in keys]],b/'link.log',b,env);actual=O['words'](b/'guest.dxr');D=C['T']['D'];want=[D['sixbit']('DXR2  ')&~D['MASK'],D['halves'](tw+dw,bw),D['halves'](tw,D['sixbit']('TX2   ')>>18),*image,*([0]*((tw+dw+35)//36))];require(list(actual)==want,'independent linked words '+str(b));require({s:int(v,8) for s,v in (l.split() for l in (b/'guest.map').read_text().splitlines())}==addresses,'independent map '+str(b));data_start=tw+len(objects[0]['data']);rhlocs={(sec,off) for sec,typ,target,off,sym,add in o['relocs'] if typ in (1,2)};lhlocs={(sec,off) for sec,typ,target,off,sym,add in o['relocs'] if typ in (3,4)}
                for sec,off in rhlocs-lhlocs:
                    before=o['text' if sec==1 else 'data'][off];after=image[(start if sec==1 else data_start)+off];require(before>>18==after>>18,'RH18 modified LH');relocs[sec]+=1
                links.append(dict(base=base,image_sha256=sha(b/'guest.dxr'),map_sha256=sha(b/'guest.map')))
                if base==0o1000:
                    addr,link=C['replay'](roots,arcs,b,(),False);forms=F['form_counts'](o,kinds[:len(o['text'])],image[start:start+len(o['text'])],True);unknown=Counter({f:v for f,v in forms.items() if f not in known});sites=defaultdict(Counter);rel={off for sec,typ,target,off,sym,add in o['relocs'] if sec==1}
                    for i,k in enumerate(kinds[:len(o['text'])]):
                        if k=='I':
                            word=image[start+i];f=F['form'](word,i in rel,True)
                            if f in unknown:sites[f]['%012o'%word]+=1
                    row.update(**link,image_words=[tw,dw,bw],unknown_forms=F['pairs'](unknown),unknown_words=[[list(f),sorted(v.items())] for f,v in sorted(sites.items())],trace_sha256=sha(t/'trace.log'))
            row.update(relocation_checks=sum(relocs.values()),relocation_sections=dict(relocs),links=links)
            if row['image_sha256']==x['image_sha256'] and row['map_sha256']==x['map_sha256']:row.update(status='RETAINED_CHANGED_ROOT',steps=x['steps'],logs=x['logs'],prior_artifact=str(prev))
            else:row.update(status='FRESH_PASS',logs=C['execute'](cand/'bin',t,t/'guest.dxr',addr,env,False),steps=int((t/'aap.log').read_text().splitlines()[0].split()[-1]))
        except Exception as e:row.update(status='FAIL',error=str(e),traceback=traceback.format_exc())
        return row
    result=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=4) as pool:
        for x in pool.map(task,rows):
            result.append(x);out.write(json.dumps(x,sort_keys=True)+'\n');out.flush();state.update(completed=len(result),passed=sum(r['status']!='FAIL' for r in result),failed=sum(r['status']=='FAIL' for r in result),changed=sum(r.get('root_changed',False) for r in result));B['atomic_json'](w/'status.json',state)
            if len(result)%25==0 or x['status']=='FAIL':print(state,x.get('error',''),flush=True)
    bind();good=[r for r in result if r['status']!='FAIL'];counts=dict(Counter(r['status'] for r in result));report=dict(schema='gcc-pdp6-natural-delta-v358',parent_sha256=PARENT,baseline_sha256=DELTA,script_sha256=sha(__file__),candidate_cc1_sha256=r['candidate_cc1_sha256'],rows=result,counts=counts,relocation_checks=sum(x['relocation_checks'] for x in good),fresh_model_runs=2*counts.get('FRESH_PASS',0),retained_model_runs=2*(len(good)-counts.get('FRESH_PASS',0)),resident_delta=sum(sum(x['image_words'])-sum(x['old_image_words']) for x in good),steps_delta=sum(x['steps']-x['old_steps'] for x in good),larger_cells=sum(sum(x['image_words'])>sum(x['old_image_words']) for x in good),slower_cells=sum(x['steps']>x['old_steps'] for x in good),classification_changed=False,full_qualification_complete=False)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    state.update(state='COMPLETE' if len(good)==924 else 'REVIEW_REQUIRED',counts=counts,report_sha256=sha(a.output));B['atomic_json'](w/'status.json',state);print(state,flush=True);require(len(good)==924,'delta failures')


if __name__=='__main__':main()
