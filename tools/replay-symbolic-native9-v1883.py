#!/usr/bin/env python3
"""Reuse V142b arithmetic controls with a relocated symbolic native9 base."""
import collections, concurrent.futures, itertools, json, os, re, runpy, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';prefix=Path(os.environ['PDP10_PREFIX']);h=runpy.run_path(str(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'));sha=h['sha'];Y=h['Y'];mask=h['MASK'];out=w/'symbolic-native9-v1883';out.mkdir();src=root/'tests/semantic/regression/gcc-pdp6-symbolic-native9-v1819.c';compilers={1854:Path('/home/theseus/tmp/gcc-os-pre-cfg-v1854.VkzGRErR/cfg'),1879:w/'postreload-v1879'}
counts=(-34359738368,-34359738367,-34359738366,-34359738365,-1048577,-1048576,-1048575,-262145,-262144,-262143,-9,-5,-4,-3,-2,-1,0,1,2,3,4,5,9,262143,262144,262145,1048575,1048576,1048577,34359738364,34359738365,34359738366,34359738367)
rows=[]
for name,offset in (('probe_v1614',0),('offset_v1614',1),('probe_live_v1819',0),('offset_live_v1819',1)):
 for n in counts:
  # The oracle's address is relative to the actual relocated symbol.
  rows.append(h['case'](name,9,0,offset,0,n))
lines=['.text','.global main','.global fail_id','.global symbol_v1614','main:']
for i,r in enumerate(rows,1):
 lines+=[' movei 1,%o'%i,' movem 1,fail_id',' setz 1,',' move 2,[.long 0%012o]'%(r['count']&mask),' pushj 17,'+r['function'],' movei 3,symbol_v1614',' addi 3,%o'%(r['expected']&Y),' andi 3,0777777',' hrli 3,%o'%(r['expected']>>18),' came 1,3',' jrst fail_v1614']
 if 'live_v1819' in r['function']:
  lines+=[' move 3,[.long 0%012o]'%(r['count']&mask),' came 3,saved_index_v1819',' jrst fail_v1614']
lines+=[' setzm fail_id',' setz 1,',' popj 17,','fail_v1614:',' movei 1,1',' popj 17,','.global hold_v1819','hold_v1819:',' movem 2,saved_index_v1819',' popj 17,','.bss','saved_index_v1819:','.block 1','fail_id:','.block 1','symbol_v1614:','.block 010']
caller=out/'caller.s';caller.write_text('\n'.join(lines)+'\n',encoding='ascii')
def task(job):
 ver,arch,bits,opt=job;d=out/('%d-%s-%d-%s'%job);d.mkdir();asm=d/'test.s';args=['-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-S'];subprocess.run([prefix/'bin/pdp10-dec-none-gcc','-B'+str(compilers[ver])+'/',*args,src,'-o',asm,'-dP'],check=True);s=asm.read_text();assert 'symbol_v1614' in s;assert '%LN9S1622' in s,(job,s)
 reached=len(re.findall(r'^[^;\n]*\bmovei [^\n]+\n\s*andi [^\n]+\n\s*hll [^\n]*%LN9S1622',s,re.M))
 # -dP exposes the named machine pattern, independently of spelling.
 reached=s.count('{pdp10_symbolic_native9_v1744}')
 if ver==1854 or opt=='O2':
  assert (reached>0)==(arch=='pdp6' and opt=='O2'),(job,reached)

 r=dict(reached=reached,version=ver,arch=arch,bits=bits,opt=opt,compiler_sha256=sha(compilers[ver]/'cc1'),assembly_sha256=sha(asm),cases=len(rows),runs=[])
 for emu in ('aap','simh'):
  log=d/(emu+'.log');status='PASS';error=None
  try:
   with log.open('w') as f:h['guest'](prefix,d,arch,bits,emu,[asm,caller],f)
  except Exception as e:status='FAIL';error=repr(e)
  r['runs'].append(dict(emulator=emu,status=status,error=error,log_sha256=sha(log)))
 print(job,[x['status'] for x in r['runs']],flush=True);return r
jobs=list(itertools.product(compilers,('base','pdp6'),(71,72),('O2','Os')))
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:done=list(pool.map(task,jobs))
report=dict(schema='gcc-symbolic-native9-v1883',fixture_sha256=sha(src),caller_sha256=sha(caller),runner_sha256=sha(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'),rows=done,counts=dict(collections.Counter(x['status'] for r in done for x in r['runs'])));(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],flush=True);raise SystemExit(any(x['status']!='PASS' for r in done for x in r['runs']))
