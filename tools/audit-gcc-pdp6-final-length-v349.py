#!/usr/bin/env python3
"""Measure current final printer boundaries without changing the compiler.

Replay the 24 historical v283 profiles, and a stratified selection of
current natural cells. Do not equate upper bounds with underestimates.
Record changed sequences and their exact current object provenance.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import shlex
import subprocess
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
R=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-length-rebind-v283.py'))
sha,require=R['sha'],R['require']
ANCHORS={
 'PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json':'09100713f01779bcf3957eac764445de827ed6cc250bba1d71da006c7bc6f41c',
 'PDP6-GCC-PHASE-G-NATURAL-PRODUCER-20261208-V346.json':'f808b2ce33370a20db58fb7efcbb9c3775c4e92712a24793d09085f78632f2a4',
 'PDP6-GCC-LENGTH-REBIND-20261207-V283.json':'57ee6eb3630f7d019281f6832866a921f423e4ca717a7dedbe92b44850981026',
}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();cc=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';bin=prefix/'bin'
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    live,prod,old=[load(M/n,h) for n,h in ANCHORS.items()];pw=Path(prod['work']);oldw=Path(old['private_work'])/'rebind-r2-v283';base=load(Path(old['private_work'])/'rebind-r2-v283.json',old['report_sha256']);current=load(pw/'result.json',prod['report_sha256']);links=load(Path(live['work'])/'linked.json',live['reports']['linked.json']);lrows={x['cell']:x for x in links['rows']}
    def bind():
        for k,h in live['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
        for k,h in live['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
    bind();env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(k,None)
    jobs=[]
    for x in base['profiles']:
        require(x['status']=='PASS','prior profile');name=x['id'].split(':',1)[1];d=oldw/name;require(sha(d/'boundaries.json')==x['boundary_sha256'] and sha(d/'trace.log')==x['log_sha256'] and sha(d/'new.dobj')==x['object_sha256'],'prior length evidence');jobs.append(('historical',name,d,x))
    require(len(jobs)==24,'historical extent')
    # Cover all target/ABI/optimization profiles, taking the smallest
    # cell in each to bound GDB overhead, plus all twelve changed
    # length declaration cells from v346 (without duplication).
    buckets={}
    for x in current['rows']:
        r=lrows[x['cell']];key=(r['arch'],r['bits'],r['opt']);best=buckets.get(key)
        if best is None or x['annotation_records']<best['annotation_records']:buckets[key]=x
    selected={x['cell']:x for x in buckets.values()}
    selected.update({x['cell']:x for x in current['rows'] if any(x['annotation_delta'].values())});require(len(buckets)==16,'profile extent')
    for n,x in sorted(selected.items()):jobs.append(('natural',n,pw/n,x))
    print('RUN',len(jobs),'profiles',flush=True)
    template=(oldw/base['profiles'][0]['id'].split(':',1)[1]/'trace.gdb').read_text();pre=template[:template.index('\nrun ')+1]
    def job(j):
        kind,n,s,x=j;d=w/kind/n;d.mkdir(parents=True);r=dict(kind=kind,cell=n,status='FAIL')
        try:
            (d/'oracle.c').write_bytes((s/'oracle.c').read_bytes())
            if kind=='historical':
                script=(s/'trace.gdb').read_text();require(script.startswith(pre),'historical trace site');expected=None
            else:
                require(sha(s/'command.json')==x['command_sha256'] and sha(s/'oracle.c')==x['source_sha256'],'natural source/command');cmd=json.loads((s/'command.json').read_text());require(Path(cmd[0]).resolve()==cc.resolve(),'current driver');script=pre+'run '+shlex.join(cmd[1:])+'\n';expected=x['assembly_sha256']
            (d/'trace.gdb').write_text(script)
            with (d/'trace.log').open('wb') as f:subprocess.run(['gdb','-nx','-batch','-x','trace.gdb',cc],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=300)
            log=(d/'trace.log').read_text();require('exited normally' in log and 'Python Exception' not in log and 'Traceback' not in log,'trace completion');rows=R['trace'](d);require(rows,'no boundaries')
            if expected:require(sha(d/'oracle.s')==expected,'traced assembly changed')
            with (d/'as.log').open('wb') as f:subprocess.run([bin/'das','-B','-F','-C','-o',d/'root.dobj',d/'oracle.s'],env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
            if kind=='natural':require(sha(d/'root.dobj')==x['object_sha256'],'natural object changed')
            under=[z for z in rows if z['final_length']<z['emitted']];over=[z for z in rows if z['final_length']>z['emitted']];(d/'boundaries.json').write_text(json.dumps(rows,sort_keys=True)+'\n');counts=Counter((z['code'],z['alternative'],z['length'],z['final_length'],z['emitted'],z['variable']) for z in rows);r.update(status='PASS_OBSERVED',calls=len(rows),under=len(under),over=len(over),lengths=[[list(k),v] for k,v in sorted(counts.items())],under_examples=under[:12],source_sha256=sha(d/'oracle.c'),assembly_sha256=sha(d/'oracle.s'),object_sha256=sha(d/'root.dobj'),trace_sha256=sha(d/'trace.log'),boundaries_sha256=sha(d/'boundaries.json'))
        except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
        print(kind,n,r['status'],r.get('under'),r.get('over'),r.get('error',''),flush=True);return r
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(job,jobs))
    bind();counts=Counter(x['status'] for x in rows);groups=Counter()
    for x in rows:
        for k,n in x.get('lengths',[]):groups[tuple(k)]+=n
    out=dict(schema='gcc-pdp6-final-length-v349',parent_sha256=ANCHORS,script_sha256=sha(__file__),installed_sha256=live['installed_sha256'],tool_sha256=live['tool_sha256'],rows=rows,counts=dict(counts),calls=sum(x.get('calls',0) for x in rows),under=sum(x.get('under',0) for x in rows),over=sum(x.get('over',0) for x in rows),groups=[[list(k),v] for k,v in sorted(groups.items())],historical_profiles=24,natural_profiles=len(selected),classification_changed=False,full_length_complete=False)
    with a.output.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',out['counts'],out['calls'],out['under'],out['over'],flush=True)

if __name__=='__main__':main()
