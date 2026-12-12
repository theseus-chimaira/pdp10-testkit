#!/usr/bin/env python3
"""Rebind the existing V300 range printer and guest oracle to V1292."""
import collections, concurrent.futures, json, os, re, runpy, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';prefix=Path(os.environ['PDP10_PREFIX']);old=root/'workdir/phase-g-coverage-v300/range-direct-r4-v300.py';R=runpy.run_path(str(old));H=runpy.run_path(str(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'));sha=H['sha'];cc=w/'compiler-v1292/cc1';work=w/'range-v1297';work.mkdir();rows=[dict(code=27,plus=False,memory=False,branch=True,offset=0,bound=bound,a=ac,x=ac) for bound in (0,1,262143,262144,34359738367,34359738368,34359738369,68719476735) for ac in (1,14)] + [dict(code=22,plus=False,memory=False,branch=True,offset=0,bound=bound,a=ac,x=ac) for bound in (34359738368,34359738369,68719476735) for ac in (1,14)];jobs=[];probes=[]
for bits in (71,72):
 d=work/('printer-%d'%bits);d.mkdir();(d/'seed.c').write_text('unsigned f(unsigned x){return x<<3;}\n');(d/'probe.gdb').write_text(R['probe'](bits,rows));log=d/'gdb.log'
 with log.open('wb') as f:subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
 txt=log.read_text();marks=[list(map(int,l.split()[1:])) for l in txt.splitlines() if l.startswith('CASE ')];assert len(marks)==len(rows) and 'DONE' in txt and 'ERROR ' not in txt and 'REJECT ' not in txt,txt[-4000:]
 for i,code,alt,length in marks:
  seq=(d/('seq-%03d.s'%i)).read_text();assert code==rows[i]['code'] and len(seq.splitlines())==length,(i,code,length,seq);jobs.append((bits,i,rows[i],seq,length))
 probes.append(dict(bits=bits,cases=len(marks),log_sha256=sha(log),script_sha256=sha(d/'probe.gdb')))
print('printer cases',len(jobs),'short',sum(t[4]==2 for t in jobs),flush=True)
def execute(t):
 bits,i,c,seq,length=t;d=work/('%d-%03d'%(bits,i));d.mkdir();asm=d/'oracle.s';text,vec=R['harness'](c,seq);needle=' move 17,saved_sp\n setzm fail_id\n setz 1,\n popj 17,';assert text.count(needle)==1;check=' move 17,saved_sp\n setzm fail_id\n'
 for v in vec:
  n=v['vector'];check+=' skipe 0,case_%d\n movem 0,fail_id\n'%n
 check+=' setz 1,\n skipe fail_id\n movei 1,1\n popj 17,';asm.write_text(text.replace(needle,check),encoding='ascii');r=dict(bits=bits,index=i,row=c,length=length,sequence=seq,source_sha256=sha(asm),vectors=len(vec),runs=[])
 for emu in ('aap','simh'):
  log=d/(emu+'.log');status='PASS';error=None
  try:
   with log.open('w') as f:H['guest'](prefix,d,'pdp6',bits,emu,[asm],f)
  except Exception as e:status='FAIL';error=repr(e)
  r['runs'].append(dict(emulator=emu,status=status,error=error,log_sha256=sha(log)))
 print(bits,i,length,[v['status'] for v in r['runs']],flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:done=list(pool.map(execute,jobs))
report=dict(schema='gcc-range-branch-v1297',compiler_sha256=sha(cc),oracle_sha256=sha(old),guest_runner_sha256=sha(root/'tools/test-gcc-pdp6-typed-wrap-v142b.py'),probes=probes,rows=done,counts=dict(collections.Counter(v['status'] for r in done for v in r['runs'])),vectors=sum(r['vectors'] for r in done),short_sequences=sum(r['length']==2 for r in done));(work/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],report['vectors'],report['short_sequences']);raise SystemExit(any(v['status']!='PASS' for r in done for v in r['runs']))
