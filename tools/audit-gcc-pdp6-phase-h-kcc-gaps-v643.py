#!/usr/bin/env python3
"""Verify failing KCC AAP guest outcomes independently on SIMH."""
import collections, concurrent.futures, hashlib, json, os, re, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]).resolve();out=w/'gaps-v643';out.mkdir();prefix=Path(os.environ['PDP10_PREFIX']);b=prefix/'bin';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();p=w/'run-v642/report.json';q=json.loads(p.read_text());assert sha(b/'kcc')==q['kcc_sha256'];assert all(sha(Path(n))==h for n,h in q['anchors'].items());env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'));env.pop('SIMH_PDP6',None)
def task(r):
 d=w/'run-v642'/r['cell'];z=out/r['cell'];z.mkdir();image=d/'guest.dxr';mp=d/'guest.map';assert sha(image)==r['image_sha256'] and sha(mp)==r['map_sha256'];addr={s:int(v,8) for s,v in (l.split() for l in mp.read_text().splitlines())};aap=d/'aap-profile.log';labels=('__test_exit','fail_id');vals=re.findall(r'^P10RUN_WORD_V1 (\d+) ([0-7]{6}) ([0-7]{12})$',aap.read_text(),re.M);assert len(vals)==2 and all(int(v[1],8)==addr[n] and int(v[0])==i for i,(v,n) in enumerate(zip(vals,labels)));assert any(int(v[2],8) for v in vals);im=z/'guest.simh';ini=z/'guest.ini';log=z/'simh.log';subprocess.run([b/'dxrconvert','--simh','-b','1000','--no-go',image,im],env=env,check=True,stdout=subprocess.DEVNULL,timeout=60);ini.write_text('do %s\nbreak 20\ndeposit PC 1000\nstep 100000000\n'%im+''.join('echo CHECK %s\nexamine %o\n'%(n,addr[n]) for n in labels)+'quit\n');
 with log.open('wb') as f:subprocess.run([b/'pdp6',ini],env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
 s=log.read_text();actual=[]
 for n in labels:
  m=re.search(r'^CHECK '+n+r'\s*\n0*%o:\s+([0-7]{12})\s*$'%addr[n],s,re.M);assert m,n;actual.append(int(m[1],8))
 expected=[int(v[2],8) for v in vals];status='CONFIRMED' if actual==expected and 'HALT instruction, PC: 000000' in s else 'DISAGREEMENT';return dict(cell=r['cell'],test=r['test'],arch=r['arch'],aap=expected,simh=actual,status=status,image_sha256=sha(image),aap_log_sha256=sha(aap),simh_log_sha256=sha(log))
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:rows=list(ex.map(task,[r for r in q['rows'] if r['status']=='AAP_GAP']))
assert len(rows)==16;report=dict(schema='gcc-pdp6-phase-h-kcc-gaps-v643',parent_sha256=sha(p),rows=rows,counts=dict(collections.Counter(r['status'] for r in rows)));(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(report['counts'],flush=True)
