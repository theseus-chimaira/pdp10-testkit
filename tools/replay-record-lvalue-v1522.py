#!/usr/bin/env python3
"""Defined C companion to the existing synthetic V1230 record-pointer controls."""
import collections, concurrent.futures, itertools, json, os, runpy, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';prefix=Path(os.environ['PDP10_PREFIX']);h=runpy.run_path(str(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'));sha=h['sha'];out=w/'record-lvalue-v1522';out.mkdir();src=w/'gcc-pdp6-record-lvalue-v1522.c';compilers={1495:Path('/home/theseus/tmp/gcc-os-complex-v1494.fIShX3sW/compiler-v1495'),1516:w/'compiler-v1516'}
def task(job):
 ver,arch,bits,opt=job;d=out/('%d-%s-%d-%s'%job);d.mkdir();asm=d/'test.s';args=['-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-S'];subprocess.run([prefix/'bin/pdp10-dec-none-gcc','-B'+str(compilers[ver])+'/',*args,src,'-o',asm],check=True);r=dict(version=ver,arch=arch,bits=bits,opt=opt,compiler_sha256=sha(compilers[ver]/'cc1'),assembly_sha256=sha(asm),runs=[])
 for emu in ('aap','simh'):
  log=d/(emu+'.log');status='PASS';error=None
  try:
   with log.open('w') as f:h['guest'](prefix,d,arch,bits,emu,[asm],f)
  except Exception as e:status='FAIL';error=repr(e)
  r['runs'].append(dict(emulator=emu,status=status,error=error,log_sha256=sha(log)))
 print(job,[x['status'] for x in r['runs']],flush=True);return r
jobs=list(itertools.product(compilers,('base','pdp6'),(71,72),('O0','O1','O2','Os')))
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:rows=list(pool.map(task,jobs))
report=dict(schema='gcc-record-lvalue-v1522',fixture_sha256=sha(src),runner_sha256=sha(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'),rows=rows,counts=dict(collections.Counter(x['status'] for r in rows for x in r['runs'])));(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],flush=True);raise SystemExit(any(x['status']!=('PASS' if r['version']==1516 else 'FAIL') for r in rows for x in r['runs']))
