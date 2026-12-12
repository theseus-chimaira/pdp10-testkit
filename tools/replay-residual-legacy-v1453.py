#!/usr/bin/env python3
"""Replay residual G programs with installed legacy DAS, existing link/model oracle."""
import collections,concurrent.futures,json,os,re,runpy,sys,subprocess
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';sys.path.insert(0,str(root/'tools'));V=runpy.run_path(str(root/'tools/measure-gcc-pdp6-phase-h-v588.py'));C=runpy.run_path(str(root/'tools/test-gcc-pdp6-runtime-compat-v169.py'));sha=V['sha'];L=C['L'];O=C['O'];prefix=Path(os.environ['PDP10_PREFIX']);b=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'));out=w/'residual-legacy-v1453';out.mkdir()
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
for n in ('crt0-upstream-v1','abort-v1'):L['run']([b/'das','-B','-F','-C','-o',out/(n+'.dobj'),root/'support'/(n+'.s')],out/(n+'.log'),env)
report=json.load(open(w/'extra-legacy-v1452/report.json'));jobs=[x for x in report['rows'] if x['domain'].startswith('residual')];assert len(jobs)==32;arcs={}
for arch in ('base','pdp6'):
 for bits in (71,72):
  raw='raw72/' if bits==72 else ''
  for n in (raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'):
   if n not in arcs:arcs[n]=O['archive'](lib/n)
def task(x):
 k=x['domain'],x['cell'];d=out/k[0]/k[1];d.mkdir(parents=True);m=re.search(r'(71|72)-(base|pdp6)-(O[012s])$',k[1]);bits=int(m[1]);arch=m[2];raw='raw72/' if bits==72 else '';names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a');r=dict(domain=k[0],cell=k[1],status='FAIL',variants={})
 try:
  for tag in ('old','new'):
   z=d/tag;z.mkdir();obj=w/'extra-legacy-v1452'/k[0]/k[1]/(tag+'-legacy.dobj');assert sha(obj)==x['objects'][tag]['legacy'];roots=[out/'crt0-upstream-v1.dobj',obj,out/'abort-v1.dobj'];image=z/'guest.dxr';mp=z/'guest.map';L['run']([b/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',image,'-M',mp,*roots,*[lib/n for n in names]],z/'link.log',env);addr,link=C['replay'](roots,{n:arcs[n] for n in names},z,(),False);req=z/'batch-v169.txt';req.write_text('P10RUN_BATCH_V1\n%s\n1000\n1000\n100000000\n%s\n'%(image,'\n'.join('%o'%addr[k] for k in ('__test_exit','fail_id'))));plog=z/'aap-profile.log';L['run']([b/'pdp6-aap-batch-v1',req],plog,dict(env,P10PERF_AAP_V3='1'));txt=plog.read_text();stops=re.findall(r'^P10RUN_STOP_V1 HALT 000000 (\d+)$',txt,re.M);assert len(stops)==1;perf=V['parse_profile'](txt,int(stops[0]),[addr[t] for t in ('__test_exit','fail_id')]);(z/'aap.log').write_text('\n'.join(l for l in txt.splitlines() if l.startswith('P10RUN_'))+'\n');si=z/'guest.simh';L['run']([b/'dxrconvert','--simh','-b','1000','--no-go',image,si],z/'convert.log',env);ini=z/'guest.ini';ini.write_text('do %s\nbreak 20\ndeposit PC 1000\nstep 100000000\n'%si+''.join('echo CHECK %s\nexamine %o\n'%(k,addr[k]) for k in ('__test_exit','fail_id'))+'quit\n');L['run']([b/'pdp6',ini],z/'simh.log',env);logs=C['verify_logs'](z,addr,0);words=list(O['words'](image));r['variants'][tag]=dict(**perf,**link,logs=logs,profile_sha256=sha(plog),resident_words=(words[1]>>18)+(words[1]&0o777777))
  a,q=r['variants']['old'],r['variants']['new'];r.update(status='PASS',delta_words=q['resident_words']-a['resident_words'],delta_ticks=q['ticks']-a['ticks'],delta_stack=q['stack_peak']-a['stack_peak'])
 except Exception as e:r['error']=repr(e)
 print(k,r['status'],[r.get(x) for x in ('delta_words','delta_ticks','delta_stack')],r.get('error',''),flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool, (out/'progress.jsonl').open('w') as f:
 rows=[]
 for x in pool.map(task,jobs):rows.append(x);f.write(json.dumps(x)+'\n');f.flush()
r=dict(schema='gcc-g-residual-legacy-v1453',rows=rows,counts=dict(collections.Counter(x['status'] for x in rows)));(out/'report.json').write_text(json.dumps(r,indent=2,sort_keys=True)+'\n');print('RESULT',r['counts'],flush=True)
