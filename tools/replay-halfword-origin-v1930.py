#!/usr/bin/env python3
"""Replay V1930 with the existing V202 physical-word observer."""
import collections, concurrent.futures, hashlib, json, os, re, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path(__file__).resolve().parents[1];prefix=Path(os.environ['PDP10_PREFIX'])
src=root/'tests/semantic/regression/gcc-pdp6-volatile-halfword-origin-v1930.c'
out=Path(sys.argv[2]) if len(sys.argv)>2 else w/'halfword-origin-v1930';out.mkdir()
old=Path.home()/'tmp/gcc-os-join-span-v1915.mjeCV6Cf/span32'
compilers={1915:old,1923:w/'known'}
observer=Path.home()/'tmp/gcc-packed-scalar-v202.KLHQL5us/watch-v202a-r2/pdp6-aap-watch-v202'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert sha(observer)=='24dbea3de8171e49ab88367262081a7eaf8343964a57481635c8f28bd623d912'
def task(j):
 version,arch,bits=j;d=out/('%d-%s-%d-Os'%(version,arch,bits));d.mkdir()
 r=dict(version=version,arch=arch,bits=bits,opt='Os',status='FAIL')
 try:
  asm=d/'test.s'
  subprocess.run([prefix/'bin/pdp10-dec-none-gcc','-B'+str(compilers[version])+'/', '-march='+arch,'-mlong-long-%dbit'%bits,'-Os','-std=c99','-fno-builtin','-fno-common','-ffreestanding','-S',src,'-o',asm],check=True)
  t=asm.read_text()
  for fn in ('get_s','get_p','arg_s','arg_p'):
   body=re.search(r'^'+fn+r':\n(.*?)(?=^\w+:|\Z)',t,re.M|re.S)[1]
   if version==1923:assert re.search(r'lsh .*033\(',body) and not re.search(r'\bldb\b',body),fn
   else:assert re.search(r'\bldb\b',body),fn
  logs={}
  for emu in ('aap','simh'):
   log=d/(emu+'.log')
   with log.open('wb') as f:subprocess.run([prefix/'bin/p10run','--machine','pdp6','--emulator',emu,'--gcc-extra','-march='+arch,'--gcc-extra','-mlong-long-%dbit'%bits,'--mode','deposit','--exec-mode','step','--step-limit','10000000','--timeout','45','--workdir',d/emu,'--name','native18-alias-v671','--expect','__test_exit=0','--expect','fail_id=0',root/'support/crt0.s',asm,root/'support/exit-v1.s',root/'support/abort-v1.s'],cwd=root,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
   logs[emu]=sha(log)
  q=d/'aap';mp=q/'native18-alias-v671.map';batch=q/'native18-alias-v671-batch-v1.txt'
  addr={n:int(x,8) for n,x in (line.split() for line in mp.read_text().splitlines())}
  env=dict(os.environ,WATCH202_S=format(addr['watch_scalar'],'o'),WATCH202_P=format(addr['watch_pair'],'o'),WATCH202_M=format(addr['phase'],'o'))
  log=d/'watch.log'
  with log.open('wb') as f:subprocess.run([observer,batch],env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
  groups=[];current=None;text=log.read_text()
  for line in text.splitlines():
   if not line.startswith('WATCH202 '):continue
   _,a,rd,wr=line.split();a,rd,wr=int(a,8),int(rd),int(wr)
   if a==addr['phase']:
    assert wr==1
    if current is None:current=[]
    else:groups.append(current);current=None
   elif current is not None:current.append((a,rd,wr))
  expected=[]
  for _ in range(7):
   for i in range(4):
    for name,pos in (('watch_scalar',81+63*i),('watch_pair',117+99*i)):
     base=addr[name];expected.append([(base+j,1,0) for j in range(pos//36,(pos+17)//36+1)])
  assert current is None and groups==expected,[(i,a,b) for i,(a,b) in enumerate(zip(groups,expected)) if a!=b][:6]
  assert 'P10RUN_STOP_V1 HALT' in text
  assert all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[n]) in text for i,n in enumerate(('__test_exit','fail_id')))
  r.update(status='PASS',intervals=len(groups),requests=sum(map(len,groups)),groups=groups,assembly_sha256=sha(asm),image_sha256=sha(q/'native18-alias-v671.dxr'),map_sha256=sha(mp),watch_sha256=sha(log),logs=logs)
 except Exception as e:r['error']=repr(e)
 print(j,r['status'],r.get('error',''),flush=True);return r
jobs=[(v,a,b) for v in compilers for a in ('base','pdp6') for b in (71,72)]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:rows=list(ex.map(task,jobs))
report=dict(schema='gcc-volatile-halfword-origin-v1930',source_sha256=sha(src),observer_sha256=sha(observer),compilers={v:sha(cc/'cc1') for v,cc in compilers.items()},counts=dict(collections.Counter(r['status'] for r in rows)),rows=rows,intervals=sum(r.get('intervals',0) for r in rows),requests=sum(r.get('requests',0) for r in rows))
(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],report['intervals'],report['requests'],flush=True);raise SystemExit(any(r['status']!='PASS' for r in rows))
