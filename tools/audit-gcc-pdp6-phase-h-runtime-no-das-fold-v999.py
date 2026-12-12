#!/usr/bin/env python3
"""Reuse the established DOBJ/DXR replay to compare the rebuilt archives."""
import collections, concurrent.futures, hashlib, json, os, re, runpy, subprocess, sys
from pathlib import Path
q,p,w=map(Path,sys.argv[1:]); root=Path.home()/'git/pdp10-testkit'; sys.path.insert(0,str(root/'tools'))
V=runpy.run_path(str(root/'tools/measure-gcc-pdp6-phase-h-v588.py')); C=runpy.run_path(str(root/'tools/test-gcc-pdp6-runtime-compat-v169.py')); O,L=C['O'],C['L']; sha,require=V['sha'],V['require']
prefix=Path(os.environ['PDP10_PREFIX']); new=p/'prefix-v997'; b=prefix/'bin'; base=w/'baseline-v985/report.json'; k=q/'kcc-v994/report.json'; runtime=json.loads((p/'identity-v997.json').read_text()); assert all(sha(prefix/n)==x['old'] and sha(new/n)==x['new'] for n,x in runtime.items()); env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp')); control=Path.home()/'tmp/gcc-phase-h-v589.yIKLP0/run'; crt,abort=control/'crt.dobj',control/'abort.dobj'; out=q/'runtime-v999';out.mkdir(); archives={};jobs=[]
for origin,path in [('gcc',base),('kcc',k)]:
 for x in json.loads(path.read_text())['rows']:
  assert x['status'] in ('PASS','EXACT');d=path.parent/x['cell'];obj=d/'oracle.dobj';assert sha(obj)==x['object_sha256'];roots=[crt,obj,abort];raw='raw72/' if x['bits']==72 else '';lib='lib/gcc-lib/pdp10-dec-none/3.2/'; names=[lib+raw+'freestanding/libp10c-v2.a',lib+('pdp6/' if x['arch']=='pdp6' else '')+raw+'libgcc.a'] if origin=='gcc' else ['lib/kcc/freestanding/libp10c-v2.a'];
  if origin=='kcc':
   for i,r in enumerate(x['runtime_files']):
    z=d/('rt%d.dobj'%i);assert sha(z)==r['object_sha256'];roots.append(z)
  for n in names:
   for pref in (prefix,new):
    if (pref,n) not in archives:archives[pref,n]=O['archive'](pref/n)
  jobs.append((origin,x,roots,names))
def task(job):
 origin,x,roots,names=job; d=out/(origin+'-'+x['cell']);d.mkdir();result=dict(cell=x['cell'],compiler=origin,status='FAIL')
 try:
  images=[]; maps=[]; selected=[]
  for pref,tag in [(prefix,'old'),(new,'new')]:
   z=d/tag;z.mkdir();L['run']([b/'dlink','--integer-abi=%d'%x['bits'],'-b','1000','-o',z/'guest.dxr','-M',z/'guest.map',*roots,*[pref/n for n in names]],z/'link.log',env);addr,link=C['replay'](roots,{n:archives[pref,n] for n in names},z,(),False);images.append(link['image_sha256']);maps.append(link['map_sha256']);selected.append(link['selected'])
  result.update(old_image=images[0],new_image=images[1],old_map=maps[0],new_map=maps[1],selected_old=selected[0],selected_new=selected[1]);
  if 'image_sha256' in x:assert images[0]==x['image_sha256'] and maps[0]==x['map_sha256']
  if images[0]==images[1] and maps[0]==maps[1]:result.update(status='EXACT',image_words=x['image_words'],ticks=x['ticks'],stack_peak=x['stack_peak'],delta_words=0,delta_ticks=0,delta_stack=0);return result
  z=d/'new';image=z/'guest.dxr';a=[addr[n] for n in ('__test_exit','fail_id')];req=z/'request.txt';req.write_text('P10RUN_BATCH_V1\n%s\n1000\n1000\n100000000\n%s\n'%(image,'\n'.join('%o'%v for v in a)));log=z/'aap-profile.log';L['run']([b/'pdp6-aap-batch-v1',req],log,dict(env,P10PERF_AAP_V3='1'));s=log.read_text();stops=re.findall(r'^P10RUN_STOP_V1 HALT 000000 (\d+)$',s,re.M);assert len(stops)==1;result.update(V['parse_profile'](s,int(stops[0]),a),profile_sha256=sha(log));im=z/'guest.simh';ini=z/'guest.ini';L['run']([b/'dxrconvert','--simh','-b','1000','--no-go',image,im],z/'convert.log',env);ini.write_text('do %s\nbreak 20\ndeposit PC 1000\nstep 100000000\n'%im+''.join('echo CHECK %s\nexamine %o\n'%(n,addr[n]) for n in ('__test_exit','fail_id'))+'quit\n');L['run']([b/'pdp6',ini],z/'simh.log',env);(z/'aap.log').write_text('\n'.join(l for l in s.splitlines() if l.startswith('P10RUN_'))+'\n');result['logs']=C['verify_logs'](z,addr,0);ws=O['words'](image);tot,bs=ws[1]>>18,ws[1]&0o777777;txt=ws[2]>>18;result.update(status='PASS',image_words=[txt,tot-txt,bs],delta_words=tot+bs-sum(x['image_words']),delta_ticks=result['ticks']-x['ticks'],delta_stack=result['stack_peak']-x['stack_peak'])
 except Exception as e:result['error']=str(e)
 return result
rows=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex,(out/'progress.jsonl').open('x') as f:
 for future in concurrent.futures.as_completed([ex.submit(task,j) for j in jobs]):
  r=future.result();rows.append(r);f.write(json.dumps(r,sort_keys=True)+'\n');f.flush()
  if r['status']!='EXACT' or len(rows)%100==0:print(len(rows),r['compiler'],r['cell'],r['status'],r.get('error',''),flush=True)
report=dict(schema='gcc-pdp6-phase-h-runtime-no-das-fold-v999',gcc_baseline_sha256=sha(base),kcc_baseline_sha256=sha(k),runtime_identity_sha256=sha(p/'identity-v997.json'),rows=sorted(rows,key=lambda x:(x['compiler'],x['cell'])),counts=dict(collections.Counter((x['compiler']+'-'+x['status']) for x in rows)));(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],flush=True)
