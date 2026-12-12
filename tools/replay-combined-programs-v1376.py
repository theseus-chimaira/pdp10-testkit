#!/usr/bin/env python3
"""Rebind changed G462 programs to the existing V169 execution/link oracle."""
import collections, concurrent.futures, json, os, re, runpy, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';p=Path.home()/'tmp';sys.path.insert(0,str(root/'tools'));V=runpy.run_path(str(root/'tools/measure-gcc-pdp6-phase-h-v588.py'));C=runpy.run_path(str(root/'tools/test-gcc-pdp6-runtime-compat-v169.py'));sha=V['sha'];L=C['L'];O=C['O'];prefix=Path(os.environ['PDP10_PREFIX']);b=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';das=p/'gcc-phase-h-no-fold-v992.tzld4N/das-v992';control=p/'gcc-phase-h-v589.yIKLP0/run';env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(p))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
base=p/'gcc-div-allocation-v1309.BCiBxB/extra-v1320/results.jsonl';trial=w/'extra-v1371/results.jsonl';a,brows=[{(x['domain'],x['cell']):x for x in map(json.loads,f.open())} for f in (base,trial)];assert len(a)==len(brows)==462 and set(a)==set(brows)
work=w/'programs-v1376';work.mkdir();groups=collections.defaultdict(list);arcs={}
for k in sorted(brows):groups[(k[0],k[1].rsplit('/',1)[0] if k[0]=='floating' else k[1])].append(k)
jobs=[]
for g,ks in groups.items():
 if not g[0].startswith('lowering') or not g[1].startswith('movement/'):continue
 if not any(a[k]['new_sha256']!=brows[k]['new_sha256'] and (Path(a[k]['assembly']).parent/'new.dobj').read_bytes()!=(Path(brows[k]['assembly']).parent/'new.dobj').read_bytes() for k in ks):continue
 args=brows[ks[0]]['args'];bits=int(next(v[12:-3] for v in args if v.startswith('-mlong-long-')));arch=next(v[7:] for v in args if v.startswith('-march='));raw='raw72/' if bits==72 else '';names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
 for name in names:
  if name not in arcs:arcs[name]=O['archive'](lib/name)
 jobs.append((g,ks,bits,arch,names))
assert len(jobs)==4

M=root/'manifests';fpfile=M/'PDP6-GCC-FLOATING-GRID-20261206-V226.json';lowerfile=M/'PDP6-GCC-PHASE-G-STATIC-20261208-V334.json';assert sha(fpfile)=='62fe0426dea4aee47ca5ad2c361f6a1c38cc9b6b8e5ad50ad6a315bf503c9862';fp={r['group']+'/'+r['cell']:r for r in json.loads(fpfile.read_text())['rows']};lower=json.loads(lowerfile.read_text());lm={r['group']+'/'+r['cell']:r for r in lower['lowering']['rows']}


def task(j):
 g,ks,bits,arch,names=j;d=work/g[0]/g[1];d.mkdir(parents=True);out=dict(domain=g[0],cell=g[1],status='FAIL',variants={})
 try:
  for tag,table in [('1318',a),('1369',brows)]:
   z=d/tag;z.mkdir();inputs=[];libnames=names
   if g[0]=='floating':
    row=fp[g[1]];assert row['group']=='fold';art=p/'gcc-pdp6-fold-exec-v77.8ypu37me'/row['cell'];historical=sorted((art/'aap').glob('p10run-*.dobj'));assert len(historical)==len(row['roots'])==3;assert all(sha(f)==sha(art/'simh'/f.name)==r['object_sha256'] for f,r in zip(historical,row['roots']));roots=[historical[0]];libnames=names[1:];rpt=art/'simh/guest.report.txt';assert sha(rpt)==row['reports']['simh']['report_sha256'];simh=Path(re.search(r'^simh=(.*)$',rpt.read_text(),re.M)[1]);assert sha(simh)==row['reports']['simh']['emulator_sha256'];assert re.findall(r'^__P10RUN_EXPECT__ (\S+) [0-7]+ ([0-7]+)$',rpt.read_text(),re.M)==[('__test_exit','000000000000'),('fail_id','000000000000')]
   else:
    assert g[0]=='lowering';row=lm[g[1]];art=Path(lower['work'])/'lowering'/g[1];historical=sorted((art/'aap').glob('p10run-*.dobj'));assert len(historical)==4 and 'caller-v334' in historical[1].name;assert all(sha(f)==sha(art/'simh'/f.name) for f in historical);assert all(sha(art/m/'guest.report.txt')==row['models'][m]['report_sha256'] for m in ('aap','simh'));roots=[historical[0]];simh=b/'pdp6'
   out['historical_roots']=[dict(path=str(f),sha256=sha(f)) for f in historical];out['simh_sha256']=sha(simh)
   for i,k in enumerate(ks):
    s=Path(table[k]['assembly']);assert sha(s)==table[k]['new_sha256'];obj=z/('%d.dobj'%i);L['run']([das,*(['-B','-C'] if g[0].startswith('residual') else ['-c']),'-o',obj,s],z/('assemble-%d.log'%i),env);roots.append(obj);inputs.append(dict(assembly_sha256=sha(s),object_sha256=sha(obj)))
   if g[0]=='lowering':roots.extend(historical[2:])
   image=z/'guest.dxr';mp=z/'guest.map';L['run']([b/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',image,'-M',mp,*roots,*[lib/name for name in libnames]],z/'link.log',env);addr,link=C['replay'](roots,{name:arcs[name] for name in libnames},z,(),False);assert 'fail_id' not in addr and 'semantic_fail_id' in addr;addr=dict(addr,fail_id=addr['semantic_fail_id']);request=z/'batch-v169.txt';request.write_text('P10RUN_BATCH_V1\n%s\n1000\n1000\n100000000\n%s\n'%(image,'\n'.join('%o'%addr[k] for k in ('__test_exit','fail_id'))));L['run']([b/'pdp6-aap-batch-v1',request],z/'aap.log',env);si=z/'guest.simh';L['run']([b/'dxrconvert','--simh','-b','1000','--no-go',image,si],z/'convert.log',env);ini=z/'guest.ini';ini.write_text('do %s\nbreak 20\ndeposit PC 1000\nstep 100000000\n'%si+''.join('echo CHECK %s\nexamine %o\n'%(k,addr[k]) for k in ('__test_exit','fail_id'))+'quit\n');L['run']([simh,ini],z/'simh.log',env);logs=C['verify_logs'](z,addr,0);plog=z/'aap-profile.log';L['run']([b/'pdp6-aap-batch-v1',z/'batch-v169.txt'],plog,dict(env,P10PERF_AAP_V3='1'));txt=plog.read_text();stop=re.findall(r'^P10RUN_STOP_V1 HALT 000000 (\d+)$',txt,re.M);assert len(stop)==1;perf=V['parse_profile'](txt,int(stop[0]),[addr[t] for t in ('__test_exit','fail_id')]);assert all(t in txt.splitlines() for t in (z/'aap.log').read_text().splitlines());words=list(O['words'](image));out['variants'][tag]=dict(**perf,**link,logs=logs,inputs=inputs,profile_sha256=sha(plog),resident_words=(words[1]>>18)+(words[1]&0o777777))
  old,new=[out['variants'][tag] for tag in ('1318','1369')];out.update(status='PASS',delta_words=new['resident_words']-old['resident_words'],delta_ticks=new['ticks']-old['ticks'],delta_stack=new['stack_peak']-old['stack_peak'])
 except Exception as e:out['error']=repr(e)
 print(g,out['status'],[out.get(k) for k in ('delta_words','delta_ticks','delta_stack')],out.get('error',''),flush=True);return out
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool, (work/'progress.jsonl').open('w') as f:
 futures=[pool.submit(task,j) for j in jobs];done=[]
 for t in concurrent.futures.as_completed(futures):r=t.result();done.append(r);f.write(json.dumps(r)+'\n');f.flush()
report=dict(schema='gcc-range-programs-v1376',baseline=sha(base),candidate=sha(trial),rows=sorted(done,key=lambda x:(x['domain'],x['cell'])),counts=dict(collections.Counter(r['status'] for r in done)));(work/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts']);raise SystemExit(any(r['status']!='PASS' for r in done))
