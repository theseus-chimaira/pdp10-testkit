#!/usr/bin/env python3
"""Replay exact H scalar access bodies with the existing V202 observer."""
import collections, concurrent.futures, json, os, re, runpy, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';p=Path.home()/'tmp';sys.path.insert(0,str(root/'tools'));t=runpy.run_path(str(root/'tools/test-gcc-pdp6-packed-transactions-v202.py'));C,O,sha,L=(t[k] for k in ('C','O','sha','L'));prefix=Path(os.environ['PDP10_PREFIX']);b=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';das=p/'gcc-phase-h-no-fold-v992.tzld4N/das-v992';control=p/'gcc-phase-h-v589.yIKLP0/run';env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(p))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
work=w/'native9-observer-v1757';work.mkdir();ob=w/'packed-observer-v1705/observer';exe=ob/'pdp6-aap-watch-v202';model=json.load(open(w/'packed-observer-v1705/report.json'))['observer'];assert sha(exe)==model['observer_sha256'] and sha(ob/'apr-batch-core-v1.c')==model['generated_cpu_sha256'] and sha(ob/'batch-watch-v202.c')==model['adapter_sha256'];assert all(sha(root.parent/k)==v for k,v in model['input_sha256'].items());arcs={};jobs=[];matrix={1718:w/'matrix-v1720',1749:w/'matrix-v1752'};mask=(1<<36)-1
for ver,m in matrix.items():
 rows={r['cell']:r for r in json.load(open(m/'report.json'))['rows']}
 for bits in (71,72):
  raw='raw72/' if bits==72 else '';names=(raw+'freestanding/libp10c-v2.a','pdp6/'+raw+'libgcc.a')
  for name in names:
   if name not in arcs:arcs[name]=O['archive'](lib/name)
  jobs.append((ver,bits,names,rows))
def body(s,name):
 m=re.search(r'^'+re.escape(name)+r':\n(.*?)(?=^\w[\w$%]*:|^\s*\.(?:globl|global|data|bss)\b|\Z)',s,re.M|re.S);assert m,name
 q=m[1].strip();assert q.endswith('popj 17,');return q

def task(j):
 ver,bits,names,rows=j;d=work/('%d-%d'%(ver,bits));d.mkdir();r=dict(version=ver,bits=bits,status='FAIL')
 try:
  code=['.text','.global main','.global fail_id','.global phase','.global watch_scalar','.global watch_pair'];hashes={};tabs=[]
  for test,fs in [('gcc-pdp6-scalar-domain-v172',('index_store_uc','index_load_uc','index_store_sc','index_load_sc')),('gcc-pdp6-scalar-store-v138',('q_index',))]:
   cell='main-candidate-%d-pdp6-O2-%s'%(bits,test);src=matrix[ver]/cell/'oracle.s';assert sha(src)==rows[cell]['assembly_sha256'];s=src.read_text();hashes[cell]=sha(src)
   tabs.append(re.search(r'^%LN9S1622:\n((?:\s*\.long [0-7]+\n){4})',s,re.M)[0].strip())
   for fn in fs:code += [fn+':',body(s,fn)]
  assert tabs[0]==tabs[1];code+=['main:'];expected=[];i=0
  for sym,put,get in [('array_uc','index_store_uc','index_load_uc'),('array_sc','index_store_sc','index_load_sc'),('bytes','q_index',None)]:
   for idx in range(8):
    addr=sym+'+%d'%(idx//4);old=0o123456701234;val=0o777 if idx%2 else 0o123;shift=27-9*(idx%4);new=(old&~(0o777<<shift))|(val<<shift);i+=1
    code+=[' movei 3,%o'%i,' movem 3,fail_id',' move 3,[.long 0%012o]'%old,' movem 3,'+addr]
    code+=[' movei 1,%o'%(val if put=='q_index' else idx),' movei 2,%o'%(idx if put=='q_index' else val),' movei 3,1',' movem 3,phase',' pushj 17,'+put,' setzm phase',' move 3,[.long 0%012o]'%new,' came 3,'+addr,' jrst fail_v1757'];expected.append((sym,idx//4,'store'))
    if get:
     i+=1;ret=val if sym!='array_sc' or val<256 else (val-512)&mask
     code+=[' movei 3,%o'%i,' movem 3,fail_id',' movei 1,%o'%idx,' movei 3,1',' movem 3,phase',' pushj 17,'+get,' setzm phase',' came 1,[.long 0%012o]'%ret,' jrst fail_v1757'];expected.append((sym,idx//4,'load'))
  code+=[' setzm fail_id',' setz 1,',' popj 17,','fail_v1757:',' movei 1,1',' popj 17,','.data',tabs[0],'.bss','fail_id:','.block 1','phase:','.block 1','watch_scalar:','array_uc:','.block 2','bytes:','.block 7','watch_pair:','array_sc:','.block 13'];asm=d/'oracle.s';asm.write_text('\n'.join(code)+'\n',encoding='ascii');obj=d/'oracle.dobj';L['run']([das,'-B','-C','-o',obj,asm],d/'assemble.log',env);roots=[control/'crt.dobj',obj,control/'abort.dobj'];image=d/'guest.dxr';mp=d/'guest.map';L['run']([b/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',image,'-M',mp,*roots,*[lib/name for name in names]],d/'link.log',env);addr,link=C['replay'](roots,{name:arcs[name] for name in names},d,(),False);logs=C['execute'](b,d,image,addr,env,False);trace=d/'watch.log';L['run']([exe,d/'batch-v169.txt'],trace,dict(env,WATCH202_S='%o'%addr['watch_scalar'],WATCH202_P='%o'%addr['watch_pair'],WATCH202_M='%o'%addr['phase']));s=trace.read_text();assert 'P10RUN_STOP_V1 HALT' in s and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[k]) in s for i,k in enumerate(('__test_exit','fail_id')));groups=[];current=None
  for a,rd,wr in re.findall(r'^WATCH202 ([0-7]{6}) ([01]) ([01])$',s,re.M):
   a=int(a,8);rd=int(rd);wr=int(wr)
   if a==addr['phase']:
    assert wr
    if current is None:current=[]
    else:groups.append(current);current=None
   elif current is not None:current.append((a,rd,wr))
  assert current is None and len(groups)==len(expected)==40;syms={'array_uc':addr['watch_scalar'],'bytes':addr['watch_scalar']+2,'array_sc':addr['watch_pair']}
  for g,(sym,off,kind) in zip(groups,expected):
   a=syms[sym]+off;assert g==([(a,1,1)] if kind=='store' else [(a,1,0)]),(g,sym,off,kind)
  r.update(status='PASS',intervals=len(groups),requests=sum(map(len,groups)),groups=groups,source_assembly_sha256=hashes,assembly_sha256=sha(asm),object_sha256=sha(obj),watch_sha256=sha(trace),**link,**logs)
 except Exception as e:r['error']=repr(e)
 print(ver,bits,r['status'],r.get('error',''),flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:done=list(pool.map(task,jobs))
report=dict(schema='gcc-native9-observer-v1757',observer=model,assembler_sha256=sha(das),matrix_sha256={v:sha(m/'report.json') for v,m in matrix.items()},rows=done,counts=dict(collections.Counter(r['status'] for r in done)),marked_intervals=sum(r.get('intervals',0) for r in done),requests=sum(r.get('requests',0) for r in done));(work/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],report['marked_intervals'],report['requests']);raise SystemExit(any(r['status']!='PASS' for r in done))
