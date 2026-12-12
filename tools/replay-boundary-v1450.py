#!/usr/bin/env python3
"""Rebind V1038 release boundary programs to the clean cc1, reuse exact assembly."""
import collections, concurrent.futures, json, os, runpy, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';prefix=Path(os.environ['PDP10_PREFIX']);h=runpy.run_path(str(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'));sha=h['sha'];out=w/'boundary-v1450';out.mkdir();old=Path.home()/'tmp/gcc-phase-h-volatile-halfword-production-v1028.hk6Q66';cc=w/'prefix-v1443/lib/gcc-lib/pdp10-dec-none/3.2/cc1';jobs=[]
for n in ('clear-halfword-v930','doloop-spill-v919','volatile-halfword-v899','known-stack-slices-v959','native-load-folds-v972'):
 p=old/('boundary-v1033-'+n);r=json.load(open(p/'report.json'));src=root/('tests/semantic/regression/gcc-pdp6-'+n+'.c');assert r['source_sha256']==sha(src) and r['compiler_sha256']==sha(prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1') and len(r['rows'])==16
 for v in r['rows']:jobs.append((n,p,src,v))
def task(job):
 n,p,src,v=job;arch,bits,opt=v['arch'],v['bits'],v['opt'];cell='%s-%d-%s'%(arch,bits,opt);d=out/n/cell;d.mkdir(parents=True);asm=d/'test.s';r=dict(test=n,cell=cell,arch=arch,bits=bits,opt=opt,status='FAIL',source_sha256=sha(src));base=p/cell
 try:
  assert sha(base/'test.s')==v['asm_sha256'] and all(sha(base/(e+'.log'))==x for e,x in v['logs'].items())
  subprocess.run([prefix/'bin/pdp10-dec-none-gcc','-B'+str(cc.parent)+'/',*v['args'],src,'-o',asm],check=True);r['assembly_sha256']=sha(asm)
  if r['assembly_sha256']==v['asm_sha256']:
   r.update(status='EXACT',logs=v['logs'],reuse_path=str(base));return r
  logs={}
  for emu in ('aap','simh'):
   log=d/(emu+'.log')
   with log.open('w') as f:subprocess.run([prefix/'bin/p10run','--machine','pdp6','--emulator',emu,'--gcc-extra','-march='+arch,'--gcc-extra','-mlong-long-%dbit'%bits,'--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','30','--workdir',d/emu,'--name','native18-alias-v671','--expect','__test_exit=0','--expect','fail_id=0',root/'support/crt0.s',asm,root/'support/exit-v1.s',root/'support/abort-v1.s'],cwd=root,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
   logs[emu]=sha(log)
  r.update(status='PASS',logs=logs)
 except Exception as e:r['error']=repr(e)
 return r
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool, (out/'progress.jsonl').open('w') as log:
 rows=[]
 for r in pool.map(task,jobs):rows.append(r);print(r['test'],r['cell'],r['status'],r.get('error',''),flush=True);log.write(json.dumps(r)+'\n');log.flush()
report=dict(schema='gcc-release-boundary-v1450',compiler_sha256=sha(cc),rows=rows,counts=dict(collections.Counter(r['status'] for r in rows)));(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],flush=True);raise SystemExit(any(r['status']=='FAIL' for r in rows))
