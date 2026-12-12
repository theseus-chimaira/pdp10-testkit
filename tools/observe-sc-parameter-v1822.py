#!/usr/bin/env python3
"""Replay exact H SC parameter assemblies with the existing V206 observer."""
import collections, concurrent.futures, json, os, runpy, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';p=Path.home()/'tmp';sys.path.insert(0,str(root/'tools'));t=runpy.run_path(str(root/'tools/test-gcc-pdp6-sc-root-transactions-v206.py'));C,O,sha,L=(t[k] for k in ('C','O','sha','L'));prefix=Path(os.environ['PDP10_PREFIX']);b=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';das=p/'gcc-phase-h-no-fold-v992.tzld4N/das-v992';control=p/'gcc-phase-h-v589.yIKLP0/run';env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(p))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
work=w/'sc-parameter-observer-v1822';work.mkdir();prior=root/'manifests/PDP6-GCC-SC-ROOT-TRANSACTIONS-20261206-V206.json';q=json.load(prior.open());obs=p/'gcc-sc-static-v206.9FO7K1gx/grid-v206/observer';exe=obs/'pdp6-aap-watch-v206';model=q['observer'];assert sha(exe)==model['observer_sha256'] and sha(obs/'apr-batch-core-v1.c')==model['generated_cpu_sha256'] and sha(obs/'batch-watch-v206.c')==model['adapter_sha256'];assert all(sha(root.parent/k)==v for k,v in model['input_sha256'].items());arcs={};jobs=[];matrix={1763:Path('/home/theseus/tmp/gcc-o2-selector-v1621.ShJPiSoY/matrix-v1765'),1813:w/'matrix-v1815'};parent=json.load(open(root/'manifests/PDP6-GCC-PHASE-H-MATRIX-20261209-V591.json'));sources={v['cell']:v['source_sha256'] for r in parent['rows'] for v in r['variants'].values()};import hashlib
for ver,m in matrix.items():
 rows={r['cell']:r for r in json.load(open(m/'report.json'))['rows']}
 for bits in (71,72):
  for arch in ('pdp6',):
   cell='sc-root-parameter-%d-%s-O2'%(bits,arch);source_hash=hashlib.sha256(t['source']('parameter').encode('ascii')).hexdigest();assert source_hash==sources[cell];raw='raw72/' if bits==72 else '';names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
   for name in names:
    if name not in arcs:arcs[name]=O['archive'](lib/name)
   jobs.append((ver,cell,bits,arch,names,rows[cell],source_hash))
def task(j):
 ver,cell,bits,arch,names,row,source_hash=j;d=work/('%d-%s'%(ver,cell));d.mkdir();r=dict(version=ver,cell=cell,source_sha256=source_hash,status='FAIL')
 try:
  asm=matrix[ver]/cell/'oracle.s';assert sha(asm)==row['assembly_sha256'];obj=d/'oracle.dobj';L['run']([das,'-B','-C','-o',obj,asm],d/'assemble.log',env);assert sha(obj)==row['object_sha256'];roots=[control/'crt.dobj',obj,control/'abort.dobj'];image=d/'guest.dxr';mp=d/'guest.map';L['run']([b/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',image,'-M',mp,*roots,*[lib/name for name in names]],d/'link.log',env);addr,link=C['replay'](roots,{name:arcs[name] for name in names},d,(),False);assert link['image_sha256']==row['image_sha256'];logs=C['execute'](b,d,image,addr,env,False);trace=d/'watch.log';L['run']([exe,d/'batch-v169.txt'],trace,dict(env,WATCH202_S='%o'%addr['watch_scalar'],WATCH202_P='%o'%addr['watch_pair'],WATCH202_M='%o'%addr['phase'],WATCH206_P='%o'%addr['watch_parameter']));s=trace.read_text();assert 'P10RUN_STOP_V1 HALT' in s and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[k]) in s for i,k in enumerate(('__test_exit','fail_id')));seen=t['inspect'](trace,addr,'parameter');r.update(status='PASS',intervals=len(seen),requests=sum(len(x['events']) for x in seen),groups=seen,assembly_sha256=sha(asm),object_sha256=sha(obj),watch_sha256=sha(trace),**link,**logs)
 except Exception as e:r['error']=repr(e)
 print(ver,cell,r['status'],r.get('error',''),flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:done=list(pool.map(task,jobs))
report=dict(schema='gcc-sc-parameter-observer-v1822',observer_manifest_sha256=sha(prior),observer=model,assembler_sha256=sha(das),matrix_sha256={v:sha(m/'report.json') for v,m in matrix.items()},rows=done,counts=dict(collections.Counter(r['status'] for r in done)),marked_intervals=sum(r.get('intervals',0) for r in done),requests=sum(r.get('requests',0) for r in done));(work/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],report['marked_intervals'],report['requests']);raise SystemExit(any(r['status']!='PASS' for r in done))
