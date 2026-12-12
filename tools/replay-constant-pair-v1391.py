#!/usr/bin/env python3
"""Reuse V416/V546 unsigned vectors and V142b guest runner."""
import collections, concurrent.futures, itertools, json, os, re, runpy, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';prefix=Path(os.environ['PDP10_PREFIX']);h=runpy.run_path(str(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'));sha=h['sha'];out=w/'pair-v1391';out.mkdir();fixture=root/'tests/semantic/regression/gcc-pdp6-udivmod-optab-v416.c';s=fixture.read_text();a='int main(void)';assert s.count(a)==1;s=s.replace(a,'''static unsigned NI qr(unsigned a, unsigned b, unsigned *p) { *p=a%b; return a/b; }
static unsigned NI rq(unsigned a, unsigned b, unsigned *p) { *p=a/b; return a%b; }
static unsigned NI qr36(unsigned a, unsigned *p) { *p=a%36U; return a/36U; }
static unsigned NI rq36(unsigned a, unsigned *p) { *p=a/36U; return a%36U; }
static unsigned NI qrlit(unsigned a, unsigned *p) { *p=a%01000003U; return a/01000003U; }
static unsigned NI rqlit(unsigned a, unsigned *p) { *p=a/01000003U; return a%01000003U; }
'''+a);s=s.replace('    unsigned i;','    unsigned i, other;');a='        if(d==1 &&';assert s.count(a)==1;s=s.replace(a,'''        if(qr(n,d,&other)!=vectors[i].q || other!=vectors[i].r)
            return 2;
        if(rq(n,d,&other)!=vectors[i].r || other!=vectors[i].q)
            return 3;
        if(d==36U && (qr36(n,&other)!=vectors[i].q || other!=vectors[i].r || rq36(n,&other)!=vectors[i].r || other!=vectors[i].q))
            return 4;
        if(d==01000003U && (qrlit(n,&other)!=vectors[i].q || other!=vectors[i].r || rqlit(n,&other)!=vectors[i].r || other!=vectors[i].q))
            return 5;
'''+a);src=out/'unsigned-pair-v1391.c';src.write_text(s,encoding='ascii');numerators=[0,1,2,3,(1<<18)-1,1<<18,(1<<35)-1,1<<35,(1<<35)+1,(1<<36)-2,(1<<36)-1];denominators=[1,2,3,36,(1<<18)-1,1<<18,int('1000003',8),(1<<35)-1,1<<35,(1<<35)+1,(1<<36)-1];vectors=list(itertools.product(numerators,denominators));hdr=out/'divmod-v416-vectors.h';hdr.write_text(''.join('    {'+','.join('0%oU'%x for x in (n,d,n//d,n%d))+'},\n' for n,d in vectors),encoding='ascii');compilers={1378:Path.home()/'tmp/gcc-variable-pair-v1378.NzWWx5/compiler-v1378',1388:w/'compiler-v1388'}
def task(job):
 ver,arch,bits,opt=job;d=out/('%d-%s-%d-%s'%job);d.mkdir();asm=d/'test.s';subprocess.run([prefix/'bin/pdp10-dec-none-gcc','-B'+str(compilers[ver])+'/', '-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-S',src,'-o',asm],check=True);s=asm.read_text();counts={}
 for f in ('qr','rq','qr36','rq36','qrlit','rqlit'):
  body=re.split(r'\n\s*\.globl\s+|\n[A-Za-z_][A-Za-z0-9_]*:',s.split('\n'+f+':\n')[1],maxsplit=1)[0];counts[f]=len(re.findall(r'^\s+divi?\s',body,re.M))
 r=dict(version=ver,arch=arch,bits=bits,opt=opt,compiler_sha256=sha(compilers[ver]/'cc1'),assembly_sha256=sha(asm),div_count=counts,runs=[])
 for emu in ('aap','simh'):
  log=d/(emu+'.log');status='PASS';error=None
  try:
   with log.open('w') as f:h['guest'](prefix,d,arch,bits,emu,[asm],f)
  except Exception as e:status='FAIL';error=repr(e)
  r['runs'].append(dict(emulator=emu,status=status,error=error,log_sha256=sha(log)))
 print(job,counts,[x['status'] for x in r['runs']],flush=True);return r
jobs=list(itertools.product(compilers,('base','pdp6'),(71,72),('O0','O1','O2','Os')))
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:rows=list(pool.map(task,jobs))
report=dict(schema='gcc-unsigned-pair-v1391',oracle_sha256=sha(fixture),vector_oracle_sha256=sha(root/'tools/test-gcc-pdp6-udivmod-optab-v546.py'),runner_sha256=sha(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'),fixture_sha256=sha(src),vectors_sha256=sha(hdr),vectors=len(vectors),rows=rows,counts=dict(collections.Counter(x['status'] for r in rows for x in r['runs'])));(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],len(vectors),flush=True);raise SystemExit(any(x['status']!='PASS' for r in rows for x in r['runs']))
