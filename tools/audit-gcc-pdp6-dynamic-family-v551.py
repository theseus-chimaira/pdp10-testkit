#!/usr/bin/env python3
"""Replay the existing repaired dynamic-family probes, not guest matrices.

Exact recognizer/length/sequence identity admits retained no-library
result evidence. Preserve changed contexts for independent review.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def read(p,h=None):
    if h is not None:require(sha(p)==h,'anchor '+str(p))
    return json.loads(Path(p).read_text())
def markers(p):
    return [l for l in p.read_text().splitlines() if l.startswith(('CASE ','REJECT ','DONE ','LENGTH '))]
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=4)
    arg=ap.parse_args();p,w=arg.prefix.resolve(),arg.work.resolve();w.mkdir()
    dep=read(M/'PDP6-GCC-PHASE-G-CURRENT-FAMILY-PRODUCER-20261209-V550.json','e0b6b32ccc10973ec564efc75164ac4586d7b1596b2efa6168944df37c27d837')
    sys=read(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';ccsha=dep['compiler_sha256']
    def bind():
        require(sha(cc)==ccsha,'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'installed '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
    bind()
    old=read(M/'PDP6-GCC-COMBINED-REPAIR-20261208-V322.json','7514154c1dc11c09669674123834b8bb74754cddb150de10ee500a7169002e9e')
    base=Path(old['private_work'])
    q=read(base/'replay-v322.json',old['reports']['replay-v322.json']);require(q['all_pass'],'repair status')
    reports={}
    for x in q['rows']:
        n=x['suite']
        if n.startswith('copy-eight'):continue
        f=base/'replay-v322'/(n+'.json')
        reports[n]=(f,read(f,x['report_sha256']))
    for n,h in (
        ('SCALAR-ADDRESS-20261208-V315','e09b6ed8b18f1e1ec17f6e74299c24d451996127d64ef988accaa93ebb329369'),
        ('WORD-TRANSFERS-20261208-V317','3c528ff9f1fcca833e510f1a473c50e7f101a0179772aac5914d57b6968473a2'),
        ('POINTER-CLAMPS-20261208-V321','63fe753cfc203659a172eaeec3c511f8235f9301bb67116f5f71406364a108c4')):
        m=read(M/('PDP6-GCC-'+n+'.json'),h)
        for k,h in m['reports'].items():
            f=Path(m['private_work'])/k;reports[f.stem]=(f,read(f,h))
    jobs=[]
    for n,(f,r) in reports.items():
        require(len(r['profiles'])==4 and all(z['status']=='PASS' for z in r['profiles']),'prior profiles')
        for z in r['profiles']:jobs.append((n,f.with_suffix('')/z['profile'],z,r))
    require(len(jobs)==36,'profile extent')
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    def task(j):
        n,s,z,r=j;d=w/n/z['profile'];d.mkdir(parents=True)
        a=dict(family=n,profile=z['profile'],status='FAIL')
        try:
            require(sha(s/'gdb.log')==z['log_sha256'] and sha(s/'probe.gdb')==z['script_sha256'],'prior probe')
            for f in ('probe.gdb','seed.c'):shutil.copyfile(s/f,d/f)
            with (d/'gdb.log').open('xb') as f:subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=600)
            log=(d/'gdb.log').read_text();require('exited normally' in log and 'Python Exception' not in log and 'Traceback' not in log,'probe completion')
            b,c=markers(s/'gdb.log'),markers(d/'gdb.log')
            before={int(f.stem[4:]):sha(f) for f in s.glob('seq-*.s')}
            after={int(f.stem[4:]):sha(f) for f in d.glob('seq-*.s')}
            for x in z['observations']:
                if 'sequence_sha256' in x:require(before[x['index']]==x['sequence_sha256'],'old sequence')
            bm={int(l.split()[1]):l for l in b if l.startswith(('CASE ','REJECT '))}
            cm={int(l.split()[1]):l for l in c if l.startswith(('CASE ','REJECT '))}
            require(set(bm)==set(cm),'case extent')
            rows=[]
            for i,l in sorted(bm.items()):
                code=r['rows'][i]['code']
                exact=l==cm[i] and before.get(i)==after.get(i)
                rows.append(dict(index=i,code=code,operand=r['rows'][i],old=l,current=cm[i],old_sequence_sha256=before.get(i),sequence_sha256=after.get(i),status='EXACT' if exact else 'DELTA'))
            a.update(status='PASS_EXACT' if all(x['status']=='EXACT' for x in rows) and b==c and sha(s/'seed.s')==sha(d/'seed.s') else 'DELTA_REVIEW',rows=rows,seed_identical=sha(s/'seed.s')==sha(d/'seed.s'),log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'),counts=dict(Counter(x['status'] for x in rows)))
        except Exception as e:a['error']=str(e)
        (d/'result.json').write_text(json.dumps(a,sort_keys=True,indent=2)+'\n')
        return a
    rows=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=arg.jobs) as pool:
        for a in pool.map(task,jobs):
            rows.append(a);out.write(json.dumps(a,sort_keys=True)+'\n');out.flush()
            print(a['family'],a['profile'],a['status'],a.get('counts'),a.get('error',''),flush=True)
    bind()
    counts=Counter(x['status'] for a in rows for x in a.get('rows',[]))
    result=dict(schema='gcc-pdp6-dynamic-family-v551',compiler_sha256=ccsha,script_sha256=sha(__file__),rows=rows,counts=dict(Counter(a['status'] for a in rows)),contexts=dict(counts),prior_reports={n:dict(path=str(f),sha256=sha(f)) for n,(f,r) in reports.items()},guest_runs=0,qualification_complete=False)
    with arg.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('RESULT',result['counts'],dict(counts),flush=True)
if __name__=='__main__':main()
