#!/usr/bin/env python3
"""Rebind exact linked words and bounded policies after MD length repair.

Reassemble each distinct current root, check retained instruction/data
provenance against the identical object words, and independently replay
archive extraction, relocations and images. No guest timing extrapolation.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
F = runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-rebind-v219.py'))
O, T, V, D = (F[k] for k in ('O', 'T', 'V', 'D'))
sha, require = F['sha'], F['require']
PARENT = M/'PDP6-GCC-NARROW-REPAIR-FINAL-20261207-V260.json'


def load(p):
    return json.loads(p.read_text())


def digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(',', ':')).encode('ascii')).hexdigest()


def counts(rows):
    return Counter({tuple(f): n for f,n in rows})


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','runtime-report','natural-work','floating-work','floating-report','host-work','hooks','old-hooks','work','output'):
        ap.add_argument('--'+k,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=4)
    a=ap.parse_args(); w=a.work; w.mkdir(); prior=load(PARENT)
    require(sha(PARENT)=='fa48be6caec9792cd0c385b646be8e76c80c53571bae16d51327ade7c6a46055','v233 anchor')
    ancestry={PARENT.name:sha(PARENT)}
    def bound(final,name):
        f=M/final;q=M/name;require(sha(q)==load(f)['manifests'][name],'manifest '+name);ancestry[final]=sha(f);ancestry[name]=sha(q);return q
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'v233 report '+n);ancestry[n]=h
    nat=load(bound('PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V226.json','PDP6-GCC-NATURAL-REBIND-20261206-V226.json'))
    fp=load(bound('PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V226.json','PDP6-GCC-FLOATING-GRID-20261206-V226.json'))
    hf=bound('PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V221.json','PDP6-GCC-HOST-REBIND-20261206-V221.json.gz')
    host=json.load(gzip.open(hf,'rt'))
    oldforms=load(bound('PDP6-GCC-FLOATING-JOIN-FINAL-20261206-V227.json','PDP6-GCC-FORM-REBIND-20261206-V227.json'))
    hookref=load(bound('PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V226.json','PDP6-GCC-FORM-REBIND-20261206-V226.json'))
    oldhookfile=bound('PDP6-GCC-NARROW-FLOAT-FINAL-20261206-V225.json','PDP6-GCC-NARROW-FLOAT-HOOKS-20261206-V225.json')
    require(sha(a.hooks/'hooks-v116.json')==sha(a.old_hooks/'hooks-v116.json')==sha(oldhookfile),'hook outcomes')
    runtime=load(a.runtime_report);require(runtime['parent_sha256']==sha(PARENT) and runtime['script_sha256']==sha(ROOT/'tools/recheck-gcc-pdp6-runtime-v261.py'),'runtime audit')
    require(runtime['archive_sha256']==prior['archive_sha256'] and runtime['archive_members']==263 and runtime['changed_g3_objects']==0 and runtime['driver_selection']==prior['driver_selection'],'runtime identity')
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';bin=a.prefix/'bin';env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('DAS_SCRATCH','GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(n,None)
    def bind():
        drift={}
        for n,h in prior['source_sha256'].items():
            c=sha(ROOT.parent/n)
            if c==h:continue
            d=prior['retained_source_drift'][n];require(d['retained_sha256']==h,'retained source '+n)
            if 'snapshot' in d:require(sha(Path(d['snapshot']))==h,'snapshot '+n)
            else:
                repo,rel=n.split('/',1);blob=subprocess.check_output(['git','-C',ROOT.parent/repo,'show',d['commit']+':'+rel]);require(hashlib.sha256(blob).hexdigest()==h,'committed source '+n)
            drift[n]=dict(d,current_sha256=c)
        for n,h in prior['tools_sha256'].items():
            if n!='kcc':require(sha(bin/n)==h,'tool '+n)
        for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
        require(sha(lib/'cc1')==prior['driver_selection']['cc1'],'cc1');return drift
    drift=bind();arcs={n:O['archive'](lib/n) for n in prior['archive_sha256']}
    trace=a.host_work/'trace-v221';require(sha(trace)==host['trace_binary_sha256'],'trace binary')
    def traced(p,r):
        require(sha(p)==r['object_sha256'] and sha(p.with_suffix('.trace'))==r['trace_sha256'],'retained trace identity '+str(p))
        obj=O['object_data'](O['words'](p));k,rewrite=T['trace'](p.with_suffix('.trace'),obj['text']+obj['data'])
        require(rewrite==r['rewrites'] and 'I' not in k[len(obj['text']):],'retained trace classes')
        return obj,k[:len(obj['text'])]
    rt={};linked=Counter()
    for i,r in enumerate(host['runtime_rows']):
        key=r['archive'],r['offset'];obj,k=traced(a.host_work/'runtime'/('%03d.dobj'%i),r)
        require(obj==arcs[key[0]]['members'][key[1]],'archive object mismatch '+str(key));rt[key]=(obj,k);linked.update(F['form_counts'](obj,k,obj['text'],False))
    require(len(rt)==263,'runtime domain');print('PASS 263 exact runtime word/trace bindings',flush=True)
    # The v233 plain replays are independently captured without -dp.
    nrpath=M/'PDP6-GCC-NARROW-NATURAL-20261207-V260.json';require(sha(nrpath)==prior['manifests'][nrpath.name],'natural manifest');nr=load(nrpath);require(nr['cc1_sha256']==prior['driver_selection']['cc1'] and nr['identical']==912 and nr['changed']==12,'v236 natural identity');plain={r['cell']:r for r in nr['rows']};require(len(plain)==len(nat['rows'])==924,'natural domain')
    prevpath=M/'PDP6-GCC-REBIND-FINAL-20261207-V259.json'
    require(sha(prevpath)==prior['manifest_sha256'][prevpath.name],'prior checkpoint')
    prev=load(prevpath)
    oldnatural=Path(prev['private_prefix']).parent/'natural-v258'
    changefile=M/'PDP6-GCC-NARROW-NATURAL-REPLAY-20261207-V260.json'
    require(sha(changefile)==prior['manifests'][changefile.name],'delta report')
    delta=load(changefile);changes={r['cell']:r for r in delta['rows']}
    require(len(changes)==12 and set(changes)=={n for n,q in plain.items() if not q['identical']},'delta domain')
    srcs={};cells={}
    for r in nat['rows']:
        n=r['cell'];d=a.natural_work/n;art=Path(r['prior_artifact']);q=plain[n]
        require(sha(d/'oracle.c')==r['source_sha256']==q['source_sha256'] and sha(d/'oracle.s')==q['assembly_sha256'] and r['assembly_sha256']==q['old_assembly_sha256'],'current source/assembly '+n)
        require(q['identical']==(n not in changes),'delta classification')
        for fn,key in (('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):require(sha(art/fn)==r[key],'retained artifact '+n+' '+fn)
        key=r['assembly_sha256'],r['object_sha256'];srcs[key]=(d if q['identical'] else oldnatural/n)/'oracle.s';require(sha(srcs[key])==key[0],'historical assembly');cells[n]=(r,art,key)
    for n in ('crt0-upstream-v1.s','abort-v1.s'):
        src=ROOT/'support'/n;rows=[r for r in host['natural_objects'] if r['assembly_sha256']==sha(src)];require(len(rows)==1,'startup identity');srcs[(sha(src),rows[0]['object_sha256'])]=src
    require(len(srcs)==len(host['natural_objects'])==669,'distinct root domain');(w/'natural').mkdir()
    def rootjob(item):
        i,r=item;key=r['assembly_sha256'],r['object_sha256'];src=srcs[key];out=w/'natural'/('%04d.dobj'%i)
        subprocess.run([bin/'das','-B','-F','-C','-o',out,src],env=env,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=60)
        require(sha(out)==key[1],'current root changed '+str(src));obj,k=traced(a.host_work/'natural'/out.name,r)
        require(obj==O['object_data'](O['words'](out)),'root words');return key,(obj,k)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:nd=dict(ex.map(rootjob,enumerate(host['natural_objects'])))
    start=[next(nd[k] for k in nd if k[0]==sha(ROOT/'support'/n)) for n in ('crt0-upstream-v1.s','abort-v1.s')]
    (w/'changed').mkdir()
    changed_roots={}
    for n,r in sorted(changes.items()):
        src=a.natural_work/n/'oracle.s';art=Path(prior['private_work'])/'natural-replay-v260'/n
        key=r['assembly_sha256'],r['object_sha256']
        require(sha(src)==key[0] and sha(art/'oracle.dobj')==key[1],'changed root identity')
        if key not in changed_roots:
            out=w/'changed'/('%04d.dobj'%len(changed_roots));log=out.with_suffix('.trace')
            subprocess.run([bin/'das','-B','-F','-C','-o',out,src],env=env,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=60)
            require(sha(out)==key[1],'changed root assembly')
            with log.open('wb') as f:subprocess.run([trace,'-B','-F','-C','-o',out,src],env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
            require(sha(out)==key[1],'traced changed root identity')
            o=O['object_data'](O['words'](out));k,rewrite=T['trace'](log,o['text']+o['data'])
            require('I' not in k[len(o['text']):],'instruction in DATA')
            changed_roots[key]=(o,k[:len(o['text'])],dict(object_sha256=key[1],assembly_sha256=key[0],file=str(out.relative_to(w)),trace_sha256=sha(log),rewrites=rewrite))
        for f,k in (('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):require(sha(art/f)==r[k],'changed guest artifact')
    def replay(roots,names,art,known,old=None):
        objs,selected,defs=O['resolve']([x[0] for x in roots],{n:arcs[n] for n in names})
        tw,dw,bw,addr,image=O['replay_image'](objs,defs,0o1000)
        want=[D['sixbit']('DXR2  ')&~D['MASK'],D['halves'](tw+dw,bw),D['halves'](tw,D['sixbit']('TX2   ')>>18),*image,*([0]*((tw+dw+35)//36))]
        require(list(O['words'](art/'guest.dxr'))==want and sha(art/'guest.dxr')==known['image_sha256'],'image replay '+str(art))
        require(addr=={s:int(v,8) for s,v in (l.split() for l in (art/'guest.map').read_text().splitlines())} and sha(art/'guest.map')==known['map_sha256'],'map replay '+str(art))
        require(O['replay_entry'](objs,addr,0o1000,tw+dw)==0o1000 and [list(x) for x in selected]==known['selected'],'entry or archive extraction')
        kinds=[x[1] for x in roots]+[rt[k][1] for k in selected];pos=0;forms=Counter()
        for obj,k in zip(objs,kinds):forms.update(F['form_counts'](obj,k,image[pos:pos+len(k)],True));pos+=len(k)
        require(pos==tw,'linked form extent')
        if old is not None:require(forms==counts(old['forms']) and all(known[k]==old[k] for k in ('image_sha256','map_sha256','selected')),'linked form mismatch '+str(art))
        return forms,dict(image_sha256=known['image_sha256'],map_sha256=known['map_sha256'],selected=known['selected'],forms_sha256=digest(F['pairs'](forms)),linked_words=[tw,dw,bw])
    def naturaljob(old):
        r,art,key=cells[old['cell']];raw='raw72/' if r['bits']==72 else '';names=[raw+'freestanding/libp10c-v2.a',('pdp6/' if r['arch']=='pdp6' else '')+raw+'libgcc.a'];forms,row=replay([start[0],nd[key],start[1]],names,art,r,old)
        n=r['cell']
        if n in changes:
            q=changes[n];newkey=q['assembly_sha256'],q['object_sha256'];newart=Path(prior['private_work'])/'natural-replay-v260'/n
            fresh,newrow=replay([start[0],changed_roots[newkey][:2],start[1]],names,newart,q)
            diff=fresh.copy();diff.subtract(forms)
            return fresh,dict(cell=n,object_sha256=newkey[1],assembly_sha256=newkey[0],aap_log_sha256=q['aap_log_sha256'],simh_log_sha256=q['simh_log_sha256'],changed=True,old_forms_sha256=row['forms_sha256'],form_delta=F['pairs']({k:v for k,v in diff.items() if v}),**newrow)
        return forms,dict(cell=n,object_sha256=key[1],assembly_sha256=key[0],aap_log_sha256=r['aap_log_sha256'],simh_log_sha256=r['simh_log_sha256'],changed=False,**row)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:natural=list(ex.map(naturaljob,host['natural_rows']))
    for forms,_ in natural:linked.update(forms)
    print('PASS 669 historical roots,',len(changed_roots),'new roots; 924 linked image/map replays',flush=True)
    # The corrected v233 FP replay covers 300 TUs. Reassemble all 426
    # actual roots in their historical -c mode, including startup roots.
    fr=load(a.floating_report);require(fr['cc1_sha256']==prior['driver_selection']['cc1'] and fr['parent_sha256']==sha(PARENT) and fr['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-floating-plain-v261.py'),'current FP report');fpplain={(r['group'],r['cell']):r for r in fr['rows']};frefs={(r['group'],r['cell']):r for r in fp['rows']};require(len(frefs)==len(fpplain)==126,'floating domain')
    comp=Path.home()/'tmp/gcc-frame-v220.5RpypukQ/gcc-pdp6-composed-cost-v115.zi_7am_r';fold=Path.home()/'tmp/gcc-pdp6-fold-exec-v77.8ypu37me';(w/'floating').mkdir()
    def fpjob(item):
        i,old=item;key=old['group'],old['cell'];r=frefs[key];q=fpplain[key];require(q['identical'],'floating translation mismatch')
        art=(comp if key[0]=='composed' else fold)/key[1];crt=comp/'crt-v115.s' if key[0]=='composed' else ROOT/'support/crt0-upstream-v1.s';d=w/'floating'/('%03d'%i);d.mkdir();roots=[]
        refs=sorted((art/'aap').glob('p10run-*.dobj'));require(len(refs)==len(old['roots'])==len(r['roots']),'FP roots')
        compiled={v['name']:v for v in q['compiled']};require(len(compiled)==len(r['compiled']),'FP TUs')
        for j,(ref,ro) in enumerate(zip(refs,old['roots'])):
            stem=ref.name.split('-',2)[2][:-5];src=crt if j==0 else a.floating_work/key[0]/key[1]/(stem+'.s')
            require(sha(src)==ro['assembly_sha256'] and sha(ref)==ro['object_sha256'],'FP root identity '+str(src))
            if j:require(compiled[stem+'.c']['assembly_sha256']==sha(src),'current FP TU')
            out=d/('%02d.dobj'%j);subprocess.run([bin/'das','-c','-o',out,src],env=env,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=60)
            require(sha(out)==ro['object_sha256'],'FP object changed');roots.append(traced(a.host_work/'floating'/d.name/out.name,ro))
        for backend,b in r['reports'].items():
            rd=art/backend;require(sha(rd/'guest.report.txt')==b['report_sha256'] and 'result=PASS\n' in (rd/'guest.report.txt').read_text(),'FP guest report');require(sha(rd/'guest.dxr')==b['image_sha256']==r['image_sha256'] and sha(rd/'guest.map')==b['map_sha256']==r['map_sha256'],'FP paired guest')
        names=[('pdp6/' if r['arch']=='pdp6' else '')+('raw72/' if r['bits']==72 else '')+'libgcc.a'];forms,row=replay(roots,names,art/'aap',r,old)
        return forms,dict(group=key[0],cell=key[1],root_count=len(roots),reports=r['reports'],**row)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:floating=list(ex.map(fpjob,enumerate(host['floating_rows'])))
    for forms,_ in floating:linked.update(forms)
    require(sum(r['root_count'] for _,r in floating)==426,'FP corpus')
    difference=Counter()
    for _,r in natural:
        if r['changed']:difference.update(counts(r['form_delta']))
    expect=counts(host['forms']);expect.update(difference)
    require(linked==+expect and all(n>=0 for n in expect.values()),'linked/runtime delta')
    print('PASS 426 FP roots; 126 exact FP image/map/form replays',flush=True)
    hookrows=[];unlinked=Counter();href={r['cell']:r for r in hookref['hook_rows']};(w/'hooks').mkdir()
    for r in load(a.hooks/'hooks-v116.json'):
        n='%s-%s-%s-%d'%(r['arch'],r['tune'],r['opt'],r['bits']);src=a.hooks/n/'natural-v116.s';require(sha(src)==sha(a.old_hooks/n/src.name),'hook assembly '+n)
        if r['arch']=='ka10':continue
        old=href[n];d=w/'hooks'/n;d.mkdir();obj=d/'natural-v116.dobj';log=d/'trace.log';require(sha(src)==old['assembly_sha256'],'hook assembly binding')
        subprocess.run([bin/'das','-c','-o',obj,src],env=env,check=True,timeout=60);require(sha(obj)==old['object_sha256'],'hook object')
        with log.open('wb') as out:subprocess.run([trace,'-c','-o',obj,src],env=env,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(obj)==old['object_sha256'] and sha(log)==old['trace_sha256'],'hook trace')
        o=O['object_data'](O['words'](obj));ks,_=T['trace'](log,o['text']+o['data']);require('I' not in ks[len(o['text']):],'hook code in DATA')
        rels={off for sec,typ,target,off,sym,add in o['relocs'] if sec==1};fs=Counter(V['classify'](word,i in rels,False) for i,(word,k) in enumerate(zip(o['text'],ks)) if k=='I');require(fs==counts(old['forms']),'hook forms');unlinked.update(fs);hookrows.append(old)
    require(len(hookrows)==14,'hook domain');ledger={tuple(r['form']):r for r in oldforms['forms']}
    require(len(ledger)==2254,'historical ledger domain')
    for f,r in ledger.items():
        require(r['linked_and_runtime_instances']+difference[f]==linked[f] and r['hook_unlinked_instances']==unlinked[f] and not r['status'].startswith('pending'),'bounded policy identity '+str(f))
    current=set(linked)|set(unlinked)
    new=sorted(current-set(ledger));removed=sorted(set(ledger)-current)
    forms=[]
    for f in sorted(current):
        if f in ledger:forms.append(dict(ledger[f],linked_and_runtime_instances=linked[f],hook_unlinked_instances=unlinked[f]))
        else:forms.append(dict(form=list(f),linked_and_runtime_instances=linked[f],hook_unlinked_instances=unlinked[f],status='pending-new-form'))
    print('FORM DELTA',len(new),'new;',len(removed),'removed;',new,flush=True)
    require(bind()==drift,'source change during replay');result=dict(floating_report_sha256=sha(a.floating_report),natural_report_sha256=sha(M/'PDP6-GCC-NARROW-NATURAL-20261207-V260.json'),scope='Historical observed runtime/natural/FP/hook corpus only; new v236 regression and static context corpus separate.',schema='gcc-pdp6-image-forms-v261',parent_sha256=sha(PARENT),manifest_sha256=ancestry,cc1_sha256=sha(lib/'cc1'),runtime_report_sha256=sha(a.runtime_report),script_sha256=sha(Path(__file__)),retained_source_drift=drift,trace_binary_sha256=sha(trace),runtime_members=263,natural_roots=len({(r['assembly_sha256'],r['object_sha256']) for _,r in natural}|{k for k in nd if k[0] in {sha(ROOT/'support'/n) for n in ('crt0-upstream-v1.s','abort-v1.s')}}),historical_natural_roots=len(nd),changed_roots=[x[2] for x in changed_roots.values()],form_delta=F['pairs']({k:v for k,v in difference.items() if v}),new_forms=[list(f) for f in new],removed_forms=[list(f) for f in removed],natural=[r for _,r in natural],floating=[r for _,r in floating],hook_rows=hookrows,hook_results_sha256=sha(a.hooks/'hooks-v116.json'),forms=forms,policies=oldforms['policies'],counts=dict(Counter(r['status'] for r in forms)),new_guest_runs=0,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(forms),'current forms;',len(new),'pending; 14 exact hook objects',flush=True)


if __name__=='__main__':main()
