#!/usr/bin/env python3
"""V1242 repeat slope, exact V1384 divmod bodies and observed 19/7 input."""
import collections, json, os, re, runpy, sys
from pathlib import Path
w=Path(sys.argv[1]);root=Path.home()/'git/pdp10-testkit';p=Path.home()/'tmp';sys.path.insert(0,str(root/'tools'));V=runpy.run_path(str(root/'tools/measure-gcc-pdp6-phase-h-v588.py'));C=runpy.run_path(str(root/'tools/test-gcc-pdp6-runtime-compat-v169.py'));sha=V['sha'];L=C['L'];O=C['O'];prefix=Path(os.environ['PDP10_PREFIX']);b=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';das=p/'gcc-phase-h-no-fold-v992.tzld4N/das-v992';control=p/'gcc-phase-h-v589.yIKLP0/run';env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(p))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
base=p/'gcc-div-allocation-v1309.BCiBxB/extra-v1320/results.jsonl';trial=w/'extra-v1380/results.jsonl';cell='residual-72-base-O2';r=[next(x for x in map(json.loads,f.open()) if x['domain']=='residual373' and x['cell']==cell) for f in (base,trial)];sources=[Path(x['assembly']) for x in r];assert all(sha(s)==x['new_sha256'] for s,x in zip(sources,r));fixture=Path(r[0]['source']);assert sha(fixture)==r[0]['source_sha256'];assert 'static volatile unsigned u = 19, v = 7;' in fixture.read_text();assert 'divmod(u,v) != 205' in fixture.read_text();names=('raw72/freestanding/libp10c-v2.a','raw72/libgcc.a');arcs={n:O['archive'](lib/n) for n in names};out=w/'path-v1386';out.mkdir();results={};all_maps=[]
for tag,src in zip(('1318','1378'),sources):
 body=src.read_text().split('\ndivmod:\n')[1].split('\n\t.globl\tshr\nshr:')[0].strip('\n');n=len(body.splitlines());assert n==(33 if tag=='1318' else 28),(tag,n);bodypath=out/('body-'+tag+'.s');bodypath.write_text(body+'\n',encoding='ascii');pad=0 if tag=='1318' else 5
 measures=[];images=[];maps=[]
 for count in (1,33,65):
  z=out/(tag+'-'+str(count));z.mkdir();f=z/'oracle.s';f.write_text('.text\n.global divmod\ndivmod:\n'+body+'\n'+'\t.word 0\n'*pad+'''\n.global main
main:
 setzm fail_id
loop_v1386:
 movei 1,023
 movei 2,7
 pushj 17,divmod
 caie 1,0315
 jrst fail_v1386
 sosle count_v1386
 jrst loop_v1386
 setz 1,
 popj 17,
fail_v1386:
 movei 1,1
 movem 1,fail_id
 popj 17,
.data
.global fail_id
fail_id: .long 0
count_v1386: .long '''+str(count)+'\n',encoding='ascii');obj=z/'oracle.dobj';L['run']([das,'-B','-C','-o',obj,f],z/'assemble.log',env);roots=[control/'crt.dobj',obj,control/'abort.dobj'];image=z/'guest.dxr';mp=z/'guest.map';L['run']([b/'dlink','--integer-abi=72','-b','1000','-o',image,'-M',mp,*roots,*[lib/name for name in names]],z/'link.log',env);addr,link=C['replay'](roots,arcs,z,(),False);logs=C['execute'](b,z,image,addr,env,False);plog=z/'aap-profile.log';L['run']([b/'pdp6-aap-batch-v1',z/'batch-v169.txt'],plog,dict(env,P10PERF_AAP_V3='1'));s=plog.read_text();stop=re.findall(r'^P10RUN_STOP_V1 HALT 000000 (\d+)$',s,re.M);assert len(stop)==1;perf=V['parse_profile'](s,int(stop[0]),[addr[t] for t in ('__test_exit','fail_id')]);assert all(t in s.splitlines() for t in (z/'aap.log').read_text().splitlines());images.append(list(O['words'](image)));maps.append(sha(mp));measures.append(dict(n=count,**perf,**link,logs=logs,profile_sha256=sha(plog),source_sha256=sha(f),object_sha256=sha(obj)));print(tag,count,perf['ticks'],perf['steps'],flush=True)
 assert len(set(maps))==1 and len({len(a) for a in images})==1;diff=[[i for i,(x,y) in enumerate(zip(images[0],z)) if x!=y] for z in images[1:]];assert len(diff[0])==1 and diff[0]==diff[1];i=diff[0][0];assert images[1][i]-images[0][i]==32 and images[2][i]-images[1][i]==32;all_maps+=maps;slopes=[(y['ticks']-x['ticks'])/32 for x,y in zip(measures,measures[1:])];steps=[(y['intervals']-x['intervals'])/32 for x,y in zip(measures,measures[1:])];results[tag]=dict(body_sha256=sha(bodypath),assembly_sha256=sha(src),body_words=n,padding=pad,measures=measures,ticks_per_call_plus_control=slopes,intervals_per_call_plus_control=steps,repeat_count_image_word=i)
assert len(set(all_maps))==1;assert all(a>b for a,b in zip(results['1318']['ticks_per_call_plus_control'],results['1378']['ticks_per_call_plus_control']));assert all(a-b==1 for a,b in zip(results['1318']['intervals_per_call_plus_control'],results['1378']['intervals_per_call_plus_control']));report=dict(schema='gcc-variable-pair-path-v1386',status='PASS',fixture_sha256=sha(fixture),inputs=[19,7],expected=205,model=V['MODEL'],variants=results,limitations=['Exact emitted divmod body with original operand pair and fixed function/caller placement; repeat slopes include common caller/control, not physical hardware timing. Not a claim over every operand. Diagnostic padding only.']);(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print({k:v['ticks_per_call_plus_control'] for k,v in results.items()})
