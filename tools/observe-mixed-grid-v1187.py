#!/usr/bin/env python3
"""Rebind the existing V194 value fixture and V202 physical access observer."""
import collections, concurrent.futures, hashlib, json, os, re, runpy, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';p=Path.home()/'tmp';sys.path.insert(0,str(root/'tools'));t=runpy.run_path(str(root/'tools/test-gcc-pdp6-packed-transactions-v202.py'));C,O,sha,L=(t[k] for k in ('C','O','sha','L'));prefix=Path(os.environ['PDP10_PREFIX']);b=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';das=p/'gcc-phase-h-no-fold-v992.tzld4N/das-v992';control=p/'gcc-phase-h-v589.yIKLP0/run';env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(p))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
work=w/'grid-observer-v1187';work.mkdir();ob=work/'observer';ob.mkdir();exe,model=t['observer'](ob);orig=json.loads((root/'manifests/PDP6-GCC-PACKED-TRANSACTIONS-20261206-V202A.json').read_text())['observer'];assert all(model[k]==orig[k] for k in ('input_sha256','generated_cpu_sha256','adapter_sha256','model_id'));versions={1163:p/'gcc-crossword-shift-v1159.G4Sv3i/compiler-v1163/cc1',1183:w/'compiler-v1183/cc1'};src=w/'gcc-pdp6-mixed-grid-observer-v1186.c';arcs={};jobs=[]
for n in versions:
 for bits in (71,72):
  for arch in ('base','pdp6'):
   raw='raw72/' if bits==72 else '';names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
   for name in names:
    if name not in arcs:arcs[name]=O['archive'](lib/name)
   for opt in ('O1','O2','Os'):jobs.append((n,bits,arch,opt,names))
def task(j):
 n,bits,arch,opt,names=j;cell='%d-%d-%s-%s'%(n,bits,arch,opt);d=work/cell;d.mkdir();r=dict(version=n,bits=bits,arch=arch,opt=opt,status='FAIL')
 try:
  asm=d/'oracle.s';obj=d/'oracle.dobj';L['run']([b/'pdp10-dec-none-gcc','-B'+str(versions[n].parent)+'/', '-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I',root/'support/gcc','-I',root/'support/common','-S',src,'-o',asm],d/'compile.log',env);L['run']([das,'-B','-C','-o',obj,asm],d/'assemble.log',env);roots=[control/'crt.dobj',obj,control/'abort.dobj'];image=d/'guest.dxr';mp=d/'guest.map';L['run']([b/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',image,'-M',mp,*roots,*[lib/name for name in names]],d/'link.log',env);addr,link=C['replay'](roots,{name:arcs[name] for name in names},d,(),False);logs=C['execute'](b,d,image,addr,env,False);base=addr['g'];marker=addr['phase_v1186'];assert not base<=marker<base+16;log=d/'watch.log';L['run']([exe,d/'batch-v169.txt'],log,dict(env,WATCH202_S='%o'%base,WATCH202_P='%o'%(base+8),WATCH202_M='%o'%marker));s=log.read_text();assert 'P10RUN_STOP_V1 HALT' in s and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[k]) in s for i,k in enumerate(('__test_exit','fail_id')));seen=[];current=None
  for a,rd,wr in re.findall(r'^WATCH202 ([0-7]{6}) ([01]) ([01])$',s,re.M):
   a=int(a,8);rd=int(rd);wr=int(wr)
   if a==marker and wr:
    if current is None:current=[]
    else:seen.append(current);current=None
   elif current is not None and base<=a<base+16:current.append((a-base,rd,wr))
  assert current is None and len(seen)==112, (len(seen),current)
  expected=[]
  for k in range(14):
   for i in range(2):
    for j in range(4):
     bit=288*i+36+54*j+32;first=bit//36;last=(bit+17)//36;expected.append([q for a in range(first,last+1) for q in ((a,1,0),(a,0,1))])
  assert seen==expected,[(i,a,z) for i,(a,z) in enumerate(zip(seen,expected)) if a!=z][:3];r.update(status='PASS',intervals=len(seen),requests=sum(map(len,seen)),groups=seen,source_sha256=sha(src),assembly_sha256=sha(asm),object_sha256=sha(obj),watch_sha256=sha(log),**link,**logs)
 except Exception as e:r['error']=repr(e)
 print(cell,r['status'],r.get('error',''),flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:done=list(pool.map(task,jobs))
report=dict(schema='gcc-mixed-grid-observer-v1187',observer=model,compilers={n:sha(cc) for n,cc in versions.items()},source_sha256=sha(src),assembler_sha256=sha(das),rows=done,counts=dict(collections.Counter(r['status'] for r in done)),marked_intervals=sum(r.get('intervals',0) for r in done),requests=sum(r.get('requests',0) for r in done));(work/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],report['marked_intervals'],report['requests']);raise SystemExit(any(r['status']!='PASS' for r in done))
