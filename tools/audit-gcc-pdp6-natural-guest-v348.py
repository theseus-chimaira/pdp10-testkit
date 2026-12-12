#!/usr/bin/env python3
"""Run only the changed v348 images and retain exact old model evidence."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/compare-gcc-pdp6-installed-v325.py'))
G=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
B=runpy.run_path(str(ROOT/'tools/run-gcc-pdp6-phase-g-batch-v335.py'))
sha,require=V['sha'],V['require']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','linked','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin=prefix/'bin';require(sha(a.linked)=='32714355aa4c0a0b17223d66ec278ae27a686d9556ddb5496a81b279f4e55a72','linked report');r=json.loads(a.linked.read_text());m=M/'PDP6-GCC-INSTALL-CANDIDATE-20261208-V325.json';require(sha(m)=='328a278236ba5a546cb802e238677745be1e5374557663b6cbdb92534a779b38','v325 manifest');v=json.loads(m.read_text());f=Path(v['private_work'])/'compare-v325.json';require(sha(f)==v['reports']['compare-v325.json'],'v325 report');old={x['cell']:x['candidate'] for x in json.loads(f.read_text())['rows']}
    def bind():
        for k,h in r['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
        for k,h in r['installed_sha256'].items():require(sha(prefix/k)==h,'installation drift '+k)
    bind();env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    state=dict(state='RUNNING',completed=0,passed=0,failed=0,planned=48);B['atomic_json'](w/'status.json',state)
    def job(x):
        n=x['cell'];d=a.linked.parent/'audit'/n;q=old[n];art=Path(q['artifact']);addr={s:int(v,8) for s,v in (l.split() for l in (d/'guest.map').read_text().splitlines())};require(sha(d/'guest.dxr')==x['image_sha256'] and sha(d/'guest.map')==x['map_sha256'],'current image');prioraddr={s:int(v,8) for s,v in (l.split() for l in (art/'guest.map').read_text().splitlines())};G['verify_logs'](art,prioraddr,('aap.log','simh.log'),(0,0),x['prior_log_sha256']);require(q['status']=='PASS' and sha(art/'guest.dxr')==q['image_sha256'] and sha(art/'guest.map')==q['map_sha256'],'prior image');
        if x['status']=='IDENTICAL':return dict(cell=n,status='IDENTICAL',image_sha256=x['image_sha256'],map_sha256=x['map_sha256'],logs=x['prior_log_sha256'],steps=q['steps'])
        t=w/n;t.mkdir();
        for name in ('guest.dxr','guest.map'):(t/name).write_bytes((d/name).read_bytes())
        try:
            logs=V['guest'](bin,t,addr,env,(0,0),False);steps=int((t/'aap.log').read_text().splitlines()[0].split()[-1]);return dict(cell=n,status='FRESH_PASS',image_sha256=x['image_sha256'],map_sha256=x['map_sha256'],steps=steps,old_steps=q['steps'],**logs)
        except Exception as e:return dict(cell=n,status='FAIL',error=str(e))
    rows=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for x in pool.map(job,sorted(r['rows'],key=lambda x:x['status']=='IDENTICAL')):
            rows.append(x)
            if x['status']!='IDENTICAL':
                state['completed']+=1;state['passed']+=x['status']=='FRESH_PASS';state['failed']+=x['status']=='FAIL';B['atomic_json'](w/'status.json',state);print(x['cell'],x['status'],x.get('error',''),flush=True)
    bind();counts=dict(Counter(x['status'] for x in rows));out=dict(schema='gcc-pdp6-natural-guest-v348',linked_sha256=sha(a.linked),script_sha256=sha(__file__),rows=rows,counts=counts,retained_model_runs=2*counts.get('IDENTICAL',0),fresh_model_runs=2*counts.get('FRESH_PASS',0),tool_sha256=r['tool_sha256'],installed_sha256=r['installed_sha256']);
    with a.output.open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    state.update(state='COMPLETE' if counts=={'IDENTICAL':876,'FRESH_PASS':48} else 'REVIEW_REQUIRED',report_sha256=sha(a.output));B['atomic_json'](w/'status.json',state);print(state,flush=True);require(state['state']=='COMPLETE','guest failures')

if __name__=='__main__':main()
