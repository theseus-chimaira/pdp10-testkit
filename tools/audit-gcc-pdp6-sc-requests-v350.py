#!/usr/bin/env python3
"""Rebind historical SCmode transaction oracles to current natural images.

Verify exact source/object/image/map and model identities. Execute the
unchanged observer against the current image, not its historical copy.
The independent request oracle checks active object ranges and ordering.
Retain ordinary guest outcomes only on exact image and map identity.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
S=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-sc-root-transactions-v206.py'))
G=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
require=G['require']
ANCHORS={
 'PDP6-GCC-PHASE-G-FINAL-LENGTH-20261208-V349.json':'2ff4e5aea72810ae78f329a46a48fe517177085e7e47b21adee2489adb3859a5',
 'PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json':'09100713f01779bcf3957eac764445de827ed6cc250bba1d71da006c7bc6f41c',
 'PDP6-GCC-SC-ROOT-TRANSACTIONS-20261206-V206.json':'3e7105b2bbb12354b4a14a3c71886deee32c0ff8d2e95bce74dc102b4f187f0e',
}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin=prefix/'bin'
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    live,natural,old=[load(M/n,h) for n,h in ANCHORS.items()];require(sha(ROOT/'tools/test-gcc-pdp6-sc-root-transactions-v206.py')==old['script_sha256'],'oracle identity')
    nw=Path(natural['work']);rows=load(nw/'linked.json',natural['reports']['linked.json']);guests=load(nw/'guests.json',natural['reports']['guests.json']);current={x['cell']:x for x in rows['rows']};outcomes={x['cell']:x for x in guests['rows']};origin=Path.home()/'tmp/gcc-sc-static-v206.9FO7K1gx/grid-v206';obs=origin/'observer';exe=obs/'pdp6-aap-watch-v206';meta=old['observer']
    def bind():
        for k,h in live['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
        for k,h in live['installed_sha256'].items():require(sha(prefix/k)==h,'installation drift '+k)
        for k,h in meta['input_sha256'].items():require(sha(ROOT.parent/k)==h,'observer input '+k)
        for f,k in [('apr-batch-core-v1.c','generated_cpu_sha256'),('batch-watch-v206.c','adapter_sha256'),('pdp6-aap-watch-v206','observer_sha256')]:require(sha(obs/f)==meta[k],'observer identity '+f)
    bind();env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    def marks(t):return [l for l in t.splitlines() if l.startswith(('WATCH202 ','BASE206 '))]
    def results(t):return [l for l in t.splitlines() if l.startswith(('P10RUN_STOP_V1 ','P10RUN_WORD_V1 '))]
    def task(r):
        n='%s-%d-%s-%s'%(r['kind'],r['bits'],r['arch'],r['opt']);cell='sc-root-'+n;x=current[cell];q=outcomes[cell];s=origin/n;d=w/n;d.mkdir();src=nw/'audit'/cell
        for f,k in [('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('watch.log','trace_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')]:require(sha(s/f)==r[k],'historical artifact '+n+' '+f)
        require((s/'oracle.c').read_text()==S['source'](r['kind']),'oracle generation');require(x['source_sha256']==r['input_sha256'] and x['object_sha256']==r['object_sha256'],'current source/object');require(q['status'] in ('IDENTICAL','FRESH_PASS'),'current guest outcome')
        for f,k in [('guest.dxr','image_sha256'),('guest.map','map_sha256')]:require(sha(src/f)==x[k]==r[k]==q[k],'current link identity '+n)
        addr={s:int(v,8) for s,v in (l.split() for l in (src/'guest.map').read_text().splitlines())};require(json.loads(json.dumps(S['inspect'](s/'watch.log',addr,r['kind'])))==r['groups'],'historical request oracle')
        G['verify_logs'](s,addr,('aap.log','simh.log'),(0,0),[r['aap_log_sha256'],r['simh_log_sha256']])
        if q['status']=='FRESH_PASS':
            G['verify_logs'](nw/'guests'/cell,addr,('aap.log','simh.log'),(0,0),[q['aap_log_sha256'],q['simh_log_sha256']])
        batch=(s/'batch-v196.txt').read_text().splitlines();require(batch[0]=='P10RUN_BATCH_V1' and Path(batch[1]).resolve()==(s/'guest.dxr').resolve(),'batch identity');batch[1]=str(src/'guest.dxr');require([int(v,8) for v in batch[5:]]==[addr['__test_exit'],addr['fail_id']],'result addresses');(d/'batch.txt').write_text('\n'.join(batch)+'\n')
        e=dict(env,WATCH202_S='%o'%addr['watch_scalar'],WATCH202_P='%o'%addr['watch_pair'],WATCH202_M='%o'%addr['phase'],WATCH206_P='%o'%addr.get('watch_parameter',0));log=d/'watch.log'
        with log.open('wb') as f:subprocess.run([exe,d/'batch.txt'],env=e,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
        t=log.read_text();prior=(s/'watch.log').read_text();require(marks(t)==marks(prior) and results(t)==results(prior),'observer sequence changed '+n);groups=S['inspect'](log,addr,r['kind']);require(json.loads(json.dumps(groups))==r['groups'],'request oracle '+n);require('P10RUN_STOP_V1 HALT' in t,'halt');require(all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[k]) in t for i,k in enumerate(('__test_exit','fail_id'))),'result markers')
        # A spurious read of the first active target word must fail.
        lines=t.splitlines();target=groups[0]['events'][0][0];i=next(i for i,l in enumerate(lines) if l.startswith('WATCH202 ') and int(l.split()[1],8)==addr['phase']);lines.insert(i+1,'WATCH202 %06o 1 0'%target);bad=d/'extra-read.log';bad.write_text('\n'.join(lines)+'\n')
        try:S['inspect'](bad,addr,r['kind'])
        except ValueError:pass
        else:raise ValueError('extra read accepted '+n)
        print('PASS',n,flush=True);return dict(cell=cell,kind=r['kind'],intervals=len(groups),requests=sum(len(g['events']) for g in groups),groups=groups,trace_sha256=sha(log),batch_sha256=sha(d/'batch.txt'),negative_sha256=sha(bad),image_sha256=x['image_sha256'],map_sha256=x['map_sha256'],retained_model_runs=2,negative_controls=1)
    require(len(old['rows'])==48,'historical extent')
    with ThreadPoolExecutor(max_workers=4) as pool:out=list(pool.map(task,old['rows']))
    bind();report=dict(schema='gcc-pdp6-sc-requests-v350',parent_sha256=ANCHORS,script_sha256=sha(__file__),tool_sha256=live['tool_sha256'],installed_sha256=live['installed_sha256'],observer=meta,rows=out,counts=dict(profiles=len(out),fresh_observer_runs=len(out),marked_intervals=sum(x['intervals'] for x in out),sc_intervals=8*len(out),ordered_requests=sum(x['requests'] for x in out),retained_model_runs=2*len(out),negative_controls=len(out)),full_context_complete=False,classification_changed=False,guest_runs=0)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',report['counts'],flush=True)

if __name__=='__main__':main()
