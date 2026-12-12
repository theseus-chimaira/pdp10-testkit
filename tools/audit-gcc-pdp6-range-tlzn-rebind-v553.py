#!/usr/bin/env python3
"""Replay existing range and TLZN printers with frozen result anchors."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-dynamic-family-v551.py'))
sha,read,require=(V[k] for k in ('sha','read','require'))
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p,w=arg.prefix.resolve(),arg.work.resolve();w.mkdir()
    m=read(ROOT/'manifests/PDP6-GCC-PHASE-G-CURRENT-FAMILY-PRODUCER-20261209-V550.json','e0b6b32ccc10973ec564efc75164ac4586d7b1596b2efa6168944df37c27d837')
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';require(sha(cc)==m['compiler_sha256'],'compiler')
    old=read(ROOT/'manifests/PDP6-GCC-COMBINED-REPAIR-20261208-V322.json','7514154c1dc11c09669674123834b8bb74754cddb150de10ee500a7169002e9e')
    base=Path(old['private_work']);q=read(base/'prior-repairs-v323.json',old['reports']['prior-repairs-v323.json'])
    prior=next(r for r in q['rows'] if r['suite']=='repair-v301')
    r=read(base/'prior-repairs-v323/repair-v301.json',prior['report_sha256'])
    t=read(base/'tlzn-v322.json',old['reports']['tlzn-v322.json'])
    jobs=[('range',base/'prior-repairs-v323/repair-v301'/x['id'],x) for x in r['results'] if x['phase']=='printer' and x['id'].startswith('range-printer')]
    jobs += [('TLZN',base/'tlzn-v322'/x['cell'],x) for x in t['results']]
    require(len(jobs)==26,'extent')
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH','SIMH_PDP6'):env.pop(k,None)
    def task(j):
        kind,s,z=j;d=w/kind/s.name;d.mkdir(parents=True)
        a=dict(family=kind,cell=s.name,status='FAIL')
        try:
            require(sha(s/'gdb.log')==z['log_sha256'],'prior log')
            if 'script_sha256' in z:require(sha(s/'probe.gdb')==z['script_sha256'],'prior script')
            if 'sequence_sha256' in z:require(sha(s/'seq-000.s')==z['sequence_sha256'],'prior sequence')
            for f in ('probe.gdb','seed.c'):shutil.copyfile(s/f,d/f)
            with (d/'gdb.log').open('xb') as f:subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
            log=(d/'gdb.log').read_text();require(('exited normally' in log if kind=='TLZN' else '\nDONE\n' in log and ' killed]' in log) and 'Python Exception' not in log and 'Traceback' not in log,'completion')
            def marks(p):return [l for l in p.read_text().splitlines() if l.startswith(('CASE ','REJECT ','DONE ','BEFORE '))]
            b,c=marks(s/'gdb.log'),marks(d/'gdb.log')
            require(b==c,'recognition/length delta')
            before={f.name:sha(f) for f in s.glob('seq-*.s')};after={f.name:sha(f) for f in d.glob('seq-*.s')}
            require(before==after,'sequence delta');require(sha(s/'seed.s')==sha(d/'seed.s'),'seed')
            a.update(status='PASS_EXACT',cases=[list(map(int,l.split()[1:])) for l in c if l.startswith('CASE ')],sequences=after,log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'))
        except Exception as e:a['error']=str(e)
        print(kind,s.name,a['status'],a.get('error',''),flush=True);return a
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(task,jobs))
    result=dict(schema='gcc-pdp6-range-tlzn-rebind-v553',compiler_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,counts=dict(Counter(r['status'] for r in rows)),cases=sum(len(r.get('cases',[])) for r in rows),guest_runs=0)
    with arg.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('RESULT',result['counts'],result['cases'],flush=True)
if __name__=='__main__':main()
