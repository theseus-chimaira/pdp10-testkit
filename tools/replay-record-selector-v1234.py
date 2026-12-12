#!/usr/bin/env python3
"""Reuse V142b for the actual address prefixes of V1231 byte accesses.

Only the final LDB/DPB is replaced by returning its address operand.
The ordinary H1024 C fixture checks the complete memory operations.
"""
import collections, concurrent.futures, itertools, json, os, re, runpy, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';prefix=Path(os.environ['PDP10_PREFIX']);h=runpy.run_path(str(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'));sha=h['sha'];Y=h['Y'];p=Path.home()/'tmp';out=w/'wrap-v1234';out.mkdir();jobs=[]
fixture=p/'gcc-phase-h-no-fold-v992.tzld4N/kcc-v994/main-candidate-71-pdp6-O1-gcc-indirect-record-index-v1/oracle.c'
for arch,bits,opt in itertools.product(('base','pdp6'),(71,72),('O1','O2','Os')):
 d=out/('%d-%s-%s'%(bits,arch,opt));d.mkdir();src=d/'oracle.s'
 subprocess.run([prefix/'bin/pdp10-dec-none-gcc','-B'+str(w/'compiler-v1231')+'/', '-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I'+str(root/'support/gcc'),'-I'+str(root/'support/common'),'-S',fixture,'-o',src],check=True)
 text=src.read_text();code=['.text'];rows=[];prefixes={}
 for name,end,slot,op in (('byte_read','byte_write',2,'ldb'),('byte_write','mixed_read',1,'dpb')):
  body=text.split('\n'+name+':\n')[1].split('\n'+end+':')[0].strip();m=re.search(r'^\s*'+op+r'\s+\d+,(\d+)\s*$',body,re.M);assert m,body
  before=body[:m.start()].rstrip();prefixes[name]=before
  # The DPB data register initialization is harmless. No pointed-to
  # memory is accessed in the extracted address prefix.
  code+=['.global '+name,name+':',before,' move 1,'+m[1],' popj 17,']
  for y,lh,n in itertools.product((0,1,100,Y-1,Y),(0,0o222200,0o777777),(-262144,-262143,-2,-1,0,1,2,262143,262144,-34359738368,34359738366,34359738367)):
   c=h['case'](name,9,slot,(y+1)&Y,0,n,scale=4);c['input']=(lh<<18)|y;rows.append(c)
 asm=d/'body.s';asm.write_text('\n'.join(code)+'\n',encoding='ascii');caller=d/'caller.s';caller.write_text(h['assembly'](rows),encoding='ascii');jobs.append((bits,arch,opt,d,src,asm,caller,rows,prefixes))
def task(j):
 bits,arch,opt,d,src,asm,caller,rows,prefixes=j;r=dict(bits=bits,arch=arch,opt=opt,source_sha256=sha(src),body_sha256=sha(asm),caller_sha256=sha(caller),cases=len(rows),prefixes=prefixes,runs=[])
 for emu in ('aap','simh'):
  log=d/(emu+'.log');status='PASS';error=None
  try:
   with log.open('w') as f:h['guest'](prefix,d,arch,bits,emu,[asm,caller],f)
  except Exception as e:status='FAIL';error=repr(e)
  r['runs'].append(dict(emulator=emu,status=status,error=error,log_sha256=sha(log)))
 print(bits,arch,opt,[x['status'] for x in r['runs']],flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:done=list(pool.map(task,jobs))
report=dict(schema='gcc-record-selector-v1234',oracle_sha256=sha(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'),compiler_sha256=sha(w/'compiler-v1231/cc1'),rows=done,counts=dict(collections.Counter(x['status'] for r in done for x in r['runs'])));(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts']);raise SystemExit(any(x['status']!='PASS' for r in done for x in r['runs']))
