#!/usr/bin/env python3
"""Execute every accepted v459 byte-memory context using the v277 oracle.

Use exact current RTL printer sequences. Compare all ACs, SP and
surrounding memory with independent expected values. This is a bounded
operand matrix, not a proof over all byte pointers or data values.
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
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-byte-memory-exec-v277.py'))
sha,load,require=V['sha'],V['load'],V['require']
C,L,guest=V['C'],V['L'],V['guest']
ANCHORS={
 'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json':'b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042',
 'PDP6-GCC-DYNAMIC-REBIND-20261207-V297.json':'7fab1666ec0d228730b97837ab5f9c74f4be9d41426035b6f58ab981dbbd4994',
}
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','replay','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();p=a.prefix.resolve();w=a.work.resolve();w.mkdir()
    parents=[]
    for n,h in ANCHORS.items():
        require(sha(M/n)==h,'anchor '+n);parents.append(load(M/n))
    system,old=parents
    cc=p/V['T']['LIB']
    def bind():
        require(sha(cc)==system['compiler_sha256'],'compiler')
        for k,h in system['files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in system['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
    bind()
    replay=load(a.replay)
    require(replay['cc1_sha256']==sha(cc) and replay['counts']=={'PASS':48} and replay['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-dynamic-replay-v459.py'),'current replay')
    family='byte-memory-length-v277-v297'
    prior=Path(old['private_work'])/(family+'.json');require(sha(prior)==old['reports'][prior.name],'prior printer')
    hist=load(prior);require(not hist['errors'] and not hist['deviations'],'prior lengths')
    require(hist['rows']==runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-byte-memory-length-v277.py'))['cases'](),'operand domain')
    profiles={r['profile']:r for r in replay['rows'] if r['family']==family}
    require(len(profiles)==4,'profile extent')
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    jobs=[]
    for r in hist['profiles']:
        name=r['profile'];pr=profiles[name];d=a.replay.with_suffix('')/family/name
        require(sha(d/'probe.gdb')==pr['script_sha256'] and sha(d/'gdb.log')==pr['log_sha256'],'current printer')
        require(len(r['results'])==pr['cases']==174 and len(r['rejected'])==pr['rejected']==16,'profile extent')
        groups={}
        for x in r['results']:
            i=x['index'];c=hist['rows'][i];f=d/('seq-%03d.s'%i)
            require(sha(f)==pr['sequence_sha256'][f.name]==x['sequence_sha256'],'current sequence')
            groups.setdefault((c['code'],c['shape']),[]).append((i,c,f.read_text()))
        for key,rows in sorted(groups.items()):
            # Keep each guest well below its fixed data/scratch region.
            for j in range(0,len(rows),6):
                jobs.append((name,key,j//6,rows[j:j+6],False))
        for code in (42,45,46,48):
            key=(code,'reg');jobs.append((name,key,0,groups[key][:1],True))
    require(sum(len(j[3]) for j in jobs if not j[4])==696,'positive case extent')
    def task(t):
        profile,key,k,rows,neg=t;code,shape=key
        name='%s-%d-%s-%s-%03d'%(profile,code,shape,'neg' if neg else 'guest',k)
        d=w/name;d.mkdir()
        r=dict(cell=name,profile=profile,code=code,shape=shape,indices=[x[0] for x in rows],negative=neg,status='FAIL')
        try:
            src=d/'oracle.s';text,n=V['harness']([(c,s) for _,c,s in rows],neg);src.write_text(text)
            require(n==(1 if neg else sum(len(list(V['vectors'](c))) for _,c,_ in rows)),'check count')
            objects=[]
            for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
                obj=d/('%d.dobj'%i);L['run']([p/'bin/das','-c','-o',obj,s],d/('%d-as.log'%i),env);objects.append(obj)
            L['run']([p/'bin/dlink','--integer-abi='+profile.split('-')[1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env)
            addr,link=C['replay'](objects,{},d,(),False);require(max(addr.values())<V['DATA'],'image extent')
            expected=(1,1) if neg else (0,0)
            logs=guest(p/'bin',d,addr,env,expected,False)
            r.update(status='PASS',checks=n,expected=list(expected),source_sha256=sha(src),objects=[sha(o) for o in objects],**link,**logs)
        except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
        print(r['status'],name,r.get('checks'),r.get('error',''),flush=True)
        return r
    rows=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=3) as pool:
        for r in pool.map(task,jobs):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
    bind()
    ok=[r for r in rows if r['status']=='PASS']
    result=dict(schema='gcc-pdp6-byte-context-v462',parents=ANCHORS,compiler_sha256=sha(cc),script_sha256=sha(__file__),replay_sha256=sha(a.replay),oracle_sha256=sha(ROOT/'tools/test-gcc-pdp6-byte-memory-exec-v277.py'),rows=rows,counts=dict(Counter(r['status'] for r in rows)),planned=len(jobs),positive_contexts=sum(len(r['indices']) for r in ok if not r['negative']),positive_checks=2*sum(r['checks'] for r in ok if not r['negative']),model_runs=2*len(ok),negative_model_runs=2*sum(r['negative'] for r in ok),full_context_complete=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',result['counts'],result['positive_contexts'],result['positive_checks'],result['negative_model_runs'],flush=True)
    require(len(ok)==len(jobs),'review required')
if __name__=='__main__':main()
