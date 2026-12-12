#!/usr/bin/env python3
"""Bind actual initial spill-home decisions to existing H objects and conflicts."""
import collections, concurrent.futures, hashlib, json, os, re, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';prefix=Path(os.environ['PDP10_PREFIX']);sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();das=Path.home()/'tmp/gcc-phase-h-no-fold-v992.tzld4N/das-v992';cc=w/'compiler-v1828/cc1';matrix=w/'matrix-v1815/report.json';report=json.load(matrix.open());assert report['compiler_sha256']==sha(w/'compiler-v1813/cc1') and report['assembler_sha256']==sha(das);rows={r['cell']:r for r in report['rows']};manifest=root/'manifests/PDP6-GCC-PHASE-H-MATRIX-20261209-V591.json';parent=json.load(manifest.open());dep=json.load(open(root/'manifests/PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json'));corpus=Path(dep['corpus']['path']);assert sha(corpus)==dep['corpus']['sha256'];srcs={r['cell']:r for r in map(json.loads,corpus.open()) if r['domain']=='natural'};out=w/'spill-audit-v1832';out.mkdir();env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
jobs=[]
for g in parent['rows']:
 if g['arch']!='pdp6':continue
 v=g['variants']['O2'];s=next(srcs[q['cell']] for q in g['variants'].values() if q['cell'] in srcs);assert sha(s['source'])==v['source_sha256']==s['source_sha256'];jobs.append((v,s))
def task(j):
 v,s=j;cell=v['cell'];d=out/cell;d.mkdir();r=dict(cell=cell,status='FAIL')
 try:
  asm=d/'oracle.s';obj=d/'oracle.dobj';subprocess.run([prefix/'bin/pdp10-dec-none-gcc','-B'+str(cc.parent)+'/',*v['args'],'-da',s['source'],'-o',asm],cwd=d,env=env,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=60);subprocess.run([das,'-B','-C','-o',obj,asm],cwd=d,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=60);assert sha(obj)==rows[cell]['object_sha256'],'object identity';dump=list(d.glob('*.22.greg'));assert len(dump)==1;shares=[];nchecks=0
  for part in re.split(r'^;; Function ',dump[0].read_text(),flags=re.M)[1:]:
   hits=re.findall(r'^V1828: spill (\d+) shares (\d+)$',part,re.M)
   if not hits:continue
   names={};sizes={};groups={};conf={int(x):set(map(int,y.split())) for x,y in re.findall(r'^;; (\d+) conflicts:([^\n]*)$',part,re.M)};header=re.search(r'^;; \d+ regs to allocate:([^\n]*)$',part,re.M);assert header
   for match in re.finditer(r'\b(\d+(?:\+\d+)*)(?: \((\d+)\))?',header[1]):
    ids=list(map(int,match[1].split('+')))
    for i in ids:names[i]=ids[0];sizes[i]=int(match[2] or 1)
   for x,y in hits:
    x,y=int(x),int(y);assert x not in groups;members=groups.get(y,[y]);assert x in names and y in names and sizes[x]==sizes[y]==1
    for z in members:
     a,b=names[x],names[z];assert a!=b and a in conf and b in conf and a not in conf[b] and b not in conf[a],(cell,x,z);nchecks+=1
    members=members+[x]
    for z in members:groups[z]=members
    shares.append(dict(function=part.splitlines()[0],new=x,previous=y,words=sizes[x],members=members))
  lp=list(d.glob('*.12.loop'));assert len(lp)==1;retained=re.findall(r'^V1813: retain pair-word copy (\d+)$',lp[0].read_text(),re.M);r.update(status='PASS',object_sha256=sha(obj),source_sha256=sha(s['source']),conflict_dump_sha256=sha(dump[0]),loop_dump_sha256=sha(lp[0]),shares=shares,pairwise_checks=nchecks,retained_copies=len(retained))
 except Exception as e:r['error']=repr(e)
 print(cell,r['status'],len(r.get('shares',[])),r.get('error',''),flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:done=list(pool.map(task,jobs))
result=dict(schema='gcc-spill-home-audit-v1832',compiler_sha256=sha(cc),matrix_sha256=sha(matrix),corpus_sha256=sha(corpus),manifest_sha256=sha(manifest),counts=dict(collections.Counter(r['status'] for r in done)),shares=sum(len(r.get('shares',[])) for r in done),pairwise_checks=sum(r.get('pairwise_checks',0) for r in done),retained_copies=sum(r.get('retained_copies',0) for r in done),rows=done);(out/'report.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print('RESULT',result['counts'],result['shares'],result['pairwise_checks'],result['retained_copies']);raise SystemExit(any(r['status']!='PASS' for r in done))
