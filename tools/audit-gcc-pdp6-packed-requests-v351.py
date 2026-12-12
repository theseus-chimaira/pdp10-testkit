#!/usr/bin/env python3
"""Rebind packed dynamic scalar, partial-wide and SC request matrices.

Use the original independent physical-request oracles and exact observer
binaries. Recompute target addresses from the live qualified map, even
where the code differs from the original historical image. Never infer
ordered accesses from equal final values or an instruction count.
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
G=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
V=runpy.run_path(str(ROOT/'tools/compare-gcc-pdp6-installed-v325.py'))
require=G['require']
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
ANCHORS={
 'PDP6-GCC-PHASE-G-SC-REQUESTS-20261208-V350.json':'5fcd56c9ac68951e3cac3d181371ef17d9946afda470f75904849b2735f8d612',
 'PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json':'09100713f01779bcf3957eac764445de827ed6cc250bba1d71da006c7bc6f41c',
 'PDP6-GCC-PACKED-TRANSACTIONS-20261206-V202A.json':'7e8e131da03e91e8e8fa2caaef6aa1da3a1a17ead68cb7b4d47a86abb001a333',
 'PDP6-GCC-PACKED-WIDE-TRANSACTIONS-20261206-V203A.json':'0813247cd440a053a4107288b215df45a9c9147d4b49d171a96d69608292e31d',
 'PDP6-GCC-SC-TRANSACTIONS-20261206-V205.json':'f33360d5ea9ce4a723aa0a5ac701efc0eb0285442d5f352f4d4feaf700376a7c',
 'PDP6-GCC-PACKED-SCALAR-REGRESSION-20261206-V202A.json':'0486636c5fa0e4bfe4b70df0f1bb7c06da38f01b7244db3eabde58f63ff175d5',
 'PDP6-GCC-PACKED-WIDE-REGRESSION-20261206-V203A.json':'ba7da6382a025992374a23b9086656c9ddfa91dcac7312299dbb210b24b92bcc',
 'PDP6-GCC-INSTALL-CANDIDATE-20261208-V325.json':'328a278236ba5a546cb802e238677745be1e5374557663b6cbdb92534a779b38',
}
SPECS=(
 ('scalar','PACKED-TRANSACTIONS','202A','PACKED-SCALAR-REGRESSION','gcc-pdp6-packed-transactions-v202','gcc-packed-scalar-v202.KLHQL5us','semantic-v202a','watch-v202a-r2','test-gcc-pdp6-packed-transactions-v202.py'),
 ('wide','PACKED-WIDE-TRANSACTIONS','203A','PACKED-WIDE-REGRESSION','gcc-pdp6-packed-wide-transactions-v203','gcc-packed-width-v203.iNo9d35x','semantic-v203a','watch-v203a','test-gcc-pdp6-packed-wide-transactions-v203.py'),
 ('sc','SC-TRANSACTIONS','205',None,'sc-dynamic','gcc-packed-sc-v205.BqNSuPN2','grid-v205','grid-v205/observer','test-gcc-pdp6-sc-transactions-v205.py'),
)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin=prefix/'bin';tmp=Path.home()/'tmp'
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    manifests={n:load(M/n,h) for n,h in ANCHORS.items()};live,natural=list(manifests.values())[:2];nw=Path(natural['work']);current=load(nw/'linked.json',natural['reports']['linked.json']);guests=load(nw/'guests.json',natural['reports']['guests.json']);rows={x['cell']:x for x in current['rows']};outcomes={x['cell']:x for x in guests['rows']};v325=manifests['PDP6-GCC-INSTALL-CANDIDATE-20261208-V325.json'];previous=load(Path(v325['private_work'])/'compare-v325.json',v325['reports']['compare-v325.json']);prior={x['cell']:x['candidate'] for x in previous['rows']};require(len(rows)==len(outcomes)==len(prior)==924,'natural extent')
    def bind():
        for k,h in live['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
        for k,h in live['installed_sha256'].items():require(sha(prefix/k)==h,'installation drift '+k)
    bind();env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(tmp))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    def addr(d):return {s:int(v,8) for s,v in (l.split() for l in (d/'guest.map').read_text().splitlines())}
    def events(t):return [l for l in t.splitlines() if l.startswith('WATCH202 ')]
    allrows=[];observers={}
    for kind,tag,ver,sem,stem,base,sub,watch,script in SPECS:
        old=manifests['PDP6-GCC-%s-20261206-V%s.json'%(tag,ver)];model=old['observer'];origin=tmp/base;obs=origin/watch;exe=obs/'pdp6-aap-watch-v202';oracle=runpy.run_path(str(ROOT/'tools'/script));require(sha(ROOT/'tools'/script)==old['script_sha256'],'oracle identity '+kind)
        def check_observer():
            for k,h in model['input_sha256'].items():require(sha(ROOT.parent/k)==h,'model source '+k)
            for f,k in [('apr-batch-core-v1.c','generated_cpu_sha256'),('batch-watch-v202.c','adapter_sha256'),('pdp6-aap-watch-v202','observer_sha256')]:require(sha(obs/f)==model[k],'observer identity '+kind+' '+f)
        check_observer();observers[kind]=model
        semantic=manifests['PDP6-GCC-%s-20261206-V%s.json'%(sem,ver)] if sem else old
        if sem:require(old['semantic_sha256']==sha(M/('PDP6-GCC-%s-20261206-V%s.json'%(sem,ver))),'semantic anchor');fixture=(ROOT/'tests/semantic/regression'/(stem+'.c')).read_bytes()
        else:fixture=oracle['source']().encode('ascii')
        previous_rows={(x['bits'],x['arch'],x['opt']):x for x in semantic['rows'] if sem is None or x['fixture']==stem+'.c'};require(len(previous_rows)==len(old['rows'])==16,'family extent '+kind)
        def inspect(log,addresses):return oracle['inspect'](log,addresses) if kind=='wide' else oracle['inspect'](log,addresses,False)
        def task(r):
            key=tuple(r[k] for k in ('bits','arch','opt'));n='%d-%s-%s'%key;cell='main-candidate-'+n+'-'+stem if sem else stem+'-'+n;x=rows[cell];q=outcomes[cell];h=previous_rows[key];s=origin/sub/('candidate-'+n+'-'+stem if sem else n);plog=obs/('candidate-'+n+'.log') if sem else s/'watch.log';d=w/kind/n;d.mkdir(parents=True);src=nw/'audit'/cell
            for f,k in [('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')]:require(sha(s/f)==h[k],'old artifact '+cell+' '+f)
            require((s/'oracle.c').read_bytes()==fixture and x['source_sha256']==h['input_sha256'],'source '+cell);require(sha(plog)==r.get('log_sha256',r.get('trace_sha256')) and r['image_sha256']==h['image_sha256'],'old trace '+cell);oldaddr=addr(s);require(json.loads(json.dumps(inspect(plog,oldaddr)))==r['groups'],'historical oracle '+cell);G['verify_logs'](s,oldaddr,('aap.log','simh.log'),(0,0),[h['aap_log_sha256'],h['simh_log_sha256']])
            for f,k in [('guest.dxr','image_sha256'),('guest.map','map_sha256')]:require(sha(src/f)==x[k]==q[k],'current link '+cell)
            require(sha(src/'oracle.dobj')==x['object_sha256'],'current object');addresses=addr(src)
            if q['status']=='FRESH_PASS':gd=nw/'guests'/cell;logs=[q['aap_log_sha256'],q['simh_log_sha256']]
            else:
                require(q['status']=='IDENTICAL','current guest status');z=prior[cell];gd=Path(z['artifact']);logs=q['logs'];require(z['status']=='PASS' and logs==[z['aap_log_sha256'],z['simh_log_sha256']],'prior result')
            require(sha(gd/'guest.dxr')==x['image_sha256'] and sha(gd/'guest.map')==x['map_sha256'],'current guest artifact');G['verify_logs'](gd,addresses,('aap.log','simh.log'),(0,0),logs)
            batch=(s/'batch-v196.txt').read_text().splitlines();require(batch[0]=='P10RUN_BATCH_V1' and Path(batch[1]).resolve()==(s/'guest.dxr').resolve(),'old batch');require([int(v,8) for v in batch[5:]]==[oldaddr['__test_exit'],oldaddr['fail_id']],'old result addresses');batch[1]=str(src/'guest.dxr');batch[5:]=['%o'%addresses[k] for k in ('__test_exit','fail_id')];(d/'batch.txt').write_text('\n'.join(batch)+'\n')
            e=dict(env,WATCH202_S='%o'%addresses['watch_scalar'],WATCH202_P='%o'%addresses['watch_pair'],WATCH202_M='%o'%addresses['phase']);log=d/'watch.log'
            with log.open('wb') as f:subprocess.run([exe,d/'batch.txt'],env=e,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
            t=log.read_text();require('P10RUN_STOP_V1 HALT' in t and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addresses[k]) in t for i,k in enumerate(('__test_exit','fail_id'))),'guest result '+cell);groups=inspect(log,addresses);identical=x['image_sha256']==h['image_sha256'] and x['map_sha256']==h['map_sha256']
            if identical:require(events(t)==events(plog.read_text()),'identical image requests changed '+cell)
            # Both extra and missing requests must be rejected, independently
            # of the ordinary guest result and the historical trace.
            lines=t.splitlines();i=next(i for i,l in enumerate(lines) if l.startswith('WATCH202 ') and int(l.split()[1],8)==addresses['phase']);require(lines[i+1].startswith('WATCH202 ') and int(lines[i+1].split()[1],8)==groups[0][0][0],'first active event');extra=lines[:i+1]+['WATCH202 %06o 1 0'%groups[0][0][0]]+lines[i+1:];missing=lines[:i+1]+lines[i+2:];negative={}
            for label,bad in [('extra-read',extra),('missing-request',missing)]:
                f=d/(label+'.log');f.write_text('\n'.join(bad)+'\n')
                try:inspect(f,addresses)
                except ValueError:pass
                else:raise ValueError('negative accepted '+cell+' '+label)
                negative[label]=sha(f)
            print('PASS',kind,n,'identical' if identical else 'changed',flush=True);return dict(cell=cell,kind=kind,identical_historical_image=identical,object_identical=x['object_sha256']==h['object_sha256'],groups=groups,intervals=len(groups),requests=sum(map(len,groups)),trace_sha256=sha(log),batch_sha256=sha(d/'batch.txt'),negative_sha256=negative,object_sha256=x['object_sha256'],image_sha256=x['image_sha256'],map_sha256=x['map_sha256'],current_guest_log_sha256=logs)
        with ThreadPoolExecutor(max_workers=4) as pool:allrows.extend(pool.map(task,old['rows']))
        check_observer();bind()
    require(len(allrows)==48 and len({x['cell'] for x in allrows})==48,'complete domain');report=dict(schema='gcc-pdp6-packed-requests-v351',parent_sha256=ANCHORS,script_sha256=sha(__file__),observers=observers,installed_sha256=live['installed_sha256'],tool_sha256=live['tool_sha256'],rows=allrows,counts=dict(profiles=len(allrows),identical_historical_images=sum(x['identical_historical_image'] for x in allrows),changed_historical_objects=sum(not x['object_identical'] for x in allrows),fresh_observer_runs=len(allrows),marked_intervals=sum(x['intervals'] for x in allrows),ordered_requests=sum(x['requests'] for x in allrows),negative_controls=sum(len(x['negative_sha256']) for x in allrows),retained_current_guest_outcomes=2*len(allrows)),full_context_complete=False,classification_changed=False,guest_runs=0)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',report['counts'],flush=True)

if __name__=='__main__':main()
