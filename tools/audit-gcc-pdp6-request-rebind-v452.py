#!/usr/bin/env python3
"""Replay 96 ordered-request oracles on the newly reconstructed v429 images.

Reuse the exact independent model/observer and oracle identities.
Reject extra and missing target requests for every current profile.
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
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-request-delta-v355.py'))
SPECS,require=V['SPECS'],V['require']
ANCHORS={
 'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json':'b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042',
 'PDP6-GCC-PHASE-G-CLEAN-DELTA-20261208-V355.json':'f6bf5922340d892625e555ca6cec2b533ff3897409fd1c834c50682305149d1f',
 'PDP6-GCC-PHASE-G-SC-REQUESTS-20261208-V350.json':'5fcd56c9ac68951e3cac3d181371ef17d9946afda470f75904849b2735f8d612',
 'PDP6-GCC-PHASE-G-PACKED-REQUESTS-20261208-V351.json':'efc38b4f1c54b0e65f06ce8599051448bf8e32e1176c84f7f728987b5c6da348',
}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p,h):
    require(sha(p)==h,'anchor '+str(p));return json.loads(Path(p).read_text())
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','link','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();p=a.prefix.resolve();w=a.work.resolve();w.mkdir()
    sys,base,root,packed=[load(M/n,h) for n,h in ANCHORS.items()]
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    def bind():
        require(sha(cc)==sys['compiler_sha256'],'compiler')
        for k,h in sys['files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
    bind()
    olddir=Path(base['request_work'])
    old=load(olddir/'requests.json',base['reports']['requests.json'])
    require(old['counts']=={'FRESH_PASS':96},'old matrix')
    # The completed link report binds actual v429 compiler output to
    # fresh DLINK images, independently reconstructed by the link oracle.
    current=json.loads(a.link.read_text())
    require(current['compiler_sha256']==sha(cc) and current['counts']=={'PASS':924},'link domain')
    rows={r['cell']:r for r in current['rows']}
    linkdir=a.link.parent/'link-v450'
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    observers={}
    for kind,(basepath,ver,script) in SPECS.items():
        meta=root['observer'] if kind=='root' else packed['observers'][kind]
        d=Path.home()/'tmp'/basepath;exe=d/('pdp6-aap-watch-v'+ver)
        for k,h in meta['input_sha256'].items():require(sha(ROOT.parent/k)==h,'model input '+k)
        for f,k in [('apr-batch-core-v1.c','generated_cpu_sha256'),('batch-watch-v'+ver+'.c','adapter_sha256'),(exe.name,'observer_sha256')]:
            require(sha(d/f)==meta[k],'observer '+f)
        require(sha(ROOT/'tools'/script)==old['oracle_sha256'][kind],'oracle')
        observers[kind]=(exe,runpy.run_path(str(ROOT/'tools'/script)),meta['observer_sha256'])
    def task(r):
        cell,kind=r['cell'],r['kind'];x=rows[cell];d=w/cell;d.mkdir()
        src=linkdir/cell;prior=olddir/'audit'/cell
        for f,k in [('guest.dxr','image_sha256'),('guest.map','map_sha256')]:
            require(sha(src/f)==x[k]==r[k],'exact current image/map '+cell)
        for f,k in [('watch.log','trace_sha256'),('batch.txt','batch_sha256'),('extra-read.log','negative_sha256')]:
            require(sha(prior/f)==r[k],'historical observer '+cell)
        addr={s:int(v,8) for s,v in (l.split() for l in (src/'guest.map').read_text().splitlines())}
        batch=(prior/'batch.txt').read_text().splitlines()
        require(batch[0]=='P10RUN_BATCH_V1' and len(batch)==7 and [int(v,8) for v in batch[5:]]==[addr['__test_exit'],addr['fail_id']],'batch')
        batch[1]=str(src/'guest.dxr');(d/'batch.txt').write_text('\n'.join(batch)+'\n')
        e=dict(env,WATCH202_S='%o'%addr['watch_scalar'],WATCH202_P='%o'%addr['watch_pair'],WATCH202_M='%o'%addr['phase'])
        if kind=='root':e['WATCH206_P']='%o'%addr.get('watch_parameter',0)
        exe,oracle,_=observers[kind]
        rootkind=cell.removeprefix('sc-root-').rsplit('-',3)[0]
        def inspect(f):
            if kind=='root':return oracle['inspect'](f,addr,rootkind)
            if kind=='wide':return oracle['inspect'](f,addr)
            return oracle['inspect'](f,addr,False)
        log=d/'watch.log'
        with log.open('wb') as f:subprocess.run([exe,d/'batch.txt'],env=e,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
        text=log.read_text()
        def marks(s):return [l for l in s.splitlines() if l.startswith(('WATCH202 ','BASE206 ','P10RUN_STOP_V1 ','P10RUN_WORD_V1 '))]
        require(marks(text)==marks((prior/'watch.log').read_text()),'request stream identity '+cell)
        require('P10RUN_STOP_V1 HALT' in text and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[k]) in text for i,k in enumerate(('__test_exit','fail_id'))),'result markers')
        groups=inspect(log);events=[g['events'] for g in groups] if kind=='root' else groups
        require(json.loads(json.dumps(groups))==r['groups'],'independent request oracle')
        require(len(groups)==r['intervals'] and sum(map(len,events))==r['requests'],'extent')
        lines=text.splitlines()
        i=next(i for i,l in enumerate(lines) if l.startswith('WATCH202 ') and int(l.split()[1],8)==addr['phase'])
        require(lines[i+1].startswith('WATCH202 ') and int(lines[i+1].split()[1],8)==events[0][0][0],'first active event')
        bads={'extra-read':lines[:i+1]+['WATCH202 %06o 1 0'%events[0][0][0]]+lines[i+1:],
              'missing-request':lines[:i+1]+lines[i+2:]}
        negatives={}
        for name,bad in bads.items():
            f=d/(name+'.log');f.write_text('\n'.join(bad)+'\n')
            try:inspect(f)
            except ValueError:pass
            else:raise ValueError('negative accepted '+cell+' '+name)
            negatives[name]=sha(f)
        print('PASS',cell,flush=True)
        return dict(cell=cell,kind=kind,status='PASS',intervals=len(groups),requests=sum(map(len,events)),groups=groups,trace_sha256=sha(log),batch_sha256=sha(d/'batch.txt'),negative_sha256=negatives,image_sha256=x['image_sha256'],map_sha256=x['map_sha256'],object_sha256=x['object_sha256'])
    with ThreadPoolExecutor(max_workers=3) as pool:out=list(pool.map(task,old['rows']))
    bind()
    result=dict(schema='gcc-pdp6-request-rebind-v452',parents=ANCHORS,compiler_sha256=sha(cc),link_report_sha256=sha(a.link),script_sha256=sha(__file__),observers={k:v[2] for k,v in observers.items()},rows=out,counts=dict(Counter(r['status'] for r in out)),intervals=sum(r['intervals'] for r in out),requests=sum(r['requests'] for r in out),negative_controls=sum(len(r['negative_sha256']) for r in out),full_context_complete=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',result['counts'],result['intervals'],result['requests'],result['negative_controls'],flush=True)
if __name__=='__main__':main()
