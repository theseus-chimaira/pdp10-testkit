#!/usr/bin/env python3
"""Rebind the existing V194 value fixture and V202 physical access observer."""
import collections, concurrent.futures, hashlib, json, os, re, runpy, subprocess, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';p=Path.home()/'tmp';sys.path.insert(0,str(root/'tools'));t=runpy.run_path(str(root/'tools/test-gcc-pdp6-packed-transactions-v202.py'));C,O,sha,L=(t[k] for k in ('C','O','sha','L'));prefix=Path(os.environ['PDP10_PREFIX']);b=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';das=p/'gcc-phase-h-no-fold-v992.tzld4N/das-v992';control=p/'gcc-phase-h-v589.yIKLP0/run';env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(p))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
work=w/'crossword-observer-v1540';work.mkdir();ob=work/'observer';ob.mkdir();exe,model=t['observer'](ob);orig=json.loads((root/'manifests/PDP6-GCC-PACKED-TRANSACTIONS-20261206-V202A.json').read_text())['observer'];assert all(model[k]==orig[k] for k in ('input_sha256','generated_cpu_sha256','adapter_sha256','model_id'));versions={1516:Path('/home/theseus/tmp/gcc-kcc-gaps-v1503.pbOLn7rI/compiler-v1516/cc1'),1535:w/'compiler-v1535/cc1'};src=w/'gcc-pdp6-crossword-observer-v1540.c';arcs={};jobs=[]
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
  asm=d/'oracle.s';obj=d/'oracle.dobj';L['run']([b/'pdp10-dec-none-gcc','-B'+str(versions[n].parent)+'/', '-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I',root/'support/gcc','-I',root/'support/common','-S',src,'-o',asm],d/'compile.log',env);L['run']([das,'-B','-C','-o',obj,asm],d/'assemble.log',env);roots=[control/'crt.dobj',obj,control/'abort.dobj'];image=d/'guest.dxr';mp=d/'guest.map';L['run']([b/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',image,'-M',mp,*roots,*[lib/name for name in names]],d/'link.log',env);addr,link=C['replay'](roots,{name:arcs[name] for name in names},d,(),False);logs=C['execute'](b,d,image,addr,env,False);base=addr['watch_scalar'];marker=addr['phase_v1540'];assert not base<=marker<base+4;log=d/'watch.log';L['run']([exe,d/'batch-v169.txt'],log,dict(env,WATCH202_S='%o'%base,WATCH202_P='%o'%base,WATCH202_M='%o'%marker));s=log.read_text();assert 'P10RUN_STOP_V1 HALT' in s and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[k]) in s for i,k in enumerate(('__test_exit','fail_id')));seen=[];current=None
  for a,rd,wr in re.findall(r'^WATCH202 ([0-7]{6}) ([01]) ([01])$',s,re.M):
   a=int(a,8);rd=int(rd);wr=int(wr)
   if a==marker and wr:
    if current is None:current=[]
    else:seen.append(current);current=None
   elif current is not None and base<=a<base+4:current.append((a-base,rd,wr))
  assert current is None and len(seen)==216,(len(seen),current)
  expected=[]
  for v in range(9):
   for width in (9,18,27):
    for origin in range(4):
     bit=width+origin*9;first=bit//36;last=(bit+35)//36
     physical=[q for a in range(first,last+1) for q in (((a,1,0),(a,0,1)) if first!=last else ((a,0,1),))]
     expected.extend([None if opt=='Os' else physical,physical])
  assert all(z is None or a==z for a,z in zip(seen,expected)),[(i,a,z) for i,(a,z) in enumerate(zip(seen,expected)) if z is not None and a!=z][:3]
  # Bind actual noinline accessor bodies to the H corpus, ignoring only
  # generated local label names. All other assembly spelling is exact.
  matrix=Path('/home/theseus/tmp/gcc-kcc-gaps-v1503.pbOLn7rI/matrix-v1519') if n==1516 else w/'focused-v1536'
  h=matrix/('main-candidate-%d-%s-%s-gcc-pdp6-ac0-crossword-v186'%(bits,arch,opt))/'oracle.s'
  def body(path,name):
   text=path.read_text();m=re.search(r'^'+name+r':\n(.*?)(?=^\w[\w$%]*:|\Z)',text,re.M|re.S);assert m,name
   q=m[1].strip();labels={}
   return re.sub(r'%L\d+',lambda z:labels.setdefault(z[0],'%L'+str(len(labels))),q)
  for i in (1,2,3):
   for name in ('write_%d'%i,'vwrite_%d'%i):
    assert body(asm,name)==body(h,name),(cell,name,body(asm,name),body(h,name))
  r.update(status='PASS',intervals=len(seen),requests=sum(map(len,seen)),groups=seen,source_sha256=sha(src),assembly_sha256=sha(asm),object_sha256=sha(obj),watch_sha256=sha(log),**link,**logs)
 except Exception as e:r['error']=repr(e)
 print(cell,r['status'],r.get('error',''),flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:done=list(pool.map(task,jobs))
groups={(r['bits'],r['arch'],r['opt'],r['version']):r for r in done}
for bits,arch,opt in [(b,a,o) for b in (71,72) for a in ('base','pdp6') for o in ('O1','O2','Os')]:
 a=groups[bits,arch,opt,1516];b=groups[bits,arch,opt,1535]
 if a['status']=='PASS' and b['status']=='PASS':assert a['groups']==b['groups'],(bits,arch,opt)
report=dict(schema='gcc-mixed-crossword-observer-v1540',observer=model,compilers={n:sha(cc) for n,cc in versions.items()},source_sha256=sha(src),assembler_sha256=sha(das),rows=done,counts=dict(collections.Counter(r['status'] for r in done)),marked_intervals=sum(r.get('intervals',0) for r in done),requests=sum(r.get('requests',0) for r in done));(work/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],report['marked_intervals'],report['requests']);raise SystemExit(any(r['status']!='PASS' for r in done))
