#!/usr/bin/env python3
"""Rebind the 924 historical natural cells after the v301 repairs.

Compare exact compiled roots AND transitive archive selection. Retain
guest outcomes only when the complete linked image and map are identical.
All independent cells are attempted; failures remain in the ledger.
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
LIB=Path('lib/gcc-lib/pdp10-dec-none/3.2')
ANCHOR='30ea36876a291acc59e47ee35ee578a52dec11daace6aa08f3933f43c2451055'
LEGACY='c4c526d42eb6e62e772c8f95b076e5477452b93cfce2010e25ba447fa3bb04d8'
BASE='2d05e01950dfd183f5dece8cb7818a3982529919353f156981dd3fe91fde5006'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','previous-prefix','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=6)
    a=ap.parse_args();a.work.mkdir()
    p=M/'PDP6-GCC-V300-FAILURE-REPAIR-20261207-V303.json'
    require(sha(p)==ANCHOR,'repair parent');parent=load(p)
    p=M/'PDP6-GCC-LEGACY-DIVIDER-20261207-V304.json'
    require(sha(p)==LEGACY,'legacy parent')
    p=M/'PDP6-GCC-NATURAL-GUEST-REBIND-20261207-V288.json'
    require(sha(p)==BASE,'natural parent');base=load(p);bw=Path(base['private_work'])
    for n in ('scan-r2-v288.json','guest-v288.json'):
        require(sha(bw/n)==base['reports'][n],'prior report '+n)
    scan=load(bw/'scan-r2-v288.json');oldguests={r['cell']:r for r in load(bw/'guest-v288.json')['rows']}
    p=M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json'
    require(sha(p)=='a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986','historical anchor')
    hist=load(p)
    p=M/'PDP6-GCC-IMAGE-FORMS-20261207-V261.json'
    require(sha(p)==hist['manifests'][p.name],'old images')
    images={r['cell']:r for r in load(p)['natural']}
    p=M/'PDP6-GCC-NATURAL-REBIND-20261206-V226.json'
    require(sha(p)==load(M/'PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V226.json')['manifests'][p.name],'history')
    history={r['cell']:r for r in load(p)['rows']}
    p=M/'PDP6-GCC-NARROW-NATURAL-REPLAY-20261207-V260.json'
    require(sha(p)==hist['manifest_sha256'][p.name],'v260 changed roots')
    delta=load(p);changes={r['cell'] for r in delta['rows']}
    require(len(scan['rows'])==len(oldguests)==len(images)==len(history)==924,'domain')
    cc=a.prefix/LIB/'cc1';oldcc=a.previous_prefix/LIB/'cc1'
    V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
    O,C,guest=V['O'],V['C'],V['guest']
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):
        env.pop(k,None)
    expected=dict(hist['archive_sha256'])
    for arch,key in (('base','libgcc.a'),('pdp6','pdp6/libgcc.a')):
        require(expected[key]==parent['archive_replacement'][arch]['old_sha256'],'old archive')
        expected[key]=parent['archive_replacement'][arch]['new_sha256']
    def bind():
        require(sha(cc)==parent['cc1_sha256'] and sha(oldcc)==scan['cc1_sha256'],'compilers')
        for k,h in expected.items():require(sha(a.prefix/LIB/k)==h,'current archive '+k)
        for k,h in hist['archive_sha256'].items():require(sha(a.previous_prefix/LIB/k)==h,'prior archive '+k)
        for k,h in hist['tools_sha256'].items():
            if k!='kcc':require(sha(a.prefix/'bin'/k)==h,'tool '+k)
        for k,h in parent['source_sha256'].items():
            require(sha(ROOT.parent/'pdp10-gcc/gcc/config/pdp10'/k)==h,'source '+k)
        for k,h in scan['include_sha256'].items():require(sha(k)==h,'include '+k)
        for f in (a.prefix/LIB/'include').rglob('*'):
            if f.is_file():require(sha(f)==sha(a.previous_prefix/LIB/'include'/f.relative_to(a.prefix/LIB/'include')),'private header '+str(f))
    bind()
    arcs={k:O['archive'](a.prefix/LIB/k) for k in expected}
    oldarcs={k:O['archive'](a.previous_prefix/LIB/k) for k in expected}
    def run(cmd,log,d):
        with log.open('xb') as f:
            subprocess.run(list(map(str,cmd)),cwd=d,env=env,stdout=f,
                           stderr=subprocess.STDOUT,check=True,timeout=120)
    crt=a.work/'crt.dobj';abort=a.work/'abort.dobj'
    for name,obj,src in (('crt',crt,ROOT/'support/crt0-upstream-v1.s'),
                         ('abort',abort,ROOT/'support/abort-v1.s')):
        require(sha(src)==hist['source_sha256']['pdp10-testkit/'+str(src.relative_to(ROOT))],'startup source')
        run([a.prefix/'bin/das','-F','-C','-O',obj,src],obj.with_suffix('.log'),a.work)
        require(sha(obj)==delta['startup_sha256'][name],'startup identity')
    start=[O['object_data'](O['words'](p)) for p in (crt,abort)]
    def task(r):
        name=r['cell'];d=a.work/name;d.mkdir()
        out=dict(cell=name,status='FAIL')
        try:
            s=bw/'scan-r2-v288'/name;g=oldguests[name];h=history[name]
            require(sha(s/'oracle.c')==r['source_sha256']==h['source_sha256'],'source binding')
            require(sha(s/'oracle.s')==r['assembly_sha256'],'assembly binding')
            require(sha(s/'command.json')==r['command_sha256'],'command binding')
            require(sha(s/'annotated.s')==r['annotation_sha256'],'annotation binding')
            art=(bw/'guest-v288'/name if g['status']=='FRESH_PASS' else
                 Path(hist['private_prefix']).parent/'natural-replay-v260'/name if name in changes else
                 Path(h['prior_artifact']))
            for fn,k in (('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),
                         ('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):
                require(sha(art/fn)==g[k],'prior artifact '+str(art/fn))
            require(g['object_sha256']==r['object_sha256'],'prior root')
            cmd=load(s/'command.json');require(Path(cmd[0]).resolve()==oldcc.resolve(),'old compiler')
            require(cmd[-2:]==['-o','oracle.s'],'output argument')
            (d/'oracle.c').write_bytes((s/'oracle.c').read_bytes())
            cmd=[str(cc),*cmd[1:]]
            (d/'command.json').write_text(json.dumps(cmd)+'\n')
            run(cmd,d/'compile.log',d)
            sameasm=sha(d/'oracle.s')==r['assembly_sha256']
            if not sameasm:
                run([str(oldcc),*cmd[1:-1],'old.s'],d/'old-compile.log',d)
                require(sha(d/'old.s')==r['assembly_sha256'],'old compiler control')
                for tag,src in (('old',d/'old.s'),('new',d/'oracle.s')):
                    run([a.prefix/'bin/das','-B','-F','-C','-o',d/(tag+'.dobj'),src],d/(tag+'-assemble.log'),d)
                require(sha(d/'old.dobj')==g['object_sha256'],'old encoding control')
                obj=d/'new.dobj'
            else:obj=art/'oracle.dobj'
            run(cmd[:-1]+['annotated.s','-dp'],d/'annotated.log',d)
            sameobj=sha(obj)==g['object_sha256']
            raw='raw72/' if h['bits']==72 else ''
            keys=(raw+'freestanding/libp10c-v2.a',
                  ('pdp6/' if h['arch']=='pdp6' else '')+raw+'libgcc.a')
            oldroot=O['object_data'](O['words'](art/'oracle.dobj'))
            newroot=O['object_data'](O['words'](obj))
            oldobjects,oldselected,_=O['resolve']([start[0],oldroot,start[1]],{k:oldarcs[k] for k in keys})
            newobjects,newselected,_=O['resolve']([start[0],newroot,start[1]],{k:arcs[k] for k in keys})
            rootlist=[crt,obj,abort]
            # Archive offsets may change despite identical member bytes.
            # Compare selected bodies and independently replay the image.
            same_members=oldobjects[3:]==newobjects[3:]
            out.update(source_sha256=r['source_sha256'],command_sha256=sha(d/'command.json'),
                       assembly_sha256=sha(d/'oracle.s'),annotation_sha256=sha(d/'annotated.s'),
                       annotation_identical=sha(d/'annotated.s')==r['annotation_sha256'],
                       assembly_identical=sameasm,object_identical=sameobj,
                       archive_members_identical=same_members,
                       old_selected=[list(x) for x in oldselected],
                       new_selected=[list(x) for x in newselected],
                       old_object_sha256=g['object_sha256'],object_sha256=sha(obj),
                       old_size=g['new_size'],new_size=[len(newroot['text']),len(newroot['data']),newroot['bss']],
                       old_steps=g['new_steps'])
            if sameobj and same_members:
                _,link=C['replay'](rootlist,{k:arcs[k] for k in keys},art,(),False)
                require(link['image_sha256']==g['image_sha256'] and link['map_sha256']==g['map_sha256'],'retained link')
                out.update(status='RETAINED_IDENTITY',new_steps=g['new_steps'],
                           **link,aap_log_sha256=g['aap_log_sha256'],simh_log_sha256=g['simh_log_sha256'])
            else:
                target=d/'oracle.dobj';target.write_bytes(obj.read_bytes())
                rootlist=[crt,target,abort]
                run([a.prefix/'bin/dlink','--integer-abi=%d'%h['bits'],'-b','1000',
                     '-o',d/'guest.dxr','-M',d/'guest.map',*rootlist,
                     *[a.prefix/LIB/k for k in keys]],d/'link.log',d)
                addr,link=C['replay'](rootlist,{k:arcs[k] for k in keys},d,(),False)
                logs=guest(a.prefix/'bin',d,addr,env,tuple(h['expected']),False)
                out.update(status='FRESH_PASS',new_steps=int((d/'aap.log').read_text().splitlines()[0].split()[-1]),
                           **link,**logs)
        except Exception as e:out['error']=str(e)
        (d/'result.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
        return out
    results=[]
    with (a.work/'progress-v305.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for i,r in enumerate(pool.map(task,scan['rows']),1):
            results.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if i%48==0 or r['status']!='RETAINED_IDENTITY':
                print(i,r['cell'],r['status'],r.get('error',''),flush=True)
    bind()
    counts=Counter(r['status'] for r in results)
    report=dict(schema='gcc-pdp6-natural-rebind-v305',parent_sha256=ANCHOR,
                legacy_sha256=LEGACY,natural_parent_sha256=BASE,cc1_sha256=sha(cc),
                script_sha256=sha(__file__),rows=results,counts=dict(counts),
                changed_assemblies=sum(not r.get('assembly_identical',True) for r in results),
                changed_objects=sum(not r.get('object_identical',True) for r in results),
                changed_selected_bodies=sum(not r.get('archive_members_identical',True) for r in results),
                changed_annotations=sum(not r.get('annotation_identical',True) for r in results),
                guest_runs=2*counts['FRESH_PASS'],retained_guest_runs=2*counts['RETAINED_IDENTITY'],
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',dict(counts),flush=True)
    require(len(results)==924 and not counts['FAIL'],'incomplete replay')


if __name__=='__main__':main()
