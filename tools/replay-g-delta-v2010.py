#!/usr/bin/env python3
"""Replay the changed G residual, lowering and floating cells using existing V169/V588 oracles."""
import pathlib as P,sys,json,hashlib,os,runpy,re,subprocess
from concurrent.futures import ThreadPoolExecutor
w,p=map(P.Path,sys.argv[1:]);root=P.Path.home()/'git/pdp10-testkit';sys.path.insert(0,str(root/'tools'))
C=runpy.run_path(str(root/'tools/test-gcc-pdp6-runtime-compat-v169.py'));V=runpy.run_path(str(root/'tools/measure-gcc-pdp6-phase-h-v588.py'));O,L=C['O'],C['L'];sha=lambda f:hashlib.sha256(P.Path(f).read_bytes()).hexdigest()
b=P.Path(os.environ['PDP10_PREFIX'])/'bin';lib=b.parent/'lib/gcc-lib/pdp10-dec-none/3.2'
prod=json.loads((root/'manifests/PDP6-GCC-PHASE-H-PRODUCTION-20261211-V1454.json').read_text())
for n,h in prod['installed_files'].items():
 if n.endswith('.a'):assert sha(b.parent/n)==h
assert sha(b/'pdp6-aap-batch-v1')==V['PROBE_SHA']
env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(P.Path.home()/'tmp'))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
before=p/'extra-v1999/results.jsonl';after=w/'extra-v2008/results.jsonl'
a={(r['domain'],r['cell']):r for r in map(json.loads,before.read_text().splitlines())};c={(r['domain'],r['cell']):r for r in map(json.loads,after.read_text().splitlines())}
assert len(a)==len(c)==462 and a.keys()==c.keys()
keys=[k for k in a if a[k]['new_sha256']!=c[k]['new_sha256']];assert len(keys)==28 and all(k[0] in ('lowering','floating','residual372','residual373') for k in keys)
out=w/'g-replay-v2010';out.mkdir()
modes={'nofold':P.Path.home()/'tmp/gcc-phase-h-no-fold-v992.tzld4N/das-v992','legacy':b/'das'}
for mode,das in modes.items():
 d=out/mode;d.mkdir()
 for src,name in ((root/'support/crt0-upstream-v1.s','crt'),(root/'support/crt0.s','crt-own'),(root/'support/exit-v1.s','exit'),(root/'support/abort-v1.s','abort')):
  L['run']([das,'-B','-C','-o',d/(name+'.dobj'),src],d/(name+'.log'),env)
def task(job):
 mode,k,version=job; r=(a if version=='control' else c)[k];asm=P.Path(r['assembly']);assert sha(asm)==r['new_sha256'] and sha(r['source'])==r['source_sha256'];bits=int(next(x for x in r['args'] if x.startswith('-mlong-long-'))[12:-3]);arch=next(x for x in r['args'] if x.startswith('-march='))[7:]
 d=out/mode/version/k[0]/k[1];d.mkdir(parents=True)
 obj=d/'oracle.dobj';L['run']([modes[mode],'-c','-o',obj,asm],d/'assemble.log',env)
 raw='raw72/' if bits==72 else '';names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a');arcs={n:O['archive'](lib/n) for n in names}
 roots=[out/mode/'crt.dobj',obj,out/mode/'exit.dobj',out/mode/'abort.dobj']
 if k[0]=='floating':
  ck=('floating',k[1].rsplit('/',1)[0]+'/'+('operator-v77.c' if k[1].endswith('/case-v77.c') else 'case-v77.c'));case=(a if version=='control' else c)[ck];assert a[ck]['new_sha256']==c[ck]['new_sha256'];casm=P.Path(case['assembly']);assert sha(casm)==case['new_sha256'] and sha(case['source'])==case['source_sha256'];assert case['args']==r['args']
  L['run']([modes[mode],'-c','-o',d/'case.dobj',casm],d/'case-assemble.log',env)
  roots.insert(2 if k[1].endswith('/case-v77.c') else 1,d/'case.dobj')
 # The fixtures use either their own exit word or the upstream CRT.
 if any(name=='__test_exit' and kind==1
        for f in roots[1:] for name,kind,section,value
        in O['object_data'](O['words'](f))['symbols']):
  roots[0]=out/mode/'crt-own.dobj'
 image=d/'guest.dxr';mp=d/'guest.map';L['run']([b/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',image,'-M',mp,*roots,*[lib/n for n in names]],d/'link.log',env)
 addr,link=C['replay'](roots,arcs,d,(),False);addr=dict(addr,fail_id=addr['semantic_fail_id']) if 'fail_id' not in addr and 'semantic_fail_id' in addr else addr
 sim=P.Path.home()/'tmp/gcc-phase-h-kcc-stream-v1044.5zK1t4/simh-v1089/prefix/bin'
 assert sha(sim/'pdp6')=='092e8f0ee5b6acc580c51499234e11e4762fe9ec5fe2d6dacbac7a72543f3b66'
 assert sha(sim/'pdp6-aap-batch-v1')==sha(b/'pdp6-aap-batch-v1') and sha(sim/'dxrconvert')==sha(b/'dxrconvert')
 logs=C['execute'](sim,d,image,addr,env,False)
 log=d/'aap-profile.log';L['run']([b/'pdp6-aap-batch-v1',d/'batch-v169.txt'],log,dict(env,P10PERF_AAP_V3='1'))
 text=log.read_text();steps=int(re.search(r'^P10RUN_STOP_V1 HALT 000000 (\d+)$',text,re.M)[1]);metrics=V['parse_profile'](text,steps,[addr[n] for n in ('__test_exit','fail_id')]);assert metrics['stack_peak'] is not None
 z=O['words'](image);total=(z[1]>>18)+(z[1]&0o777777)
 print(mode,k[1],version,'PASS',total,metrics['ticks'],metrics['stack_peak'],flush=True)
 return dict(mode=mode,domain=k[0],cell=k[1],version=version,status='PASS',resident_words=total,object_sha256=sha(obj),assembly_sha256=sha(asm),profile_sha256=sha(log),**link,logs=logs,**metrics)
with ThreadPoolExecutor(max_workers=4) as ex:rows=list(ex.map(task,[(mode,k,v) for mode in modes for k in keys for v in ('control','candidate')]))
g={(r['mode'],r['domain'],r['cell'],r['version']):r for r in rows};deltas=[]
for mode in modes:
 for k in keys:
  x,y=g[mode,k[0],k[1],'control'],g[mode,k[0],k[1],'candidate'];d=[y[n]-x[n] for n in ('resident_words','ticks','stack_peak')];deltas.append(dict(mode=mode,domain=k[0],cell=k[1],delta=d,absolute_loss=any(v>0 for v in d)))
j=dict(schema='gcc-g-lowering-replay-v2010',control_report_sha256=sha(before),candidate_report_sha256=sha(after),rows=rows,deltas=deltas,absolute_losses=sum(r['absolute_loss'] for r in deltas))
(out/'report.json').write_text(json.dumps(j,indent=2,sort_keys=True)+'\n');print('RESULT',len(rows),j['absolute_losses'],deltas,flush=True)
