#!/usr/bin/env python3
"""Run boundary and non-equivalence controls using the existing V142b guest runner."""
import collections, concurrent.futures, itertools, json, os, re, runpy, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';prefix=Path(os.environ['PDP10_PREFIX']);h=runpy.run_path(str(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'));sha=h['sha'];out=w/'wrap-v1281';out.mkdir();src=w/'gcc-pdp6-trunc-compare-v1281.c';versions={1268:Path.home()/'tmp/gcc-residual-lifetime-v1263.ycVblL/compiler-v1268',1278:w/'compiler-v1278'}
def run(j):
 v,arch,bits,opt=j;d=out/('%d-%s-%d-%s'%j);d.mkdir();asm=d/'test.s';r=dict(version=v,arch=arch,bits=bits,opt=opt,compiler_sha256=sha(versions[v]/'cc1'),runs=[])
 subprocess.run([prefix/'bin/pdp10-dec-none-gcc','-B'+str(versions[v])+'/', '-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I'+str(root/'support/gcc'),'-I'+str(root/'support/common'),'-S',src,'-o',asm],check=True)
 r['assembly_sha256']=sha(asm)
 for emu in ('aap','simh'):
  log=d/(emu+'.log');status='PASS';error=None
  try:
   with log.open('w') as f:h['guest'](prefix,d,arch,bits,emu,[asm],f)
  except Exception as e:status='FAIL';error=repr(e)
  r['runs'].append(dict(emulator=emu,status=status,error=error,log_sha256=sha(log)))
 print(j,[x['status'] for x in r['runs']],flush=True);return r
jobs=list(itertools.product(versions,('base','pdp6'),(71,72),('O1','O2','Os')))
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:rows=list(pool.map(run,jobs))
report=dict(schema='gcc-pdp6-trunc-compare-v1281',source_sha256=sha(src),oracle_sha256=sha(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'),rows=rows,counts=dict(collections.Counter(x['status'] for r in rows for x in r['runs'])));(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts']);raise SystemExit(any(x['status']!='PASS' for r in rows for x in r['runs']))
