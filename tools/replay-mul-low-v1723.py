#!/usr/bin/env python3
"""Use the V142b guest runner and independent host modular word arithmetic."""
import collections, concurrent.futures, itertools, json, os, re, runpy, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';prefix=Path(os.environ['PDP10_PREFIX']);h=runpy.run_path(str(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'));sha=h['sha'];out=w/'mul-low-check-v1723';out.mkdir();mask=(1<<36)-1
coeffs=sorted({0,1,2,3,5,7,9,11,23,39,47,71,79,95,143,159,191,257,511,1023,mask-2,mask,*( (((1<<a)+1)<<b)-1 for a,b in [(1,17),(1,32),(2,0),(2,1),(2,2),(2,15),(3,0),(3,1),(3,2),(7,0),(7,3),(17,0),(17,1),(18,0),(33,0)] )});values=sorted({0,1,2,3,7,0o123456701234,0o525252525252,0o252525252525,(1<<18)-1,1<<18,(1<<18)+1,(1<<35)-2,(1<<35)-1,1<<35,(1<<35)+1,mask-1,mask})
def literal(n):return '0%oU'%(n&mask)
lines=['/* Host-computed 36-bit modular products. */','#define NI __attribute__((noinline))','typedef unsigned int W;','static volatile W input;','volatile unsigned fail_id;','static const W values[]={'+','.join(map(literal,values))+'};']
for i,c in enumerate(coeffs):
 lines+=['static W NI m%d(W x) { return x * %s; }'%(i,literal(c)),'static const W want%d[]={%s};'%(i,','.join(literal(x*c) for x in values))]
lines+=['int main(void) { unsigned i; for(i=0;i<sizeof(values)/sizeof(values[0]);++i) { input=values[i];']
for i,c in enumerate(coeffs):lines+=[' fail_id=%d+i; if(m%d(input)!=want%d[i]) return 1;'%(1+i*len(values),i,i)]
lines+=[' } fail_id=0; return 0; }'];src=out/'mul-low-v1723.c';src.write_text('\n'.join(lines)+'\n',encoding='ascii');compilers={1693:w/'compiler-v1693',1718:w/'compiler-v1718'}
def task(job):
 ver,arch,bits,opt=job;d=out/('%d-%s-%d-%s'%job);d.mkdir();asm=d/'test.s';subprocess.run([prefix/'bin/pdp10-dec-none-gcc','-B'+str(compilers[ver])+'/', '-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-dP','-S',src,'-o',asm],check=True);s=asm.read_text();reached=[]
 for i,c in enumerate(coeffs):
  body=re.split(r'\n\s*\.globl\s+|\n[A-Za-z_][A-Za-z0-9_]*:',s.split('\nm%d:\n'%i)[1],maxsplit=1)[0]
  if 'pdp10_mul_shift_sub_insn_v1689' in body:reached.append(c)
 r=dict(version=ver,arch=arch,bits=bits,opt=opt,compiler_sha256=sha(compilers[ver]/'cc1'),assembly_sha256=sha(asm),reached_coefficients=reached,runs=[])
 for emu in ('aap','simh'):
  log=d/(emu+'.log');status='PASS';error=None
  try:
   with log.open('w') as f:h['guest'](prefix,d,arch,bits,emu,[asm],f)
  except Exception as e:status='FAIL';error=repr(e)
  r['runs'].append(dict(emulator=emu,status=status,error=error,log_sha256=sha(log)))
 print(job,len(reached),[x['status'] for x in r['runs']],flush=True);return r
jobs=list(itertools.product(compilers,('base','pdp6'),(71,72),('O2','Os')))
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(task,jobs))
report=dict(schema='gcc-mul-low-v1723',runner_sha256=sha(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'),fixture_sha256=sha(src),coefficients=coeffs,values=values,checks=len(coeffs)*len(values),rows=rows,counts=dict(collections.Counter(x['status'] for r in rows for x in r['runs'])));(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],report['checks'],flush=True);raise SystemExit(any(x['status']!='PASS' for r in rows for x in r['runs']) or not any(r['reached_coefficients'] for r in rows if r['version']==1718))
