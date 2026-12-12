#!/usr/bin/env python3
"""Exercise the known native slot path using the existing V142b oracle."""
import collections, concurrent.futures, itertools, json, os, re, runpy, subprocess, sys
from pathlib import Path
q,p,w=map(Path,sys.argv[1:]); root=Path.home()/'git/pdp10-testkit'; sys.path.insert(0,str(root/'tools')); h=runpy.run_path(str(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py')); sha=h['sha']; prefix=p; cc=w/'compiler-v1101/cc1'; src=q/'probe-v1005/probe-v1005.c'; out=w/'wrap-v1104';out.mkdir();case=h['case']; caller=[]
for size in (9,16,18):
 for y in (0,1,262142,262143):
  for k in (1,2,3) if size==9 else (1,):
   for n in (-34359738368,-262145,-262144,-9,-5,-4,-3,-2,-1,0,1,2,3,4,5,9,262143,262144,34359738367):
    z=case('fold%d_%d_%d'%(size,y,k),size,0,y,0,n+k);z['count']=n;z['constant_advance']=k;caller.append(z)
asm=out/'caller-v1104.s';asm.write_text(h['assembly'](caller),encoding='ascii');env=dict(os.environ,PDP10_PREFIX=str(prefix));driver=prefix/'bin/pdp10-dec-none-gcc';stage='-B'+str(cc.parent)+'/'
assert Path(subprocess.check_output([driver,stage,'-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==cc
def task(t):
 a,b,o=t;d=out/('%s-%d-%s'%t);d.mkdir();f=d/'probe.s';r=dict(arch=a,bits=b,opt=o,status='FAIL',checks=[])
 try:
  with (d/'run.log').open('w') as log:
   subprocess.run([driver,stage,'-march='+a,'-mlong-long-%dbit'%b,'-'+o,'-std=c99','-S',src,'-o',f],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
   r['asm_sha256']=sha(f);r['compact_sequences']=len(re.findall(r'^\s*trne\s+[^\n]+\n\s*tlc\s+',f.read_text(),re.M));r['carry_repair']=len(re.findall(r'^\s*tlz\s+[0-7]+,1\s*$',f.read_text(),re.M))
   for emu in ('aap','simh'):
    x=d/emu;x.mkdir();h['guest'](prefix,x,a,b,emu,[f,asm],log);r['checks'].append(dict(emulator=emu,cases=len(caller)))
   r['status']='PASS'
 except Exception as e:r['error']=str(e)
 print(t,r['status'],r.get('compact_sequences'),r.get('error',''),flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:rows=list(ex.map(task,itertools.product(('base','pdp6'),(71,72),('O0','O1','O2','Os'))))
result=dict(schema='gcc-native-slot-wrap-v1104',compiler_sha256=sha(cc),assembler_sha256=sha(prefix/'bin/das'),source_sha256=sha(src),oracle_sha256=sha(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'),caller_sha256=sha(asm),cases=caller,rows=rows,counts=dict(collections.Counter(r['status'] for r in rows)));(out/'report.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n');print(result['counts'],sum(x['cases'] for r in rows for x in r['checks']),'case checks',flush=True)
