#!/usr/bin/env python3
"""Requalify changed Phase-G objects with the existing V169 replay/oracles."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,os,runpy,sys
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);p.add_argument('--report',type=Path,required=True);p.add_argument('--work',type=Path,required=True);p.add_argument('--report-sha256',required=True);a=p.parse_args();root=a.root.resolve();w=a.work.resolve();w.mkdir();sys.path.insert(0,str(root/'tools'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(a.report)==a.report_sha256
C=runpy.run_path(str(root/'tools/test-gcc-pdp6-runtime-compat-v169.py'));O,L=C['O'],C['L'];prefix=Path(os.environ['PDP10_PREFIX']);b=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';m=root/'manifests/PDP6-GCC-PHASE-H-PACKED-EVEN-SKIP-20261209-V806.json';assert sha(m)=='9bb4ea1e4498d701a9955923de9897b8de967d8483f8e72d11a207e3925952d6';base=json.loads(m.read_text());assert all(sha(prefix/n)==h for n,h in base['installed_files'].items() if n.endswith('.a'))
allrows={(r['domain'],r['cell']):r for r in map(json.loads,a.report.read_text().splitlines())};rows=[r for r in allrows.values() if r['status']=='OBJECT_CHANGED'];assert len(rows)==18
import re
controls={(r['domain'],r['cell']):r for r in map(json.loads,Path('/home/theseus/tmp/gcc-phase-h-kcc-stream-v1044.5zK1t4/extra-v1067/results.jsonl').read_text().splitlines())}
if w.name=='extra-control-v1085':
 rows=[controls[r['domain'],r['cell']] for r in rows if r['domain']=='floating'];assert len(rows)==12 and all(r['status']=='EXACT' for r in rows)
crt=root/'support/crt0-upstream-v1.s';abort=root/'support/abort-v1.s';env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
das=Path('/home/theseus/tmp/gcc-phase-h-no-fold-v992.tzld4N/das-v992')
for src,name in ((crt,'crt'),(abort,'abort'),(root/'support/crt0.s','crt-own'),(root/'support/exit-v1.s','exit')):L['run']([das,'-B','-C','-o',w/(name+'.dobj'),src],w/(name+'.log'),env)
arcs={}
for bits in (71,72):
 for arch in ('base','pdp6'):
  raw='raw72/' if bits==72 else '';names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a');arcs[bits,arch]={n:O['archive'](lib/n) for n in names}
def task(r):
 d=w/r['domain']/r['cell'];d.mkdir(parents=True);asm=Path(r['assembly']);assert sha(asm)==r['new_sha256'];assert sha(Path(r['source']))==r['source_sha256'];bits=int(next(x for x in r['args'] if x.startswith('-mlong-long-'))[12:-3]);arch=next(x for x in r['args'] if x.startswith('-march='))[7:];obj=d/'oracle.dobj';cmd=[das,'-B','-C'] if r['domain']=='residual373' else [das,'-c'];L['run']([*cmd,'-o',obj,asm],d/'assemble.log',env);assert (sha(obj)==sha(asm.parent/'new.dobj') if r['status']=='OBJECT_CHANGED' else sha(asm)==r['old_sha256']);roots=[w/'crt.dobj',obj,w/'abort.dobj'] if r['domain']=='residual373' else [w/'crt-own.dobj',obj,w/'exit.dobj',w/'abort.dobj'];
 if r['domain']=='floating':
  case=allrows['floating',r['cell'].rsplit('/',1)[0]+'/case-v77.c'];casmasm=Path(case['assembly']);assert case['status']=='EXACT' and sha(casmasm)==case['new_sha256']==case['old_sha256'] and sha(Path(case['source']))==case['source_sha256'];assert case['args']==r['args'];L['run']([das,'-c','-o',d/'case.dobj',casmasm],d/'case-assemble.log',env);roots=[w/'crt.dobj',d/'case.dobj',obj,w/'abort.dobj'];
 L['run']([b/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,*[lib/n for n in arcs[bits,arch]]],d/'link.log',env);addr,link=C['replay'](roots,arcs[bits,arch],d,(),False);addr=dict(addr,fail_id=addr['semantic_fail_id']) if 'fail_id' not in addr and 'semantic_fail_id' in addr else addr
 try:
  logs=C['execute'](b,d,d/'guest.dxr',addr,env,False);status='PASS';outcome={'aap':(0,0),'simh':(0,0)}
 except ValueError:
  # Retain exact failing guest results from the unchanged V169 oracle.
  al=(d/'aap.log').read_text();sl=(d/'simh.log').read_text();assert 'P10RUN_STOP_V1 HALT' in al and 'HALT instruction, PC: 000000' in sl
  av=tuple(int(re.search(r'^P10RUN_WORD_V1 %d %06o ([0-7]+)$'%(i,addr[n]),al,re.M)[1],8) for i,n in enumerate(('__test_exit','fail_id')))
  sv=tuple(int(re.search(r'^CHECK '+n+r'\s*\n0*%o:\s+([0-7]+)'%addr[n],sl,re.M)[1],8) for n in ('__test_exit','fail_id'))
  logs={n+'_log_sha256':sha(d/(n+'.log')) for n in ('aap','simh')};status='FAIL';outcome={'aap':av,'simh':sv}
 print(r['domain'],r['cell'],status,outcome,flush=True);return dict(domain=r['domain'],cell=r['cell'],status=status,outcome=outcome,object_sha256=sha(obj),**link,logs=logs)
with ThreadPoolExecutor(max_workers=4) as e:done=list(e.map(task,rows))
(w/'report.json').write_text(json.dumps(dict(schema='gcc-pdp6-phase-h-extra-requalification-v1085',parent_sha256=sha(a.report),rows=done,guest_runs=2*len(done),support_sha256={str(x):sha(x) for x in (crt,abort,root/'support/crt0.s',root/'support/exit-v1.s')}),indent=2,sort_keys=True)+'\n');print('RESULT', {k:sum(r['status']==k for r in done) for k in ('PASS','FAIL')},flush=True)
