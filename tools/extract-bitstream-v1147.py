#!/usr/bin/env python3
"""Rebind V680 strict printer extraction to V1134/V1142/V1143."""
import collections, concurrent.futures, json, os, runpy, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]); root=Path.home()/'git/pdp10-testkit'; p=Path.home()/'tmp'; sys.path.insert(0,str(root/'tools')); t=runpy.run_path(str(root/'tools/test-gcc-pdp6-signed-storehi-length-v680.py')); sha=t['sha']; rows=t['cases'](); rows=[c for c in rows if c['code']==80]; versions={1134:p/'gcc-kcc-regalloc-v1128.mLEU1q/compiler-v1134/cc1',1142:p/'gcc-kcc-note-only-v1140.NXZPcH/compiler-v1142/cc1',1143:p/'gcc-kcc-note-only-v1140.NXZPcH/compiler-v1143/cc1'}
assert len(rows)>0
jobs=[(v,a,b) for v in versions for a in ('base','pdp6') for b in (71,72)]
def task(j):
 v,a,b=j; cc=versions[v]; d=w/('printer-v%d'%v)/('%s-%d'%(a,b));d.mkdir(parents=True); (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n'); s=t['script'](a,b,rows,'O2');assert s.count("if got!=c['code']:")==1;s=s.replace("if got!=c['code']:",'if got!=83:');(d/'probe.gdb').write_text(s)
 try:
  subprocess.run([cc,'-quiet','-march='+a,'-mlong-long-%dbit'%b,'-O2','seed.c','-o','plain.s'],cwd=d,check=True,timeout=60)
  with (d/'gdb.log').open('wb') as f:subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
  log=(d/'gdb.log').read_text();assert 'DONE %d'%len(rows) in log and 'exited normally' in log and sha(d/'seed.s')==sha(d/'plain.s'); results=[]; rejects=[]
  for l in log.splitlines():
   if l.startswith('REJECT '):rejects.append(list(map(int,l.split()[1:])));continue
   if not l.startswith('CASE '):continue
   i,code,alt,length=map(int,l.split()[1:]);f=d/('seq-%03d.s'%i);n=len(t['instructions'](f.read_text()));results.append(dict(index=i,code=code,alternative=alt,length=length,emitted=n,sequence_sha256=sha(f)))
  assert sorted([r['index'] for r in results]+[r[0] for r in rejects])==list(range(len(rows))); r=dict(version=v,profile='%s-%d'%(a,b),results=results,rejected=rejects,log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'));print(j,len(results),'deviations',sum(x['length']!=x['emitted'] for x in results),'rejects',rejects,flush=True);return r
 except Exception as e: print(j,'ERROR',repr(e),flush=True);return dict(version=v,profile='%s-%d'%(a,b),error=repr(e))
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex: results=list(ex.map(task,jobs))
for v,cc in versions.items():
 a=[r for r in results if r['version']==v];errors=[r for r in a if 'error'in r]; profiles=[r for r in a if 'error'not in r];p=dict(schema='gcc-bitstream-printer-v1147',cc1_sha256=sha(cc),rows=rows,profiles=profiles,errors=errors,cases=sum(len(r['results']) for r in profiles),rejected=sum(len(r['rejected']) for r in profiles),deviations=sum(x['length']!=x['emitted'] for r in profiles for x in r['results']));(w/('printer-v%d.json'%v)).write_text(json.dumps(p,indent=2,sort_keys=True)+'\n');print(v,p['cases'],p['deviations'],p['rejected'],len(errors),flush=True)
