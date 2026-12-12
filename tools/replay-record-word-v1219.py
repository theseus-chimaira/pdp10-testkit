#!/usr/bin/env python3
"""Use V142b's canonical native pointer oracle for the emitted mixed_address."""
import collections, concurrent.futures, itertools, json, os, runpy, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';prefix=Path(os.environ['PDP10_PREFIX']);h=runpy.run_path(str(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'));sha=h['sha'];Y=h['Y'];p=Path.home()/'tmp';out=w/'wrap-v1219';out.mkdir();versions={1211:p/'gcc-div-pair-v1205.lR44Du',1217:w};jobs=[]
for v,di in versions.items():
 for arch,bits,opt in itertools.product(('base','pdp6'),(71,72),('O0','O1','O2','Os')):
  cell='main-candidate-%d-%s-%s-gcc-indirect-record-index-v1'%(bits,arch,opt);src=di/('matrix-v1212' if v==1211 else 'matrix-v1218')/cell/'oracle.s'
  if not src.exists():
   src=out/('%d-%d-%s-%s.s'%(v,bits,arch,opt));fixture=p/'gcc-phase-h-no-fold-v992.tzld4N/kcc-v994/main-candidate-71-pdp6-O1-gcc-indirect-record-index-v1/oracle.c';subprocess.run([prefix/'bin/pdp10-dec-none-gcc','-B'+str(di/('compiler-v%d'%v))+'/', '-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I'+str(root/'support/gcc'),'-I'+str(root/'support/common'),'-S',fixture,'-o',src],check=True)
  body=src.read_text().split('\nmixed_address:\n')[1].split('\nmixed_write:')[0].strip();d=out/('%d-%d-%s-%s'%(v,bits,arch,opt));d.mkdir();asm=d/'body.s';asm.write_text('.text\n.global mixed_address\nmixed_address:\n'+body+'\n',encoding='ascii');rows=[]
  # The field offset is one halfword; the record stride is one word.
  # The same oracle models (slot + 1 + 2*n). The old plain ADD
  # corrupts LH exactly when the full-word displacement wraps Y.
  for slot,y,ix,n in itertools.product((0,1),(0,1,100,Y-1,Y),(0,1,63),(-262144,-262143,-2,-1,0,1,2,262143,262144)):
   c=h['case']('mixed_address',18,slot,y,ix,1+2*n);c['count']=n
   base=(y+slot)&Y
   c['mismatch']=v==1211 and (base+n<0 or base+n>Y)
   rows.append(c)
  caller=d/'caller.s';caller.write_text(h['assembly'](rows),encoding='ascii');jobs.append((v,bits,arch,opt,d,src,asm,caller,rows))
def task(j):
 v,bits,arch,opt,d,src,asm,caller,rows=j;r=dict(version=v,bits=bits,arch=arch,opt=opt,source_sha256=sha(src),body_sha256=sha(asm),caller_sha256=sha(caller),cases=len(rows),expected_mismatch=sum(c['mismatch'] for c in rows),runs=[])
 for emu in ('aap','simh'):
  log=d/(emu+'.log');status='PASS';error=None
  try:
   with log.open('w') as f:h['guest'](prefix,d,arch,bits,emu,[asm,caller],f)
  except Exception as e:status='FAIL';error=repr(e)
  r['runs'].append(dict(emulator=emu,status=status,error=error,log_sha256=sha(log)))
 print(v,bits,arch,opt,[x['status'] for x in r['runs']],flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:done=list(pool.map(task,jobs))
report=dict(schema='gcc-record-word-wrap-v1219',oracle_sha256=sha(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'),rows=done,counts=dict(collections.Counter(x['status'] for r in done for x in r['runs'])));(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts']);raise SystemExit(any(x['status']!='PASS' for r in done for x in r['runs']))
