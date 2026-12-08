#!/usr/bin/env python3
"""Rebind direct integer and floating runtime execution after v301.

Replay historical links independently. Reexecute every changed linked
image with an independent canonical result oracle. Keep unchanged
historical images only when the actual selected bodies and image/map
are identical. No target changes or later CPU execution.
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
ANCHORS={
    'PDP6-GCC-CONTEXT-REBIND-20261208-V309.json':'c232c80a72d7d97d32d4be7ea49977e3da91e7d8a2bc3e78d53429b9e91210fd',
    'PDP6-GCC-V300-FAILURE-REPAIR-20261207-V303.json':'30ea36876a291acc59e47ee35ee578a52dec11daace6aa08f3933f43c2451055',
    'PDP6-GCC-REBIND-FINAL-20261207-V261.json':'a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986',
    'PDP6-GCC-RUNTIME-INTEGER-REPLAY-20261205-V167.json':'9af6e85f5561218211df7dc2eec358a0deef7c330eb2800121544de9ca405809',
    'PDP6-GCC-RUNTIME-FLOAT-REPLAY-20261205-V168.json':'faa9e5f96beb3ac37c6661003e957465a86fa2d9b9e5a0b6e953304fdbc77ae3',
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','previous-prefix','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=6)
    a=ap.parse_args();a.work.mkdir()
    parents=[]
    for n,h in ANCHORS.items():
        require(sha(M/n)==h,'manifest '+n)
        parents.append(json.loads((M/n).read_text()))
    parent,repair,baseline,integer,floating=parents
    cc=a.prefix/LIB/'cc1'
    expected=dict(baseline['archive_sha256'])
    for arch,key in (('base','libgcc.a'),('pdp6','pdp6/libgcc.a')):
        require(expected[key]==repair['archive_replacement'][arch]['old_sha256'],'old archive')
        expected[key]=repair['archive_replacement'][arch]['new_sha256']
    def bind():
        require(sha(cc)==parent['cc1_sha256']==repair['cc1_sha256'],'compiler')
        for k,h in expected.items():require(sha(a.prefix/LIB/k)==h,'archive '+k)
        for k,h in baseline['archive_sha256'].items():require(sha(a.previous_prefix/LIB/k)==h,'old archive '+k)
        for k,h in baseline['tools_sha256'].items():
            if k!='kcc':require(sha(a.prefix/'bin'/k)==h,'tool '+k)
    bind()
    V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
    O,C,L,guest=(V[k] for k in ('O','C','L','guest'))
    I=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-integer-v167.py'))
    vectors={b:I['cases'](b) for b in (71,72)}
    assembly=I['V']['assembly']
    providers=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-float-v168.py'))['providers']
    arcs={k:O['archive'](a.prefix/LIB/k) for k in expected}
    oldarcs={k:O['archive'](a.previous_prefix/LIB/k) for k in expected}
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):
        env.pop(k,None)
    jobs=[]
    for group,r,folder in (
        ('integer',integer,Path.home()/'tmp/gcc-task-g4-integer-v167.gE1LCmQ8/check-r2-v167'),
        ('floating',floating,Path.home()/'tmp/gcc-task-g4-float-v168.Zz2Zchke/check-v168')):
        require(sha(folder/'crt.dobj')==r['crt_sha256'],'startup '+group)
        for q in r['rows']:jobs.append((group,folder,q))
    require(len(jobs)==302,'domain')

    def task(job):
        group,folder,r=job
        b,arch,sym,j=(r[k] for k in ('bits','arch','symbol','batch'))
        name='%d-%s-%s-%04d'%(b,arch,sym,j)
        d=a.work/group/name;d.mkdir(parents=True)
        s=folder/name;key=r['archive']
        result=dict(group=group,cell=name,archive=key,symbol=sym,vectors=r['vectors'],status='FAIL')
        try:
            for n,k in (('oracle.s','input_sha256'),('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256')):
                require(sha(s/n)==r[k],'old artifact '+n)
            require(r['aap_pass'] and r['simh_pass'],'old model results')
            keys=(('raw72/' if b==72 else '')+'freestanding/libp10c-v2.a',key)
            if group=='floating':
                provider,keys=providers(b,arch,sym)
                require(provider==key,'historical floating provider')
            oldroots=[folder/'crt.dobj',s/'oracle.dobj']
            oa,ol=C['replay'](oldroots,{k:oldarcs[k] for k in keys},s,(sym,),False)
            require(ol['selected']==r['selected'],'old provider')
            # v103 logs use the same stop/result format as v196.
            al=(s/'aap-v103.log').read_text().splitlines()
            sl=(s/'simh-v103.log').read_text()
            require(al[0].startswith('P10RUN_STOP_V1 HALT 000000 ') and
                    'HALT instruction, PC: 000000' in sl,'old halt')
            import re
            for i,k in enumerate(('__test_exit','fail_id')):
                require(al[i+1]=='P10RUN_WORD_V1 %d %06o 000000000000'%(i,oa[k]) and
                        re.search(r'^CHECK '+k+r'\s*\n0*%o:\s+000000000000\s*$'%oa[k],sl,re.M),'old result')
            oldroot=[O['object_data'](O['words'](p)) for p in oldroots]
            oldobjs,oldsel,_=O['resolve'](oldroot,{k:oldarcs[k] for k in keys})
            newobjs,newsel,_=O['resolve'](oldroot,{k:arcs[k] for k in keys})
            same=oldobjs==newobjs
            result.update(old_selected=ol['selected'],new_selected=[list(x) for x in newsel],
                          old_source_sha256=r['input_sha256'],old_object_sha256=r['object_sha256'],
                          old_image_sha256=r['image_sha256'],old_map_sha256=r['map_sha256'],
                          old_aap_log_sha256=sha(s/'aap-v103.log'),old_simh_log_sha256=sha(s/'simh-v103.log'),
                          selected_bodies_identical=same)
            if same:
                _,link=C['replay'](oldroots,{k:arcs[k] for k in keys},s,(sym,),False)
                result.update(status='RETAINED_IDENTITY',**link)
            else:
                require(group=='integer' and b==71 and sym in ('__divdi3','__moddi3','__udivdi3','__umoddi3','__mulvdi3'),'unexpected changed runtime selection')
                old=vectors[b][sym][j:j+128]
                require(len(old)==r['vectors'] and assembly(sym,old)==(s/'oracle.s').read_text(),'original oracle')
                rows=[]
                for args,ret in old:
                    if sym in ('__udivdi3','__umoddi3'):
                        hi,lo=ret
                        ret=(hi,lo|(hi&(1<<35)))
                    rows.append((args,ret))
                src=d/'oracle.s';src.write_text(assembly(sym,rows))
                obj=d/'oracle.dobj'
                L['run']([a.prefix/'bin/das','-F','-C','-O',obj,src],d/'assemble.log',env)
                L['run']([a.prefix/'bin/dlink','--integer-abi='+str(b),'-b','1000',
                          '-o',d/'guest.dxr','-M',d/'guest.map',oldroots[0],obj,*[a.prefix/LIB/k for k in keys]],d/'link.log',env)
                addr,link=C['replay']([oldroots[0],obj],{k:arcs[k] for k in keys},d,(sym,),False)
                logs=guest(a.prefix/'bin',d,addr,env,(0,0),False)
                result.update(status='FRESH_PASS',source_sha256=sha(src),object_sha256=sha(obj),
                              corrected_result_words=sum(x[1]!=y[1] for x,y in zip(old,rows)),**link,**logs)
        except Exception as e:result['error']=str(e)
        (d/'result.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
        return result

    rows=[]
    with (a.work/'progress-v310.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for i,r in enumerate(pool.map(task,jobs),1):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if i%32==0 or r['status']!='RETAINED_IDENTITY':
                print(i,r['cell'],r['status'],r.get('error',''),flush=True)
    bind();counts=Counter(r['status'] for r in rows)
    report=dict(schema='gcc-pdp6-runtime-execution-v310',parent_sha256=list(ANCHORS.values())[0],
                cc1_sha256=sha(cc),script_sha256=sha(__file__),anchors=ANCHORS,counts=dict(counts),rows=rows,
                corrected_result_words=sum(r.get('corrected_result_words',0) for r in rows),
                fresh_model_runs=2*counts['FRESH_PASS'],retained_model_runs=2*counts['RETAINED_IDENTITY'],
                fresh_oracle_calls=2*sum(r['vectors'] for r in rows if r['status']=='FRESH_PASS'),
                retained_oracle_calls=2*sum(r['vectors'] for r in rows if r['status']=='RETAINED_IDENTITY'),
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',dict(counts),report['fresh_oracle_calls'],report['retained_oracle_calls'],flush=True)
    require(counts=={'RETAINED_IDENTITY':284,'FRESH_PASS':18},'incomplete runtime rebind')


if __name__=='__main__':main()
