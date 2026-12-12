#!/usr/bin/env python3
"""Run defined frame-object tests using the existing V142b guest runner."""
import collections, concurrent.futures, itertools, json, os, re, runpy, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';prefix=Path(os.environ['PDP10_PREFIX']);h=runpy.run_path(str(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'));sha=h['sha'];out=w/'frame-native9-v2019';out.mkdir();src=root/'tests/semantic/regression/gcc-pdp6-frame-native9-v1820.c';compilers={2005:Path('/home/theseus/tmp/gcc-o2-push-policy-v2003.g7Lz4Hkt/combined-v2005'),2014:w/'wide-index-v2014'}
def task(job):
 ver,arch,bits,opt=job;d=out/('%d-%s-%d-%s'%job);d.mkdir();asm=d/'test.s';args=['-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-S'];subprocess.run([prefix/'bin/pdp10-dec-none-gcc','-B'+str(compilers[ver])+'/',*args,src,'-o',asm,'-dP'],check=True);s=asm.read_text();hits=len(re.findall(r'addi [^\n]*\(017\)\s*\n\s*hll [^\n]*N9S1622',s));r=dict(version=ver,arch=arch,bits=bits,opt=opt,compiler_sha256=sha(compilers[ver]/'cc1'),assembly_sha256=sha(asm),frame_sequences=hits,destructive_sequences=s.count('{pdp10_frame_native9_dead_v1892}'),runs=[])
 for emu in ('aap','simh'):
  log=d/(emu+'.log');status='PASS';error=None
  try:
   with log.open('w') as f:h['guest'](prefix,d,arch,bits,emu,[asm],f)
  except Exception as e:status='FAIL';error=repr(e)
  r['runs'].append(dict(emulator=emu,status=status,error=error,log_sha256=sha(log)))
 print(job,hits,[x['status'] for x in r['runs']],flush=True);return r
jobs=list(itertools.product(compilers,('base','pdp6'),(71,72),('O2','Os')))
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:done=list(pool.map(task,jobs))
report=dict(schema='gcc-frame-native9-v2019',fixture_sha256=sha(src),runner_sha256=sha(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'),rows=done,counts=dict(collections.Counter(x['status'] for r in done for x in r['runs'])));(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],flush=True);raise SystemExit(any(x['status']!='PASS' for r in done for x in r['runs']) or not all(r['destructive_sequences']>0 for r in done if r['version']==2014))
