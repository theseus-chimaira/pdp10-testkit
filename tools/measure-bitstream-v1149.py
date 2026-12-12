#!/usr/bin/env python3
"""Use V689 repeat-count timing on the actual V1147 printer sequences."""
import collections, concurrent.futures, json, os, re, runpy, sys
from pathlib import Path
w=Path(sys.argv[1]); root=Path.home()/'git/pdp10-testkit'; sys.path.insert(0,str(root/'tools')); t=runpy.run_path(str(root/'tools/test-gcc-pdp6-signed-storehi-exec-v681.py')); v=runpy.run_path(str(root/'tools/measure-gcc-pdp6-phase-h-v588.py')); sha=t['sha']; C,L=t['C'],t['L']; O=C['O']; data=t['DATA']; b=Path(os.environ['PDP10_PREFIX'])/'bin'; das=Path.home()/'tmp/gcc-phase-h-no-fold-v992.tzld4N/das-v992'; env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3'):env.pop(k,None)
work=w/'timing-v1149';work.mkdir();crt=work/'crt.dobj'; L['run']([das,'-c','-o',crt,root/'support/crt0-upstream-v1.s'],work/'crt.log',env)
versions=(1134,1142,1143); reports={n:json.loads((w/('printer-v%d.json'%n)).read_text()) for n in versions}; cases=((18,0),(18,18),(16,2),(16,20),(1,0),(1,1),(1,20),(1,21),(1,35));jobs=[]
for bits in (71,72):
 for index in (42,48,68,70):
  c=reports[1134]['rows'][index]; assert c['code']==80 and c['vol'] and c['a']==1
  vc=dict(c,shape='reg',p=4) if c['shape']=='constant' else c; vv=list(t['vectors'](vc));assert len(vv)==36
  for start in (0,35):
   if c['shape']=='constant' and start!=c['start']:continue
   vec=vv[2*9+cases.index((1,start))];jobs.append((bits,index,c,start,vec))
def task(j):
 bits,index,c,start,vec=j;name='%d-%s-p%d'%(bits,c['shape'],start);d=work/name;d.mkdir();out=dict(cell=name,bits=bits,shape=c['shape'],start=start,status='FAIL',variants={})
 try:
  for n in versions:
   f=w/('printer-v%d'%n)/('pdp6-%d'%bits)/('seq-%03d.s'%index); entry=next(x for q in reports[n]['profiles'] if q['profile']=='pdp6-%d'%bits for x in q['results'] if x['index']==index);assert sha(f)==entry['sequence_sha256'];seq=f.read_text()
   if c['shape']=='constant':assert 'bitdata' in seq;seq=seq.replace('bitdata','0%o'%data)
   seq='repeat_v1149:\n'+seq+'\n sosle repeat_count_v1149\n jrst repeat_v1149\n';base=t['harness'](seq,[vec],False);marker=' movem 0,0%o\n'%(data+3);assert base.count(marker)==1; measures=[];images=[];maps=[]
   for count in (1,33,65):
    z=d/('%d-%d'%(n,count));z.mkdir();src=z/'oracle.s';src.write_text(base.replace(marker,marker+' movei 0,%o\n movem 0,repeat_count_v1149\n'%count)+'repeat_count_v1149: .block 1\n',encoding='ascii');obj=z/'oracle.dobj';L['run']([das,'-c','-o',obj,src],z/'assemble.log',env);roots=[crt,obj];image=z/'guest.dxr';mp=z/'guest.map';L['run']([b/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',image,'-M',mp,*roots],z/'link.log',env);addr,link=C['replay'](roots,{},z,(),False);logs=C['execute'](b,z,image,addr,env,False);plog=z/'aap-profile.log';L['run']([b/'pdp6-aap-batch-v1',z/'batch-v169.txt'],plog,dict(env,P10PERF_AAP_V3='1'));s=plog.read_text();stop=re.findall(r'^P10RUN_STOP_V1 HALT 000000 (\d+)$',s,re.M);assert len(stop)==1;perf=v['parse_profile'](s,int(stop[0]),[addr[x] for x in ('__test_exit','fail_id')]);assert all(x in s.splitlines() for x in (z/'aap.log').read_text().splitlines());op=perf['opcode'];assert op.get('137',[0])[0]==count*(1 if n==1143 else 16);assert op.get('136',[0])[0]==count*(15 if n==1143 else 0);assert op.get('241',[0])[0]==count*(0 if n==1134 else 16);assert op.get('133',[0])[0]==count*(0 if n==1143 else 15);words=list(O['words'](image));images.append(words);maps.append(sha(mp));measures.append(dict(n=count,**perf,**link,logs=logs,profile_sha256=sha(plog),source_sha256=sha(src),object_sha256=sha(obj),resident_words=(words[1]>>18)+(words[1]&0o777777)))
   assert len(set(maps))==1 and len({len(a) for a in images})==1;diff=[[i for i,(x,y) in enumerate(zip(images[0],z)) if x!=y] for z in images[1:]];assert len(diff[0])==1 and diff[0]==diff[1];i=diff[0][0];assert images[1][i]-images[0][i]==32 and images[2][i]-images[1][i]==32
   slopes=[(y['ticks']-x['ticks'])/32 for x,y in zip(measures,measures[1:])];steps=[(y['intervals']-x['intervals'])/32 for x,y in zip(measures,measures[1:])];out['variants'][str(n)]=dict(length=entry['length'],sequence_sha256=sha(f),measures=measures,ticks_per_store_plus_control=slopes,intervals_per_store_plus_control=steps,repeat_count_image_word=i)
  out['status']='PASS'
 except Exception as e:out['error']=repr(e)
 print(name,out['status'],{k:v['ticks_per_store_plus_control'] for k,v in out['variants'].items()},out.get('error',''),flush=True);return out
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:done=list(pool.map(task,jobs))
report=dict(schema='gcc-bitstream-timing-v1149',printer_reports={n:sha(w/('printer-v%d.json'%n)) for n in versions},oracle_sha256=sha(root/'tools/test-gcc-pdp6-signed-storehi-exec-v681.py'),assembler_sha256=sha(das),model=v['MODEL'],rows=done,counts=dict(collections.Counter(r['status'] for r in done)),limitations=['Repeat slopes include common loop control. Intra-variant images differ in one repeat count word. Across variants code placement can differ. These are AAP model ticks, not physical wall time.','Only S=1 positions 0 and 35 and three selected pointer forms; both native ABIs. Native bypass timing is outside this focused test.']);(work/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('RESULT',report['counts'],flush=True);raise SystemExit(any(r['status']!='PASS' for r in done))
