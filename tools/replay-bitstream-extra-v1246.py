#!/usr/bin/env python3
"""Replay the eight changed G462 cells using V169 and the V1244 layout diagnostic."""
import collections, concurrent.futures, json, os, re, runpy, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';p=Path.home()/'tmp';sys.path.insert(0,str(root/'tools'));v=runpy.run_path(str(root/'tools/measure-gcc-pdp6-phase-h-v588.py'));C=runpy.run_path(str(root/'tools/test-gcc-pdp6-runtime-compat-v169.py'));sha=v['sha'];L=C['L'];O=C['O'];prefix=Path(os.environ['PDP10_PREFIX']);b=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';das=p/'gcc-phase-h-no-fold-v992.tzld4N/das-v992';control=p/'gcc-phase-h-v589.yIKLP0/run';env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(p))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
base=p/'gcc-record-selector-v1231.d1rpIp/extra-v1233/results.jsonl';trial=w/'extra-v1239/results.jsonl';a,brows=[{(x['domain'],x['cell']):x for x in map(json.loads,f.open())} for f in (base,trial)];assert len(a)==len(brows)==462 and set(a)==set(brows)
work=w/'extra-replay-v1246';work.mkdir();jobs=[];arcs={}
rx=lambda op:re.compile(r'(?m)^\t'+op+r' ([0-7]+),-017\n(?:(?!\tsub 017,\[1,,1\]).*\n)+(?=\tsub 017,\[1,,1\]\n\tpop 017,[0-7]+\n\tJRST\t%LBPD\d+\n%LBPN\d+:)')
pat=re.compile(r'(?m)^\trot [0-7]+,-017\n(?:(?!\tsub 017,\[1,,1\]).*\n)+\tsub 017,\[1,,1\]\n\tpop 017,[0-7]+\n\tJRST\t%LBPD\d+\n(?=%LBPN\d+:)')
for k,x in brows.items():
 if x['new_sha256']==a[k]['new_sha256']:continue
 assert k[0]=='residual373';_,bits,arch,opt=k[1].split('-');bits=int(bits);raw='raw72/' if bits==72 else '';names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
 for name in names:
  if name not in arcs:arcs[name]=O['archive'](lib/name)
 jobs.append((k,x,bits,arch,opt,names))
assert len(jobs)==8

def task(j):
 k,x,bits,arch,opt,names=j;cell=k[1];d=work/cell;d.mkdir();out=dict(cell=cell,status='FAIL',variants={})
 try:
  old,new=[Path(t[k]['assembly']) for t in (a,brows)];assert sha(old)==a[k]['new_sha256'] and sha(new)==x['new_sha256'];s,q=old.read_text(),new.read_text();aa,bb=list(rx('lsh').finditer(s)),list(rx('rot').finditer(q));assert len(aa)==len(bb)==2 and rx('lsh').sub('STREAM\n',s)==rx('rot').sub('STREAM\n',q);assert all(len(u.group().splitlines())-len(v.group().splitlines())==29 for u,v in zip(aa,bb));pad,n=pat.subn(lambda m:m.group()+'\t.word 0\n'*29,q);assert n==2
  for tag,src in [('1231',s),('1237',q),('diagnostic',pad)]:
   z=d/tag;z.mkdir();f=z/'oracle.s';f.write_text(src,encoding='ascii');obj=z/'oracle.dobj';L['run']([das,'-B','-C','-o',obj,f],z/'assemble.log',env);roots=[control/'crt.dobj',obj,control/'abort.dobj'];image=z/'guest.dxr';mp=z/'guest.map';L['run']([b/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',image,'-M',mp,*roots,*[lib/name for name in names]],z/'link.log',env);addr,link=C['replay'](roots,{name:arcs[name] for name in names},z,(),False);logs=C['execute'](b,z,image,addr,env,False);plog=z/'aap-profile.log';L['run']([b/'pdp6-aap-batch-v1',z/'batch-v169.txt'],plog,dict(env,P10PERF_AAP_V3='1'));txt=plog.read_text();stop=re.findall(r'^P10RUN_STOP_V1 HALT 000000 (\d+)$',txt,re.M);assert len(stop)==1;perf=v['parse_profile'](txt,int(stop[0]),[addr[t] for t in ('__test_exit','fail_id')]);assert all(t in txt.splitlines() for t in (z/'aap.log').read_text().splitlines());words=list(O['words'](image));out['variants'][tag]=dict(**perf,**link,logs=logs,profile_sha256=sha(plog),object_sha256=sha(obj),resident_words=(words[1]>>18)+(words[1]&0o777777))
  old,new,padded=[out['variants'][tag] for tag in ('1231','1237','diagnostic')];assert new['resident_words']==old['resident_words']-58 and padded['resident_words']==old['resident_words'];assert padded['map_sha256']==old['map_sha256'];assert old['steps']==new['steps']==padded['steps'];assert old['memory_requests']==new['memory_requests']==padded['memory_requests'];assert {k:v[0] for k,v in old['opcode'].items()}=={k:v[0] for k,v in new['opcode'].items()}=={k:v[0] for k,v in padded['opcode'].items()};assert new['opcode'].get('241',[0])[0]==old['opcode'].get('241',[0])[0] and new['opcode'].get('136',[0])[0]==old['opcode'].get('136',[0])[0];assert padded['ticks']==old['ticks'] and new['stack_peak']==padded['stack_peak']==old['stack_peak'];out.update(status='PASS',delta_words=-58,delta_ticks=new['ticks']-old['ticks'],timing_restored=True)
 except Exception as e:out['error']=repr(e)
 print(cell,out['status'],out.get('delta_ticks'),out.get('error',''),flush=True);return out
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:done=list(pool.map(task,jobs))
report=dict(schema='gcc-bitstream-extra-v1246',baseline=sha(base),candidate=sha(trial),rows=done,counts=dict(collections.Counter(r['status'] for r in done)));(work/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts']);raise SystemExit(any(r['status']!='PASS' for r in done))
