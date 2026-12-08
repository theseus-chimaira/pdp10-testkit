#!/usr/bin/env python3
"""Bind retained natural objects and replay only the changed v288 objects."""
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
LIB=Path('lib/gcc-lib/pdp10-dec-none/3.2')
ANCHOR='a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986'
SCAN='4082c5862cc3a93935cae939662de4d85c51ee8053022c4886941e135b0a97f1'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C,O,guest=V['C'],V['O'],V['guest']


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','scan-work','scan-report','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=4)
    a=ap.parse_args()
    a.work.mkdir()
    parent=M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json'
    require(sha(parent)==ANCHOR and sha(a.scan_report)==SCAN,'report anchors')
    old=load(parent)
    scan=load(a.scan_report)
    require(scan['counts']=={'CHANGED_OBJECT':80,'IDENTICAL_ASSEMBLY':844},'scan extent')
    n='PDP6-GCC-IMAGE-FORMS-20261207-V261.json'
    require(sha(M/n)==old['manifests'][n],'linked evidence')
    images={r['cell']:r for r in load(M/n)['natural']}
    n='PDP6-GCC-NARROW-NATURAL-REPLAY-20261207-V260.json'
    require(sha(M/n)==old['manifest_sha256'][n],'v260 changed evidence')
    delta=load(M/n)
    changes={r['cell']:r for r in delta['rows']}
    f=M/'PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V226.json'
    require(sha(f)=='651eee63167c01659740ec5328489636f93009b8fa61e3aa3af88277f184f032','v226 anchor')
    n='PDP6-GCC-NATURAL-REBIND-20261206-V226.json'
    require(sha(M/n)==load(f)['manifests'][n],'historical test oracles')
    history={r['cell']:r for r in load(M/n)['rows']}
    require(len(images)==len(history)==924,'domain')
    cc=a.prefix/LIB/'cc1'
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):
        env.pop(k,None)

    def bind():
        require(sha(cc)==scan['cc1_sha256'],'cc1')
        for n,h in old['archive_sha256'].items():
            require(sha(a.prefix/LIB/n)==h,'archive '+n)
        for n,h in old['tools_sha256'].items():
            if n!='kcc':
                require(sha(a.prefix/'bin'/n)==h,'tool '+n)

    bind()
    arcs={n:O['archive'](a.prefix/LIB/n) for n in old['archive_sha256']}
    def run(args,log,cwd):
        with log.open('xb') as f:
            subprocess.run(list(map(str,args)),cwd=cwd,env=env,stdout=f,
                           stderr=subprocess.STDOUT,check=True,timeout=120)
    crt=a.work/'crt.dobj';abort=a.work/'abort.dobj'
    for name,obj,src in (('crt',crt,ROOT/'support/crt0-upstream-v1.s'),
                         ('abort',abort,ROOT/'support/abort-v1.s')):
        require(sha(src)==old['source_sha256']['pdp10-testkit/'+str(src.relative_to(ROOT))],'startup source')
        run([a.prefix/'bin/das','-F','-C','-O',obj,src],obj.with_suffix('.log'),a.work)
        require(sha(obj)==delta['startup_sha256'][name],'startup encoded identity')
    def sizes(p):
        z=O['object_data'](O['words'](p))
        return [len(z['text']),len(z['data']),z['bss']]

    def task(r):
        name=r['cell']
        out=dict(cell=name,status='FAIL')
        try:
            q=images[name];h=history[name];s=a.scan_work/name
            require(sha(s/'oracle.c')==r['source_sha256']==h['source_sha256'],'source binding')
            require(sha(s/'oracle.s')==r['assembly_sha256'],'assembly binding')
            require(q['object_sha256']==r['old_object_sha256'],'old encoded binding')
            art=(Path(old['private_prefix']).parent/'natural-replay-v260'/name
                 if name in changes else Path(h['prior_artifact']))
            for fn,k in (('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),
                         ('guest.map','map_sha256'),('aap.log','aap_log_sha256'),
                         ('simh.log','simh_log_sha256')):
                require(sha(art/fn)==q[k],'old artifact '+str(art/fn))
            before=sizes(art/'oracle.dobj')
            old_steps=int((art/'aap.log').read_text().splitlines()[0].split()[-1])
            if r['status']=='IDENTICAL_ASSEMBLY':
                require(r['assembly_sha256']==q['assembly_sha256'],'retained assembly')
                out.update(status='RETAINED_IDENTITY',object_sha256=q['object_sha256'],
                           image_sha256=q['image_sha256'],map_sha256=q['map_sha256'],
                           aap_log_sha256=q['aap_log_sha256'],simh_log_sha256=q['simh_log_sha256'],
                           old_size=before,new_size=before,old_steps=old_steps,new_steps=old_steps)
            else:
                require(r['status']=='CHANGED_OBJECT' and sha(s/'new.dobj')==r['object_sha256'],'candidate object')
                d=a.work/name
                d.mkdir()
                obj=d/'oracle.dobj'
                obj.write_bytes((s/'new.dobj').read_bytes())
                raw='raw72/' if h['bits']==72 else ''
                keys=(raw+'freestanding/libp10c-v2.a',
                      ('pdp6/' if h['arch']=='pdp6' else '')+raw+'libgcc.a')
                roots=[crt,obj,abort]
                run([a.prefix/'bin/dlink','--integer-abi=%d'%h['bits'],'-b','1000',
                     '-o',d/'guest.dxr','-M',d/'guest.map',*roots,
                     *[a.prefix/LIB/n for n in keys]],d/'link.log',d)
                addr,link=C['replay'](roots,{n:arcs[n] for n in keys},d,(),False)
                logs=guest(a.prefix/'bin',d,addr,env,tuple(h['expected']),False)
                steps=int((d/'aap.log').read_text().splitlines()[0].split()[-1])
                out.update(status='FRESH_PASS',object_sha256=sha(obj),old_size=before,
                           new_size=sizes(obj),old_steps=old_steps,new_steps=steps,**link,**logs)
        except Exception as exc:
            out['error']=str(exc)
        return out

    require(all(r['identical'] for r in history.values()),'v226 historical image identity')
    results=[]
    with (a.work/'progress-v288.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for i,r in enumerate(pool.map(task,scan['rows']),1):
            results.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if i%48==0 or r['status']=='FAIL':
                print(i,r['cell'],r['status'],r.get('error',''),flush=True)
    bind()
    counts=dict(Counter(r['status'] for r in results))
    report=dict(schema='gcc-pdp6-natural-guest-rebind-v288',parent_sha256=ANCHOR,
                scan_sha256=SCAN,cc1_sha256=sha(cc),script_sha256=sha(__file__),
                counts=counts,rows=results,guest_runs=2*counts.get('FRESH_PASS',0),
                retained_guest_runs=2*counts.get('RETAINED_IDENTITY',0),
                source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',counts,flush=True)
    require(counts=={'RETAINED_IDENTITY':844,'FRESH_PASS':80},'incomplete replay')


if __name__=='__main__':
    main()
