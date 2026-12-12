#!/usr/bin/env python3
"""Rebind V60B physical-word oracle to the existing V202 access observer.

Only caller storage and markers change. Match all setter bodies against
H1024 and compare exact ordered object-word requests across versions.
"""
import collections, concurrent.futures, itertools, json, os, re, runpy, sys
from pathlib import Path
w=Path(sys.argv[1]); prior=Path(sys.argv[2]);root=Path.home()/'git/pdp10-testkit';prefix=Path(os.environ['PDP10_PREFIX']);b=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';p=Path.home()/'tmp';sys.path.insert(0,str(root/'tools'));t=runpy.run_path(str(root/'tools/test-gcc-pdp6-packed-transactions-v202.py'));C,O,sha,L=(t[k] for k in ('C','O','sha','L'));das=p/'gcc-phase-h-no-fold-v992.tzld4N/das-v992';crt=p/'gcc-phase-h-v589.yIKLP0/run';env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(p))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
work=w/'observe-v1467';work.mkdir();exe=prior/'grid-observer-v1439/observer/pdp6-aap-watch-v202';assert sha(exe)=='5f2bfcedab8b77fdf9f66fcf83a202ec86d26fe01f7470a558a884fb96810fa4'
original=root/'tests/semantic/regression/gcc-wide-bitfield-words-v60b.c';s=original.read_text();s=s.replace('volatile unsigned int fail_id;','volatile unsigned int fail_id, phase;');s=s.replace('static int NAME##_run(', 'NAME NAME##_obj; '+chr(92)+'\nstatic int NAME##_run(');s=s.replace('    NAME obj;', '    NAME *obj = &NAME##_obj;').replace('obj.w[','obj->w[').replace('sizeof(obj)!=8','sizeof(*obj)!=8').replace('NAME##_get(&obj)','NAME##_get(obj)').replace('        NAME##_set(&obj,input.MEMBER);','        phase=1; NAME##_set(obj,input.MEMBER); phase=0;');assert 'phase=1; NAME##_set' in s;src=work/'gcc-wide-bitfield-watch-v1467.c';src.write_text(s,encoding='ascii')
shapes=[(name,body.count('PAIR(')) for name,body in re.findall(r'static const struct vector (\w+)_vectors\[\] = \{(.*?)\};',s,re.S)];assert len(shapes)==20;order=[name for name,n in shapes for _ in range(n)];versions={1454:prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1',1463:w/'compiler-v1463/cc1'};arcs={}
for bits,arch in itertools.product((71,72),('base','pdp6')):
 raw='raw72/' if bits==72 else ''
 for name in (raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'):
  if name not in arcs:arcs[name]=O['archive'](lib/name)
def body(text,name):
 m=re.search(r'^'+re.escape(name)+r':\n(.*?)(?=^[A-Za-z_$][\w$%]*:|^\s*\.(?:data|bss|text|globl)\b|\Z)',text,re.M|re.S);assert m,name
 labels={};return re.sub(r'%L\d+',lambda x:labels.setdefault(x[0],str(len(labels))),m[1].strip())
def task(job):
 ver,bits,arch=job;d=work/('%d-%d-%s'%job);d.mkdir();asm=d/'oracle.s';obj=d/'oracle.dobj';driver=b/'pdp10-dec-none-gcc';stage=['-B'+str(versions[ver].parent)+'/'];assert Path(__import__('subprocess').check_output([driver,*stage,'-print-prog-name=cc1'],text=True,env=env).strip()).resolve()==versions[ver].resolve();L['run']([driver,*stage,'-march='+arch,'-mlong-long-%dbit'%bits,'-Os','-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I',root/'support/gcc','-I',root/'support/common','-S',src,'-o',asm],d/'compile.log',env)
 ref=(prior/'matrix-v1444' if ver==1454 else w/'matrix-v1464')/('main-candidate-%d-%s-Os-gcc-wide-bitfield-words-v60b'% (bits,arch))/'oracle.s';a=asm.read_text();r=ref.read_text();mismatch=[name for name,n in shapes if body(a,name+'_set')!=body(r,name+'_set')];assert not mismatch,mismatch
 L['run']([das,'-B','-C','-o',obj,asm],d/'assemble.log',env);raw='raw72/' if bits==72 else '';names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a');roots=[crt/'crt.dobj',obj,crt/'abort.dobj'];image=d/'guest.dxr';mp=d/'guest.map';L['run']([b/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',image,'-M',mp,*roots,*[lib/n for n in names]],d/'link.log',env);addr,link=C['replay'](roots,{n:arcs[n] for n in names},d,(),False);logs=C['execute'](b,d,image,addr,env,False)
 targets={name:addr[name+'_obj'] for name,n in shapes};assert len(set(targets.values()))==20;words={v+i:(k,i) for k,v in targets.items() for i in (0,1)};assert len(words)==40;todo=set(targets);groups=[None]*len(order);watchlogs=[]
 while todo:
  start=min(targets[n] for n in todo);first={n for n in todo if start<=targets[n] and targets[n]+1<start+9};assert first;todo-=first;start2=min((targets[n] for n in todo),default=0o777700);second={n for n in todo if start2<=targets[n] and targets[n]+1<start2+13};todo-=second;selected=first|second;log=d/('watch-%02d.log'%len(watchlogs));L['run']([exe,d/'batch-v169.txt'],log,dict(env,WATCH202_S='%o'%start,WATCH202_P='%o'%start2,WATCH202_M='%o'%addr['phase']));text=log.read_text();assert 'P10RUN_STOP_V1 HALT' in text and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[k]) in text for i,k in enumerate(('__test_exit','fail_id')));seen=[];current=None
  for a,rd,wr in re.findall(r'^WATCH202 ([0-7]{6}) ([01]) ([01])$',text,re.M):
   a=int(a,8);rd=int(rd);wr=int(wr)
   if a==addr['phase']:
    assert wr
    if current is None:current=[]
    else:seen.append(current);current=None
   elif current is not None and a in words and words[a][0] in selected:current.append((*words[a],rd,wr))
  assert current is None and len(seen)==len(order),(job,len(seen),len(order));
  for i,(name,events) in enumerate(zip(order,seen)):
   assert all(x[0]==name for x in events),(job,name,events)
   if name in selected:
    assert events and groups[i] is None;groups[i]=events
   else:assert not events
  watchlogs.append(dict(path=str(log),sha256=sha(log),shapes=sorted(selected)))
 assert all(groups);out=dict(version=ver,bits=bits,arch=arch,status='PASS',exact_setter_bodies=20,intervals=len(groups),requests=sum(map(len,groups)),groups=groups,watchlogs=watchlogs,assembly_sha256=sha(asm),object_sha256=sha(obj),**link,**logs);print(job,out['intervals'],out['requests'],flush=True);return out
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(task,itertools.product(versions,(71,72),('base','pdp6'))))
base={(r['bits'],r['arch']):r for r in rows if r['version']==1454};assert all(r['groups']==base[r['bits'],r['arch']]['groups'] for r in rows if r['version']==1463);report=dict(schema='gcc-wide-insert-observer-v1467',original_sha256=sha(original),fixture_sha256=sha(src),observer_sha256=sha(exe),compilers={v:sha(cc) for v,cc in versions.items()},rows=rows,counts={'PASS':len(rows)},intervals=sum(r['intervals'] for r in rows),requests=sum(r['requests'] for r in rows),exact_setter_bodies=sum(r['exact_setter_bodies'] for r in rows));(work/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],report['intervals'],report['requests'],report['exact_setter_bodies'])
