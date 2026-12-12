#!/usr/bin/env python3
"""Reuse V55 signed DIV vectors and V142b guest runner for paired results."""
import collections, concurrent.futures, itertools, json, os, re, runpy, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';prefix=Path(os.environ['PDP10_PREFIX']);h=runpy.run_path(str(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'));V=runpy.run_path(str(root/'tools/test-gcc-pdp6-sdiv-cost-v55.py'));sha=h['sha'];out=w/'pair-v1321';out.mkdir();src=out/'signed-pair-v1321.c';n=V['guest_source'](src);s=src.read_text();s=s.replace('static volatile int result;', 'static volatile int result;\nvolatile int fail_id;\nstatic int remainder;');a='static int NI qmem(int a)';assert s.count(a)==1;s=s.replace(a,'static int NI qr(int a,int b,int *p) { *p=a%b; return a/b; }\n'+a);a='        result=ridx(a,table,2); if(result!=r) return 6;';assert s.count(a)==1;s=s.replace(a,a+'\n        result=qr(a,b,&remainder); if(result!=q || remainder!=r) return 7;');s=s.replace('    return 0;\n}', '    fail_id=0; return 0;\n}');src.write_text(s,encoding='ascii');compilers={1304:Path.home()/'tmp/gcc-narrow-coordinate-v1304.a8k2QA/compiler-v1304',1318:w/'compiler-v1318'}
def task(job):
 ver,arch,bits,opt=job;d=out/('%d-%s-%d-%s'%job);d.mkdir();asm=d/'test.s';subprocess.run([prefix/'bin/pdp10-dec-none-gcc','-B'+str(compilers[ver])+'/', '-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-S',src,'-o',asm],check=True);body=asm.read_text().split('\nqr:\n')[1].split('\n\t.globl',1)[0].split('\nqmem:',1)[0];r=dict(version=ver,arch=arch,bits=bits,opt=opt,compiler_sha256=sha(compilers[ver]/'cc1'),assembly_sha256=sha(asm),div_count=len(re.findall(r'^\s+divi?\s',body,re.M)),runs=[])
 for emu in ('aap','simh'):
  log=d/(emu+'.log');status='PASS';error=None
  try:
   with log.open('w') as f:h['guest'](prefix,d,arch,bits,emu,[asm],f)
  except Exception as e:status='FAIL';error=repr(e)
  r['runs'].append(dict(emulator=emu,status=status,error=error,log_sha256=sha(log)))
 print(job,r['div_count'],[x['status'] for x in r['runs']],flush=True);return r
jobs=list(itertools.product(compilers,('base','pdp6'),(71,72),('O0','O1','O2','Os')))
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:rows=list(pool.map(task,jobs))
report=dict(schema='gcc-signed-pair-v1321',oracle_sha256=sha(root/'tools/test-gcc-pdp6-sdiv-cost-v55.py'),runner_sha256=sha(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'),fixture_sha256=sha(src),vectors=n,rows=rows,counts=dict(collections.Counter(x['status'] for r in rows for x in r['runs'])));(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],n,flush=True);raise SystemExit(any(x['status']!='PASS' for r in rows for x in r['runs']))
