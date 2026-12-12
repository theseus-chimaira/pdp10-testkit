#!/usr/bin/env python3
"""Prove all 1024 target objects against qualified V598/V591 with the clean production driver."""
import collections, concurrent.futures, hashlib, json, os, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]); w.mkdir(); cc=Path(sys.argv[2]).resolve(); root=Path(sys.argv[3]).resolve(); M=root/'manifests'; prefix=Path(os.environ['PDP10_PREFIX']); b=prefix/'bin'; stage='-B'+str(cc.parent)+'/'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
parent=M/'PDP6-GCC-PHASE-H-MATRIX-20261209-V591.json'; assert sha(parent)=='ba7131e8d1d379fba4055af13f87ef119bd4c276c4b62e279d1a96dadd0313f9'; matrix=json.loads(parent.read_text())
dep=json.loads((M/'PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json').read_text()); cp=Path(dep['corpus']['path']); assert sha(cp)==dep['corpus']['sha256']
for n,h in dep['installed_files'].items():
    if n.endswith('/libgcc.a') or n.endswith('/libp10c-v2.a'):assert sha(prefix/n)==h,n
q=Path('/home/theseus/tmp/gcc-phase-h-integer-record-coordinate-v872.2ZQ75P6t/matrix-v872/report.json'); assert sha(q)=='a8a61082dda428e152c540d9e9cf98b1400cb1939ad0f35c74ca72f75f92c6aa'; target={r['cell']:r['object_sha256'] for r in json.loads(q.read_text())['rows']}; assert len(target)==1024
srcs={r['cell']:r for r in map(json.loads,cp.read_text().splitlines()) if r['domain']=='natural'}
env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','CPATH','C_INCLUDE_PATH','DAS_SCRATCH'):env.pop(k,None)
assert Path(subprocess.check_output([b/'pdp10-dec-none-gcc',stage,'-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==cc
jobs=[]
for g in matrix['rows']:
    for opt,v in g['variants'].items():
        v=dict(v,object_sha256=target[v['cell']])
        s=srcs.get(v['cell']) or next(srcs[q['cell']] for q in g['variants'].values() if q['cell'] in srcs)
        assert sha(s['source'])==v['source_sha256']; jobs.append((v,s))
assert len(jobs)==1024

def task(job):
    v,s=job; d=w/v['cell'];d.mkdir(); asm=d/'oracle.s'; obj=d/'oracle.dobj'; r=dict(cell=v['cell'],expected=v['object_sha256'])
    try:
        with (d/'compile.log').open('wb') as out:subprocess.run([b/'pdp10-dec-none-gcc',stage,*v['args'],s['source'],'-o',asm],env=env,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=60)
        with (d/'assemble.log').open('wb') as out:subprocess.run([b/'das','-B','-F','-C','-o',obj,asm],env=env,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=60)
        r.update(actual=sha(obj),status='EXACT' if sha(obj)==v['object_sha256'] else 'DIFFERENT')
    except Exception as e:r.update(status='FAIL',error=str(e))
    return r
rows=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex,(w/'progress.jsonl').open('x') as out:
    for f in concurrent.futures.as_completed([ex.submit(task,j) for j in jobs]):
        r=f.result();rows.append(r);out.write(json.dumps(r)+'\n');out.flush()
        if len(rows)%100==0 or r['status']!='EXACT':print(len(rows),r['cell'],r['status'],r.get('error',''),flush=True)
counts=dict(collections.Counter(r['status'] for r in rows));(w/'report.json').write_text(json.dumps(dict(schema='gcc-pdp6-phase-h-production-identity-v876',parent_sha256=sha(parent),compiler_sha256=sha(cc),script_sha256=sha(__file__),rows=sorted(rows,key=lambda x:x['cell']),counts=counts),indent=2,sort_keys=True)+'\n');print('RESULT',counts,flush=True)
