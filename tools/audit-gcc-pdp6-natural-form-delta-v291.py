#!/usr/bin/env python3
"""Rebind changed natural linked instruction forms to exact encoded images.

Retain the historical runtime, FP and hook populations as separate
dependencies. Do not equate an existing normalized form with a new
ordered access or timing proof.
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
LIB = Path('lib/gcc-lib/pdp10-dec-none/3.2')
OLD = 'a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986'
PARENT = '098a7b81e753c1fc69a7c29d7339e7b870339c7f9e7a93d8c448a1b4cdaf4dd0'
F = runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-rebind-v219.py'))
O,T,D = F['O'],F['T'],F['D']


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':')).encode('ascii')).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','host-work','scan-work','scan-report','guest-work','guest-report','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a = ap.parse_args()
    a.work.mkdir()
    p=M/'PDP6-GCC-PRODUCER-REBIND-20261207-V290.json'
    f=M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json'
    require(sha(p)==PARENT and sha(f)==OLD,'manifest anchors')
    old=load(f); parent=load(p)
    q=M/'PDP6-GCC-ANNOTATION-PRODUCER-20261207-V289.json'
    require(sha(q)==parent['parent_sha256'],'v289')
    g=M/'PDP6-GCC-NATURAL-GUEST-REBIND-20261207-V288.json'
    require(sha(g)==load(q)['parent_sha256'],'v288')
    bound=load(g)
    require(sha(a.scan_report)==bound['reports']['scan-r2-v288.json'] and
            sha(a.guest_report)==bound['reports']['guest-v288.json'],'v288 reports')
    scan=load(a.scan_report);guest=load(a.guest_report)
    require(scan['counts']=={'CHANGED_OBJECT':80,'IDENTICAL_ASSEMBLY':844}
            and guest['counts']=={'FRESH_PASS':80,'RETAINED_IDENTITY':844},'grid extent')
    n='PDP6-GCC-IMAGE-FORMS-20261207-V261.json'
    require(sha(M/n)==old['manifests'][n],'old forms')
    baseline=load(M/n)
    n='PDP6-GCC-HOST-REBIND-20261206-V221.json.gz'
    require(sha(M/n)==baseline['manifest_sha256'][n],'host evidence')
    with gzip.open(M/n,'rt') as h:host=json.load(h)
    n='PDP6-GCC-NATURAL-REBIND-20261206-V226.json'
    require(sha(M/n)==baseline['manifest_sha256'][n],'history')
    history={r['cell']:r for r in load(M/n)['rows']}
    n='PDP6-GCC-NARROW-NATURAL-REPLAY-20261207-V260.json'
    require(sha(M/n)==baseline['manifest_sha256'][n],'v260 changed roots')
    v260=load(M/n)
    changes={r['cell']:r for r in v260['rows']}
    refs={r['cell']:r for r in baseline['natural']}
    guests={r['cell']:r for r in guest['rows']}
    require(len(refs)==len(history)==len(guests)==924,'domain')
    cc=a.prefix/LIB/'cc1'; trace=a.host_work/'trace-v221'
    def bind():
        require(sha(cc)==parent['cc1_sha256']==bound['cc1_sha256'],'compiler')
        require(sha(trace)==baseline['trace_binary_sha256']==host['trace_binary_sha256'],'trace binary')
        for n,h in old['archive_sha256'].items():require(sha(a.prefix/LIB/n)==h,'archive '+n)
        for n,h in old['tools_sha256'].items():
            if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    bind()
    arcs={n:O['archive'](a.prefix/LIB/n) for n in old['archive_sha256']}
    runtime={}
    for i,r in enumerate(host['runtime_rows']):
        p=a.host_work/'runtime'/('%03d.dobj'%i)
        require(sha(p)==r['object_sha256'] and sha(p.with_suffix('.trace'))==r['trace_sha256'],'runtime provenance')
        obj=O['object_data'](O['words'](p))
        kinds,rewrite=T['trace'](p.with_suffix('.trace'),obj['text']+obj['data'])
        key=r['archive'],r['offset']
        require(obj==arcs[key[0]]['members'][key[1]] and rewrite==r['rewrites'] and 'I' not in kinds[len(obj['text']):],'archive member')
        runtime[key]=(obj,kinds[:len(obj['text'])])
    require(len(runtime)==263,'runtime domain')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('DAS_SCRATCH','GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(n,None)
    def traced(src,d,expected,flags):
        d.mkdir()
        obj=d/'root.dobj'; log=d/'root.trace'
        with log.open('xb') as out:
            subprocess.run([trace,*flags,'-o',obj,src],env=env,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(obj)==expected,'encoded trace '+str(src))
        o=O['object_data'](O['words'](obj))
        k,rewrite=T['trace'](log,o['text']+o['data'])
        require('I' not in k[len(o['text']):],'instruction in data')
        return (o,k[:len(o['text'])]),dict(object_sha256=sha(obj),trace_sha256=sha(log),rewrites=rewrite)
    start=[]
    for name,file in (('crt','crt0-upstream-v1.s'),('abort','abort-v1.s')):
        src=ROOT/'support'/file
        require(sha(src)==old['source_sha256']['pdp10-testkit/support/'+file],'startup source')
        require(sha(a.guest_work/(name+'.dobj'))==v260['startup_sha256'][name],'startup identity')
        t,_=traced(src,a.work/name,v260['startup_sha256'][name],['-F','-C','-O'])
        start.append(t)
    def replay(root,art,known,h):
        raw='raw72/' if h['bits']==72 else ''
        names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if h['arch']=='pdp6' else '')+raw+'libgcc.a')
        roots=[start[0],root,start[1]]
        objs,selected,defs=O['resolve']([x[0] for x in roots],{n:arcs[n] for n in names})
        tw,dw,bw,addr,image=O['replay_image'](objs,defs,0o1000)
        want=[D['sixbit']('DXR2  ')&~D['MASK'],D['halves'](tw+dw,bw),D['halves'](tw,D['sixbit']('TX2   ')>>18),*image,*([0]*((tw+dw+35)//36))]
        require(list(O['words'](art/'guest.dxr'))==want and sha(art/'guest.dxr')==known['image_sha256'],'image replay')
        require(addr=={s:int(v,8) for s,v in (l.split() for l in (art/'guest.map').read_text().splitlines())} and sha(art/'guest.map')==known['map_sha256'],'map replay')
        require([list(x) for x in selected]==known['selected'] and O['replay_entry'](objs,addr,0o1000,tw+dw)==0o1000,'archive/entry')
        kinds=[x[1] for x in roots]+[runtime[k][1] for k in selected]
        pos=0; forms=Counter()
        for o,k in zip(objs,kinds):
            forms.update(F['form_counts'](o,k,image[pos:pos+len(k)],True))
            pos+=len(k)
        require(pos==tw,'linked text extent')
        return forms,[tw,dw,bw]
    def task(r):
        name=r['cell'];q=refs[name];g=guests[name];h=history[name]
        result=dict(cell=name,status='FAIL')
        try:
            require(r['old_object_sha256']==q['object_sha256'] and r['object_sha256']==g['object_sha256'],'root binding')
            if r['status']=='IDENTICAL_ASSEMBLY':
                require(g['status']=='RETAINED_IDENTITY' and all(q[k]==g[k] for k in ('object_sha256','image_sha256','map_sha256','aap_log_sha256','simh_log_sha256')),'retained image')
                result.update(status='RETAINED_IDENTITY',forms_sha256=q['forms_sha256'],form_delta=[])
                return result
            require(r['status']=='CHANGED_OBJECT' and g['status']=='FRESH_PASS','changed domain')
            d=a.work/name;d.mkdir()
            s=a.scan_work/name
            require(sha(s/'old.s')==q['assembly_sha256'] and sha(s/'oracle.s')==r['assembly_sha256'],'assembly')
            before,bo=traced(s/'old.s',d/'old',q['object_sha256'],['-B','-F','-C'])
            after,ao=traced(s/'oracle.s',d/'new',g['object_sha256'],['-B','-F','-C'])
            oldart=(Path(old['private_prefix']).parent/'natural-replay-v260'/name if name in changes else Path(h['prior_artifact']))
            newart=a.guest_work/name
            for art,ref in ((oldart,q),(newart,g)):
                for n,k in (('oracle.dobj','object_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):
                    require(sha(art/n)==ref[k],'guest artifact '+name)
            x,xsize=replay(before,oldart,q,h)
            y,ysize=replay(after,newart,g,h)
            require(digest(F['pairs'](x))==q['forms_sha256'] and xsize==q['linked_words'],'historical form digest')
            delta=y.copy();delta.subtract(x)
            result.update(status='FRESH_FORM_PASS',old_forms_sha256=q['forms_sha256'],
                          forms_sha256=digest(F['pairs'](y)),old_linked_words=xsize,linked_words=ysize,
                          old_root=bo,new_root=ao,form_delta=F['pairs']({k:v for k,v in delta.items() if v}))
        except Exception as exc:result['error']=str(exc)
        return result
    rows=[]
    with (a.work/'progress-v291.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=4) as pool:
        for i,r in enumerate(pool.map(task,scan['rows']),1):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if i%48==0 or r['status']=='FAIL':print(i,r['cell'],r['status'],r.get('error',''),flush=True)
    bind()
    counts=dict(Counter(r['status'] for r in rows))
    delta=Counter()
    for r in rows:
        for k,n in r.get('form_delta',[]):delta[tuple(k)]+=n
    ledger={tuple(r['form']):r for r in baseline['forms']}
    current=Counter({k:r['linked_and_runtime_instances'] for k,r in ledger.items()})
    current.update(delta)
    require(all(v>=0 for v in current.values()),'negative population')
    present={k for k in set(current)|set(ledger) if current[k] or ledger.get(k,{}).get('hook_unlinked_instances',0)}
    added=sorted(present-set(ledger));removed=sorted(set(ledger)-present)
    report=dict(schema='gcc-pdp6-natural-form-delta-v291',parent_sha256=PARENT,
                cc1_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,counts=counts,
                baseline_forms=len(ledger),projected_forms=len(present),new_forms=[list(k) for k in added],
                removed_forms=[list(k) for k in removed],
                form_delta=F['pairs']({k:v for k,v in delta.items() if v}),
                new_form_instances=F['pairs']({k:current[k] for k in added}),
                scope='Natural linked image delta only; historical runtime/FP/hook populations provisionally retained; separate current FP and cost rebind pending.',
                runtime_member_identity_count=len(runtime),source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('RESULT',counts,'forms',len(ledger),'->',len(present),'new',len(added),'removed',len(removed),flush=True)
    require(counts=={'RETAINED_IDENTITY':844,'FRESH_FORM_PASS':80},'incomplete form replay')


if __name__=='__main__':main()
