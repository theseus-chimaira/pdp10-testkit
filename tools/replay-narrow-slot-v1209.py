#!/usr/bin/env python3
"""Replay emitted narrow member-address bodies using the V142b pointer oracle."""
import collections, concurrent.futures, itertools, json, os, re, runpy, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';prefix=Path(os.environ['PDP10_PREFIX']);h=runpy.run_path(str(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'));sha=h['sha'];Y=h['Y'];p=Path.home()/'tmp';out=w/'wrap-v1209';out.mkdir();versions={1207:w};names={'at_char7':(7,0,1),'at_char8':(8,0,1),'at_uchar6':(6,3,0)};jobs=[]
# V142b lowering-level controls, not C pointer arithmetic outside objects.
# Incoming word/halfword record address: high half must be discarded.
for v,di in versions.items():
 for arch,bits,opt in itertools.product(('base','pdp6'),(71,72),('O0','O1','O2','Os')):
  cell='main-candidate-%d-%s-%s-gcc-stack-narrow-array-v1'%(bits,arch,opt);src=di/('matrix-v1184' if v==1183 else 'matrix-v1208')/cell/'oracle.s'
  if v==1207 and not src.exists():
   # Compile the exact fixture with the same driver flags as H1024.
   src=out/('%d-%s-%s.s'%(bits,arch,opt));fixture=p/'gcc-phase-h-no-fold-v992.tzld4N/kcc-v994/main-candidate-71-pdp6-O1-gcc-stack-narrow-array-v1/oracle.c';subprocess.run([prefix/'bin/pdp10-dec-none-gcc','-B'+str(w/'compiler-v1207')+'/', '-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I'+str(root/'support/gcc'),'-I'+str(root/'support/common'),'-S',fixture,'-o',src],check=True)
  text=src.read_text();code=['.text'];rows=[];cases=[]
  for name,(size,slot,offset) in names.items():
   body=text.split('\n'+name+':\n')[1].split('\ncheck_'+name[3:]+':')[0].strip();code+=['.global '+name,name+':',body];
   for y,lh,n in itertools.product((0,1,100,Y-1,Y),(0,0o222200),(-37,-13,-7,-6,-5,-4,-1,0,1,3,4,5,6,7,13,37,262143,-262144,-34359738368,-34359738367,-34359738366,34359738365,34359738366,34359738367)):
    c=h['case'](name,size,slot,(y+offset)&Y,0,n);c['input']=(lh<<18)|y
    # The old offset+selector construction leaks carry into X at Y=max.
    if v==1183 and offset and y==Y:c['mismatch']=True
    rows.append(c)
  d=out/('%d-%d-%s-%s'%(v,bits,arch,opt));d.mkdir();asm=d/'body.s';asm.write_text('\n'.join(code)+'\n',encoding='ascii');caller=d/'caller.s';caller.write_text(h['assembly'](rows),encoding='ascii');jobs.append((v,bits,arch,opt,d,src,asm,caller,rows))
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
report=dict(schema='gcc-narrow-slot-wrap-v1209',oracle_sha256=sha(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'),rows=done,counts=dict(collections.Counter(x['status'] for r in done for x in r['runs'])));(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts']);raise SystemExit(any(x['status']!='PASS' for r in done for x in r['runs']))
