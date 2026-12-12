#!/usr/bin/env python3
"""Diagnostic only: restore cold-stream layout, never a compiler workaround."""
import collections, concurrent.futures, json, os, re, runpy, sys
from pathlib import Path
w=Path(sys.argv[1]); root=Path.home()/'git/pdp10-testkit'; p=Path.home()/'tmp'; sys.path.insert(0,str(root/'tools')); v=runpy.run_path(str(root/'tools/measure-gcc-pdp6-phase-h-v588.py')); t=runpy.run_path(str(root/'tools/test-gcc-pdp6-runtime-compat-v169.py')); sha=v['sha']; C=t;L=t['L'];O=t['O']; prefix=Path(os.environ['PDP10_PREFIX']);b=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';das=p/'gcc-phase-h-no-fold-v992.tzld4N/das-v992';base=p/'gcc-record-selector-v1231.d1rpIp/matrix-v1232';trial=w;control=p/'gcc-phase-h-v589.yIKLP0/run';env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(p))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
work=w/'layout-v1244';work.mkdir();old={x['cell']:x for x in json.loads((base/'report.json').read_text())['rows']};jobs=[];arcs={}
for n,mat,delta in ((1237,1238,29),):
 d=trial/('matrix-v%d'%mat); rows=json.loads((d/'report.json').read_text())['rows']
 for x in rows:
  if x['object_sha256']==old[x['cell']]['object_sha256']:continue
  raw='raw72/' if x['bits']==72 else ''; names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if x['arch']=='pdp6' else '')+raw+'libgcc.a')
  for name in names:
   if name not in arcs:arcs[name]=O['archive'](lib/name)
  jobs.append((n,d,x,delta,names))
assert len(jobs)==16
# Normalize exactly the body after the initial MOVE and before scratch restore.
# The padding is inserted after the unconditional exit jump, never on a path.
rx=lambda op:re.compile(r'(?m)^\t'+op+r' ([0-7]+),-017\n(?:(?!\tsub 017,\[1,,1\]).*\n)+(?=\tsub 017,\[1,,1\]\n\tpop 017,[0-7]+\n\tJRST\t%LBPD\d+\n%LBPN\d+:)')
def task(j):
 n,d,x,delta,names=j;cell=x['cell'];z=work/('%d-'%n+cell);z.mkdir();r=dict(version=n,cell=cell,status='FAIL')
 try:
  a=base/cell/'oracle.s';f=d/cell/'oracle.s';assert sha(a)==old[cell]['assembly_sha256'] and sha(f)==x['assembly_sha256'];s=a.read_text();q=f.read_text();aa=list(rx('lsh').finditer(s));bb=list(rx('rot').finditer(q));assert len(aa)==len(bb)==2,(len(aa),len(bb));assert rx('lsh').sub('STREAM\n',s)==rx('rot').sub('STREAM\n',q),'non-stream assembly differences';assert all(len(u.group().splitlines())-len(v.group().splitlines())==delta for u,v in zip(aa,bb))
  # Add zeros only after the unconditional branch, before the native label.
  pat=re.compile(r'(?m)^\trot [0-7]+,-017\n(?:(?!\tsub 017,\[1,,1\]).*\n)+\tsub 017,\[1,,1\]\n\tpop 017,[0-7]+\n\tJRST\t%LBPD\d+\n(?=%LBPN\d+:)');q,count=pat.subn(lambda m:m.group()+('\t.word 0\n'*delta),q);assert count==2
  src=z/'oracle.s';src.write_text(q,encoding='ascii');obj=z/'oracle.dobj';L['run']([das,'-B','-C','-o',obj,src],z/'assemble.log',env);roots=[control/'crt.dobj',obj,control/'abort.dobj'];image=z/'guest.dxr';mp=z/'guest.map';L['run']([b/'dlink','--integer-abi=%d'%x['bits'],'-b','1000','-o',image,'-M',mp,*roots,*[lib/name for name in names]],z/'link.log',env);addr,link=C['replay'](roots,{name:arcs[name] for name in names},z,(),False);assert sha(mp)==sha(base/cell/'guest.map'),'map not restored';orig=list(O['words'](base/cell/'guest.dxr'));new=list(O['words'](image));assert len(orig)==len(new);diff=[i for i,(u,vv) in enumerate(zip(orig,new)) if u!=vv];logs=C['execute'](b,z,image,addr,env,False);plog=z/'aap-profile.log';L['run']([b/'pdp6-aap-batch-v1',z/'batch-v169.txt'],plog,dict(env,P10PERF_AAP_V3='1'));s=plog.read_text();stop=re.findall(r'^P10RUN_STOP_V1 HALT 000000 (\d+)$',s,re.M);assert len(stop)==1;perf=v['parse_profile'](s,int(stop[0]),[addr[k] for k in ('__test_exit','fail_id')]);assert all(t in s.splitlines() for t in (z/'aap.log').read_text().splitlines());orig_row=old[cell];assert orig_row['steps']==x['steps']==perf['steps'];assert orig_row['memory_requests']==x['memory_requests']==perf['memory_requests'];assert {k:v[0] for k,v in orig_row['opcode'].items()}=={k:v[0] for k,v in x['opcode'].items()}=={k:v[0] for k,v in perf['opcode'].items()};assert not x['opcode'].get('241',[0])[0];r.update(executed_counts_identical=True,memory_requests_identical=True,baseline_object_sha256=orig_row['object_sha256'],candidate_object_sha256=x['object_sha256'],status='PASS',padding_words=delta*2,changed_image_words=len(diff),map_restored=True,ticks_reference=orig_row['ticks'],ticks_unpadded=x['ticks'],ticks_padded=perf['ticks'],stack_reference=orig_row['stack_peak'],stack_padded=perf['stack_peak'],steps_padded=perf['steps'],source_sha256=sha(src),profile_sha256=sha(plog),**link,**logs);r['timing_restored']=perf['ticks']==orig_row['ticks'] and perf['stack_peak']==orig_row['stack_peak'];assert perf['opcode'].get('241',[0])[0]==0 and r['timing_restored']
 except Exception as e:r['error']=repr(e)
 print(n,cell,r['status'],r.get('timing_restored'),r.get('error',''),flush=True);return r
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:done=list(pool.map(task,jobs))
report=dict(schema='gcc-bitstream-layout-diagnostic-v1244',rows=done,counts=dict(collections.Counter(r['status'] for r in done)),restored=sum(r.get('timing_restored',False) for r in done),diagnostic_only=True,baseline_sha256=sha(base/'report.json'),assembler_sha256=sha(das));(work/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],'restored',report['restored']);raise SystemExit(any(r['status']!='PASS' for r in done))
