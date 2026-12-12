#!/usr/bin/env python3
"""Rebind the existing V194 value fixture and V202 physical access observer."""
import collections, concurrent.futures, hashlib, json, os, re, runpy, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';p=Path.home()/'tmp';sys.path.insert(0,str(root/'tools'));t=runpy.run_path(str(root/'tools/test-gcc-pdp6-packed-transactions-v202.py'));C,O,sha,L=(t[k] for k in ('C','O','sha','L'));prefix=Path(os.environ['PDP10_PREFIX']);b=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';das=p/'gcc-phase-h-no-fold-v992.tzld4N/das-v992';control=p/'gcc-phase-h-v589.yIKLP0/run';env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(p))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
work=w/'packed-observer-v2018';work.mkdir();ob=work/'observer';ob.mkdir();exe,model=t['observer'](ob);orig=json.loads((root/'manifests/PDP6-GCC-PACKED-TRANSACTIONS-20261206-V202A.json').read_text())['observer'];assert all(model[k]==orig[k] for k in ('input_sha256','generated_cpu_sha256','adapter_sha256','model_id'));versions={2005:Path('/home/theseus/tmp/gcc-o2-push-policy-v2003.g7Lz4Hkt/combined-v2005/cc1'),2014:w/'wide-index-v2014/cc1'};wide=runpy.run_path(str(root/'tools/test-gcc-pdp6-packed-wide-transactions-v203.py'));arcs={};jobs=[]
for n in versions:
 for bits in (71,72):
  for arch in ('base','pdp6'):
   raw='raw72/' if bits==72 else '';names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
   for name in names:
    if name not in arcs:arcs[name]=O['archive'](lib/name)
   for opt in ('O2','Os'):
    for fixture in (202,203):jobs.append((n,bits,arch,opt,names,fixture))
def task(j):
 n,bits,arch,opt,names,fixture=j;cell='%d-%d-%s-%s-%d'%(n,bits,arch,opt,fixture);d=work/cell;d.mkdir();r=dict(version=n,bits=bits,arch=arch,opt=opt,fixture=fixture,status='FAIL');src=root/'tests/semantic/regression'/('gcc-pdp6-packed-'+('wide-' if fixture==203 else '')+'transactions-v%d.c'%fixture)
 try:
  asm=d/'oracle.s';obj=d/'oracle.dobj';L['run']([b/'pdp10-dec-none-gcc','-B'+str(versions[n].parent)+'/', '-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I',root/'support/gcc','-I',root/'support/common','-S',src,'-o',asm],d/'compile.log',env);L['run']([das,'-B','-C','-o',obj,asm],d/'assemble.log',env);roots=[control/'crt.dobj',obj,control/'abort.dobj'];image=d/'guest.dxr';mp=d/'guest.map';L['run']([b/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',image,'-M',mp,*roots,*[lib/name for name in names]],d/'link.log',env);addr,link=C['replay'](roots,{name:arcs[name] for name in names},d,(),False);logs=C['execute'](b,d,image,addr,env,False);base=addr['watch_scalar'];pair=addr['watch_pair'];marker=addr['phase'];assert not base<=marker<base+9 and not pair<=marker<pair+13;log=d/'watch.log';L['run']([exe,d/'batch-v169.txt'],log,dict(env,WATCH202_S='%o'%base,WATCH202_P='%o'%pair,WATCH202_M='%o'%marker));s=log.read_text();assert 'P10RUN_STOP_V1 HALT' in s and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[k]) in s for i,k in enumerate(('__test_exit','fail_id')));seen=t['inspect'](log,addr,False) if fixture==202 else wide['inspect'](log,addr)
  # Bind all four accessor bodies to the exact measured H profile.
  matrix=Path('/home/theseus/tmp/gcc-o2-push-policy-v2003.g7Lz4Hkt/matrix-v2006') if n==2005 else (w/'wide-index-v2014/matrix-v2014' if opt=='O2' else w/'wide-index-v2013/matrix-v2013');h=matrix/('main-candidate-%d-%s-%s-gcc-pdp6-packed-%stransactions-v%d'%(bits,arch,opt,'wide-' if fixture==203 else '',fixture))/'oracle.s'
  def body(path,name):
   text=path.read_text();m=re.search(r'^'+name+r':\n(.*?)(?=^\w[\w$%]*:|\Z)',text,re.M|re.S);assert m,name
   labels={};return re.sub(r'%L\d+',lambda z:labels.setdefault(z[0],'%L'+str(len(labels))),m[1].strip())
  for name in ('put_s','get_s','put_p','get_p'):assert body(asm,name)==body(h,name),(cell,name)
  r.update(status='PASS',intervals=len(seen),requests=sum(map(len,seen)),groups=seen,source_sha256=sha(src),assembly_sha256=sha(asm),object_sha256=sha(obj),watch_sha256=sha(log),**link,**logs)
 except Exception as e:r['error']=repr(e)
 print(cell,r['status'],r.get('error',''),flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:done=list(pool.map(task,jobs))
report=dict(schema='gcc-mixed-packed-observer-v2018',observer=model,compilers={n:sha(cc) for n,cc in versions.items()},assembler_sha256=sha(das),rows=done,counts=dict(collections.Counter(r['status'] for r in done)),marked_intervals=sum(r.get('intervals',0) for r in done),requests=sum(r.get('requests',0) for r in done));(work/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],report['marked_intervals'],report['requests']);raise SystemExit(any(r['status']!='PASS' for r in done))
