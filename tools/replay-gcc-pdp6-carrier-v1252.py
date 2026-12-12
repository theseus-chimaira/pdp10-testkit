#!/usr/bin/env python3
"""Replay the compiler-emitted carrier pair with the existing V142b oracle."""
import collections, concurrent.futures, itertools, json, os, re, runpy
from pathlib import Path
w=Path.cwd(); root=Path.home()/'git/pdp10-testkit'; prefix=Path(os.environ['PDP10_PREFIX'])
h=runpy.run_path(str(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'))
sha=h['sha']; out=w/'wrap-v1252'; out.mkdir()
# Extract the exact emitted sequence, not a separately optimized rendition.
lines=[l.strip() for l in (w/'change-v1249-O1.s').read_text().splitlines()]
expected=['hllz 4,7','ibp 4','move 2,7','add 2,4','hll 2,4','ibp 4','move 3,7','add 3,4','hrr 4,3']
assert sum(lines[i:i+9]==expected for i in range(len(lines)))==1
start=next(i for i in range(len(lines)) if lines[i:i+9]==expected)
seq=lines[start:start+9]; asm=out/'carrier-v1252.s'
code=['.text']
for n,ac in [(1,2),(2,4)]:
 name='carrier_v1252_%d'%n
 code+=['.global '+name,name+':',' move 7,1']+[' '+l for l in seq]+[' move 1,%d'%ac,' popj 17,']
asm.write_text('\n'.join(code)+'\n',encoding='ascii')
rows=[h['case']('carrier_v1252_%d'%n,size,slot,y,ix,n) for size in (1,6,7,8,9,16,18) for slot,y,ix,n in itertools.product(range(36//size),(0,1,100,262142,262143),(0,1,63),(1,2))]
shards=[]
for i in range(0,len(rows),480):
 part=rows[i:i+480]; caller=out/('caller-%d.s'%i); caller.write_text(h['assembly'](part),encoding='ascii'); shards.append((i,caller,part))
def task(job):
 (i,caller,part),emu=job; d=out/('%d-%s'%(i,emu));d.mkdir(); r=dict(shard=i,emulator=emu,cases=len(part),status='FAIL')
 try:
  with (d/'run.log').open('w') as log: h['guest'](prefix,d,'pdp6',71,emu,[asm,caller],log)
  r['status']='PASS'
 except Exception as e:r['error']=str(e)
 print(r,flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool: results=list(pool.map(task,itertools.product(shards,('aap','simh'))))
report=dict(schema='gcc-native-carrier-replay-v1252',compiler_sha256=sha(w/'compiler-v1249/cc1'),source_assembly_sha256=sha(w/'change-v1249-O1.s'),sequence=seq,oracle_sha256=sha(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'),assembly_sha256=sha(asm),callers=[dict(sha256=sha(p),cases=r) for i,p,r in shards],rows=results)
(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('PASS cases',sum(r['cases'] for r in results if r['status']=='PASS'));raise SystemExit(any(r['status']!='PASS' for r in results))
