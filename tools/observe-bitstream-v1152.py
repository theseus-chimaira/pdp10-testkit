#!/usr/bin/env python3
"""Check S=1 target request order with the existing V202/V263 observer."""
import collections, concurrent.futures, json, os, runpy, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';sys.path.insert(0,str(root/'tools'));t=runpy.run_path(str(root/'tools/test-gcc-pdp6-signed-storehi-exec-v681.py'));h=t['T'];C,L=t['C'],t['L'];sha=t['sha'];data,slot=t['DATA'],t['SLOT'];mark=data+4;h['requests'].__globals__['MARK']=mark;b=Path(os.environ['PDP10_PREFIX'])/'bin';das=Path.home()/'tmp/gcc-phase-h-no-fold-v992.tzld4N/das-v992';env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
work=w/'observer-v1152';work.mkdir();ob=work/'observer';ob.mkdir();exe,model=h['V']['OBS']['observer'](ob);crt=work/'crt.dobj';L['run']([das,'-c','-o',crt,root/'support/crt0-upstream-v1.s'],work/'crt.log',env);versions=(1134,1142,1143);reports={n:json.loads((w/('printer-v%d.json'%n)).read_text()) for n in versions};cases=((18,0),(18,18),(16,2),(16,20),(1,0),(1,1),(1,20),(1,21),(1,35));jobs=[]
for n in versions:
 for bits in (71,72):
  for i in (42,43,44,45,46,47,48,68,69,70):
   c=reports[n]['rows'][i];assert c['vol'] and c['code']==80;f=w/('printer-v%d'%n)/('pdp6-%d'%bits)/('seq-%03d.s'%i);entry=next(x for q in reports[n]['profiles'] if q['profile']=='pdp6-%d'%bits for x in q['results'] if x['index']==i);assert sha(f)==entry['sequence_sha256'];seq=f.read_text();vc=dict(c,shape='reg',p=4) if c['shape']=='constant' else c;vv=list(t['vectors'](vc));pairs=[(vec,cases[j%9][1]) for j,vec in enumerate(vv) if cases[j%9][0]==1 and (c['shape']!='constant' or cases[j%9][1]==c['start'])]
   if c['shape']=='constant':assert 'bitdata' in seq;seq=seq.replace('bitdata','0%o'%data)
   seq=' setom 0%o\n'%mark+seq+'\n setzm 0%o'%mark;jobs.append((n,bits,i,c,entry,seq,pairs))
def task(j):
 n,bits,i,c,entry,seq,pairs=j;name='%d-%d-%03d'%(n,bits,i);d=work/name;d.mkdir();r=dict(version=n,bits=bits,index=i,shape=c['shape'],checks=len(pairs),sequence_sha256=entry['sequence_sha256'],status='FAIL')
 try:
  src=d/'oracle.s';src.write_text(t['harness'](seq,[v for v,s in pairs],False),encoding='ascii');obj=d/'oracle.dobj';L['run']([das,'-c','-o',obj,src],d/'assemble.log',env);roots=[crt,obj];L['run']([b/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots],d/'link.log',env);addr,link=C['replay'](roots,{},d,(),False);assert max(addr.values())<data;logs=t['guest'](b,d,addr,env,(0,0),False);trace=d/'watch.log';L['run']([exe,d/'batch-v196.txt'],trace,dict(env,WATCH202_S='%o'%data,WATCH202_P='%o'%(data+16),WATCH202_M='%o'%mark));seen=h['requests'](trace);expected=[([[slot,1,0]] if c['shape']=='slot' else [])+[[data+(s+k)//36,1,1] for k in range(16)] for v,s in pairs];assert len(seen)==len(expected);diff=[dict(case=k,seen=a,expected=z) for k,(a,z) in enumerate(zip(seen,expected)) if a!=z];r.update(request_mismatches=diff,intervals=len(seen),watch_sha256=sha(trace),**link,**logs);assert not diff,repr(diff[:1]);r['status']='PASS'
 except Exception as e:r['error']=repr(e)
 print(name,r['status'],r.get('error',''),flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:done=list(pool.map(task,jobs))
report=dict(schema='gcc-bitstream-observer-v1152',printer_reports={n:sha(w/('printer-v%d.json'%n)) for n in versions},oracle_sha256=sha(root/'tools/test-gcc-pdp6-signed-storehi-exec-v681.py'),observer=model,assembler_sha256=sha(das),rows=done,counts=dict(collections.Counter(r['status'] for r in done)),marked_intervals=sum(r.get('intervals',0) for r in done),limitations=['Watched core target and pointer slot requests, not private stack traffic or interrupt/fault restart semantics. S=1 local I=X=0.']);(work/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],report['marked_intervals']);raise SystemExit(any(r['status']!='PASS' for r in done))
