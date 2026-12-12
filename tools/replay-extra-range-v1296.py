#!/usr/bin/env python3
"""Check every changed G462 branch with the existing V300 range oracle."""
import collections, concurrent.futures, json, os, re, runpy, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';prefix=Path(os.environ['PDP10_PREFIX']);old=root/'workdir/phase-g-coverage-v300/range-direct-r4-v300.py';R=runpy.run_path(str(old));H=runpy.run_path(str(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'));sha=H['sha'];work=w/'extra-range-v1296';work.mkdir();base=Path.home()/'tmp/gcc-packed-reconstruct-v1283.pwUNyV/extra-v1288/results.jsonl';new=w/'extra-v1294/results.jsonl';a,b=[{(x['domain'],x['cell']):x for x in map(json.loads,f.open())} for f in (base,new)];assert set(a)==set(b) and len(a)==462
# Preserve all code/data directives and labels, ignore only comments and whitespace.
def lines(f):return [v for l in f.read_text().splitlines() if (v:=re.sub(r'\s+',' ',l.split(';')[0].strip()))]
changes=[];jobs={};rx=re.compile(r'^cail ([0-7]+),0$');ry=re.compile(r'^cail ([0-7]+),([0-7]+)$');rz=re.compile(r'^jrst (%L\d+)$')
for k in sorted(b):
 if a[k]['new_sha256']==b[k]['new_sha256']:continue
 f,g=map(Path,(a[k]['assembly'],b[k]['assembly']));assert sha(f)==a[k]['new_sha256'] and sha(g)==b[k]['new_sha256'];p,q=lines(f),lines(g);out=[];i=0;z=[];bits=int(next(v[12:-3] for v in b[k]['args'] if v.startswith('-mlong-long-')))
 while i<len(p):
  if i+3<len(p) and (m:=rx.fullmatch(p[i])) and (t:=ry.fullmatch(p[i+1])) and m[1]==t[1] and p[i+2]=='trna' and (j:=rz.fullmatch(p[i+3])):
   assert int(t[2],8)>0;seq=['caige '+m[1]+','+t[2],'jumpge '+m[1]+','+j[1]];out.extend(seq);i+=4;key=(bits,int(m[1],8),int(t[2],8));z.append(dict(ac=key[1],bound=key[2],target=j[1]));jobs[key]=('\n'.join(seq)+'\n').replace(j[1],'%L1')
  else:out.append(p[i]);i+=1
 assert out==q and z,k;changes.append(dict(domain=k[0],cell=k[1],old_sha256=sha(f),new_sha256=sha(g),bits=bits,substitutions=z))
assert len(changes)==186 and sum(len(r['substitutions']) for r in changes)==330
print('G462 exact substitutions',len(changes),330,'unique tests',len(jobs),flush=True)
def execute(t):
 (bits,ac,bound),seq=t;d=work/('%d-%02o-%06o'%(bits,ac,bound));d.mkdir();asm=d/'oracle.s';c=dict(code=27,plus=False,memory=False,branch=True,offset=0,bound=bound,a=ac,x=ac);text,vec=R['harness'](c,seq);needle=' move 17,saved_sp\n setzm fail_id\n setz 1,\n popj 17,';assert text.count(needle)==1;check=' move 17,saved_sp\n setzm fail_id\n'
 for v in vec:
  n=v['vector'];check+=' skipe 0,case_%d\n movem 0,fail_id\n'%n
 check+=' setz 1,\n skipe fail_id\n movei 1,1\n popj 17,';asm.write_text(text.replace(needle,check),encoding='ascii');r=dict(bits=bits,ac=ac,bound=bound,sequence=seq,source_sha256=sha(asm),vectors=len(vec),runs=[])
 for emu in ('aap','simh'):
  log=d/(emu+'.log');status='PASS';error=None
  try:
   with log.open('w') as f:H['guest'](prefix,d,'pdp6',bits,emu,[asm],f)
  except Exception as e:status='FAIL';error=repr(e)
  r['runs'].append(dict(emulator=emu,status=status,error=error,log_sha256=sha(log)))
 print(bits,ac,bound,[v['status'] for v in r['runs']],flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:done=list(pool.map(execute,sorted(jobs.items())))
report=dict(schema='gcc-extra-range-v1296',baseline_sha256=sha(base),candidate_sha256=sha(new),oracle_sha256=sha(old),guest_runner_sha256=sha(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'),changes=changes,rows=done,counts=dict(collections.Counter(v['status'] for r in done for v in r['runs'])),vectors=sum(r['vectors'] for r in done),whole_program_replays=0);(work/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],report['vectors']);raise SystemExit(any(v['status']!='PASS' for r in done for v in r['runs']))
