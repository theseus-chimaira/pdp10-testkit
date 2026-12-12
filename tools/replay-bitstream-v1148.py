#!/usr/bin/env python3
"""Rebind the V681 result oracle and V689 timing experiment to V1147."""
import collections, concurrent.futures, json, os, re, runpy, sys
from pathlib import Path
w=Path(sys.argv[1]); root=Path.home()/'git/pdp10-testkit'; sys.path.insert(0,str(root/'tools')); t=runpy.run_path(str(root/'tools/test-gcc-pdp6-signed-storehi-exec-v681.py')); v=runpy.run_path(str(root/'tools/measure-gcc-pdp6-phase-h-v588.py')); sha=t['sha']; C,L=t['C'],t['L']; O=C['O']; data=t['DATA']; prefix=Path(os.environ['PDP10_PREFIX']); b=prefix/'bin'; das=Path.home()/'tmp/gcc-phase-h-no-fold-v992.tzld4N/das-v992'; env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
work=w/'replay-v1148';work.mkdir();crt=work/'crt.dobj'; L['run']([das,'-c','-o',crt,root/'support/crt0-upstream-v1.s'],work/'crt.log',env)
versions=(1134,1142,1143); reports={n:json.loads((w/('printer-v%d.json'%n)).read_text()) for n in versions}; assert all(r['cases']==336 and not r['errors'] and not r['deviations'] and not r['rejected'] for r in reports.values()); cases=((18,0),(18,18),(16,2),(16,20),(1,0),(1,1),(1,20),(1,21),(1,35));jobs=[]
for n in versions:
 for bits in (71,72):
  profile='pdp6-%d'%bits; entries={q['profile']:{x['index']:x for x in q['results']} for q in reports[n]['profiles']}; rows=reports[n]['rows']
  for i,c in enumerate(rows):
   if not c['vol']:continue
   if not (c['shape']=='reg' or c['shape']=='slot' and (c['a'],c['p'])==(1,14) or c['shape']=='constant' and c['size']==1):continue
   f=w/('printer-v%d'%n)/profile/('seq-%03d.s'%i); g=w/('printer-v%d'%n)/('base-%d'%bits)/f.name; x=entries[profile][i];assert sha(f)==x['sequence_sha256']==sha(g)==entries['base-%d'%bits][i]['sequence_sha256'];seq=f.read_text(); vc=dict(c,shape='reg',p=4 if c['a']!=4 else 3) if c['shape']=='constant' else c; vv=list(t['vectors'](vc));assert len(vv)==36
   if c['shape']=='constant':
    vi=cases.index((c['size'],c['start']));vv=[vv[k*9+vi] for k in range(4)];assert 'bitdata' in seq;seq=seq.replace('bitdata','0%o'%data)
   jobs.append((n,bits,i,c,x,seq,vv,False))
   if i==42:jobs.append((n,bits,i,c,x,seq,vv[:1],True))
def build(d,bits,source,negative=False):
 src=d/'oracle.s';src.write_text(source,encoding='ascii');obj=d/'oracle.dobj';L['run']([das,'-c','-o',obj,src],d/'assemble.log',env);roots=[crt,obj]; image=d/'guest.dxr';mp=d/'guest.map';L['run']([b/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',image,'-M',mp,*roots],d/'link.log',env);addr,link=C['replay'](roots,{},d,(),False);logs=t['guest'](b,d,addr,env,(1,1) if negative else (0,0),False);return addr,link,logs

def task(j):
 n,bits,i,c,x,seq,vv,neg=j;name='%d-%d-%03d-%s'%(n,bits,i,'neg' if neg else 'guest');d=work/name;d.mkdir();r=dict(version=n,bits=bits,index=i,shape=c['shape'],negative=neg,checks=len(vv),sequence_sha256=x['sequence_sha256'],status='FAIL')
 try:
  addr,link,logs=build(d,bits,t['harness'](seq,vv,neg),neg);r.update(status='PASS',source_sha256=sha(d/'oracle.s'),object_sha256=sha(d/'oracle.dobj'),**link,**logs)
 except Exception as e:r['error']=str(e)
 print(name,r['status'],r.get('error',''),flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:done=list(pool.map(task,jobs))
report=dict(schema='gcc-bitstream-replay-v1148',printer_reports={n:sha(w/('printer-v%d.json'%n)) for n in versions},oracle_sha256=sha(root/'tools/test-gcc-pdp6-signed-storehi-exec-v681.py'),assembler_sha256=sha(das),rows=done,counts=dict(collections.Counter(r['status'] for r in done)),positive_checks=2*sum(r['checks'] for r in done if not r['negative'] and r['status']=='PASS'),negative_runs=2*sum(r['negative'] and r['status']=='PASS' for r in done));(work/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],report['positive_checks'],report['negative_runs'],flush=True)
raise SystemExit(any(r['status']!='PASS' for r in done))
