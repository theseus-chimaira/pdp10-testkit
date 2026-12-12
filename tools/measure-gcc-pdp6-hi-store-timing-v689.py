#!/usr/bin/env python3
"""Measure repeated actual HI store printer sequences using existing V681 oracles.

The 1/33/65 runs differ by a single immediate count word. The slope
measures store plus identical outer-loop control; it is not a calibrated
physical time or an instruction-local pulse measurement.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib,json,os,re,runpy,subprocess,sys
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);p.add_argument('--work',type=Path,required=True);a=p.parse_args();root=a.root.resolve();w=a.work.resolve();sys.path.insert(0,str(root/'tools'))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
T=runpy.run_path(str(root/'tools/test-gcc-pdp6-signed-storehi-exec-v681.py'));V=runpy.run_path(str(root/'tools/measure-gcc-pdp6-phase-h-v588.py'));C,L=T['C'],T['L'];O=C['O'];DATA=T['DATA'];prefix=Path(os.environ['PDP10_PREFIX']);b=prefix/'bin';lib='lib/gcc-lib/pdp10-dec-none/3.2/cc1';versions={'old':'89f70b6eaf6f7a97ac21f9dcfdbd9fe0d8df2cc984d4514941ef69037e7033ac','new':'41c553ff56721501c63c4abdbe794a79780fdf4c05730b2948d644e11f0b610e'};assert sha(w/'prefix-v677'/lib)==versions['old'] and sha(prefix/lib)==versions['new'];parent=root/'manifests/PDP6-GCC-PHASE-H-HI-DISPATCH-20261209-V688.json';assert sha(parent)=='d64074318115259dd48d656644b5b3233749925768a0e4b1e334379b5dc9ea67';m=json.loads(parent.read_text());assert all(sha(prefix/n)==h for n,h in m['installed_files'].items());reports={tag:json.loads((w/(tag+'-printer.json')).read_text()) for tag in versions};assert all(r['cc1_sha256']==versions[tag] and r['cases']==720 and not r['errors'] and not r['deviations'] for tag,r in reports.items());assert reports['old']['rows']==reports['new']['rows']
env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
for k in ('P10PERF_AAP_V1','P10PERF_AAP_V2','P10PERF_AAP_V3','P10_AAP_INTERLEAVE_V1','SIMH_PDP6','DAS_SCRATCH'):env.pop(k,None)
work=w/'timing-v689';work.mkdir();crt=root/'support/crt0-upstream-v1.s';L['run']([b/'das','-c','-o',work/'crt.dobj',crt],work/'crt.log',env)
# The identical base and pdp6 strict printer sequences need only one
# dynamic measurement per ABI. Retain the identity witness for each.
rows=reports['old']['rows'];idxs=(138,144,164,165,166);cases=((18,0),(18,18),(16,2),(16,20),(1,0),(1,1),(1,20),(1,21),(1,35));jobs=[];identities=[]
for bits in (71,72):
 for index in idxs:
  c=rows[index];assert c['code']==80 and c['vol'] and c['a']==1
  sources={}
  for tag,r in reports.items():
   profile='pdp6-%d'%bits;entries={q['profile']:{v['index']:v for v in q['results']} for q in r['profiles']};f=w/(tag+'-printer')/profile/('seq-%03d.s'%index);g=w/(tag+'-printer')/('base-%d'%bits)/f.name;assert sha(f)==entries[profile][index]['sequence_sha256'] and sha(g)==entries['base-%d'%bits][index]['sequence_sha256']==sha(f);sources[tag]=(f,entries[profile][index]['length']);identities.append(dict(version=tag,bits=bits,index=index,sha256=sha(f)))
  vc=dict(c,shape='reg',p=4) if c['shape']=='constant' else c
  vectors=list(T['vectors'](vc));assert len(vectors)==36
  # Two complementary dirty source/data vectors for register stores;
  # one alternating vector for the memory-held and constant pointers.
  for vi,(size,start) in enumerate(cases):
   if c['shape']=='constant' and (size,start)!=(c['size'],c['start']):continue
   for pattern in ((2,3) if c['shape']=='reg' else (2,)):
    vec=vectors[pattern*9+vi];jobs.append((bits,index,c,size,start,pattern,vec,sources))

def task(job):
 bits,index,c,size,start,pattern,vec,sources=job;name='%d-%s-s%d-p%d-v%d'%(bits,c['shape'],size,start,pattern);d=work/name;d.mkdir();out={}
 for tag,(f,length) in sources.items():
  seq=f.read_text()
  if c['shape']=='constant':
   # Resolve the printer's fixed data symbol to the oracle's existing
   # absolute DATA location, without changing its instruction form.
   assert 'bitdata' in seq;seq=seq.replace('bitdata','0%o'%DATA)
  seq='repeat_v689:\n'+seq+'\n sosle repeat_count_v689\n jrst repeat_v689\n';base=T['harness'](seq,[vec],False);marker=' movem 0,0%o\n'%(DATA+3);assert base.count(marker)==1
  measures=[];images=[];maps=[]
  for n in (1,33,65):
   z=d/(tag+'-%d'%n);z.mkdir();src=z/'oracle.s';src.write_text(base.replace(marker,marker+' movei 0,%o\n movem 0,repeat_count_v689\n'%n)+'repeat_count_v689: .block 1\n',encoding='ascii');obj=z/'oracle.dobj';L['run']([b/'das','-c','-o',obj,src],z/'assemble.log',env);roots=[work/'crt.dobj',obj];image=z/'guest.dxr';mp=z/'guest.map';L['run']([b/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',image,'-M',mp,*roots],z/'link.log',env);addr,link=C['replay'](roots,{},z,(),False);logs=C['execute'](b,z,image,addr,env,False);plog=z/'aap-profile.log';req=z/'batch-v169.txt';L['run']([b/'pdp6-aap-batch-v1',req],plog,dict(env,P10PERF_AAP_V3='1'));s=plog.read_text();stop=re.findall(r'^P10RUN_STOP_V1 HALT 000000 (\d+)$',s,re.M);assert len(stop)==1;perf=V['parse_profile'](s,int(stop[0]),[addr[x] for x in ('__test_exit','fail_id')]);assert all(x in s.splitlines() for x in (z/'aap.log').read_text().splitlines());assert perf['opcode']['137'][0]==n*(16 if size==1 else 1);zwords=list(O['words'](image));images.append(zwords);maps.append(sha(mp));measures.append(dict(n=n,**perf,**link,logs=logs,profile_sha256=sha(plog),source_sha256=sha(src),object_sha256=sha(obj),resident_words=(zwords[1]>>18)+(zwords[1]&0o777777)))
  assert len(set(maps))==1 and len({len(v) for v in images})==1
  diff=[[i for i,(x,y) in enumerate(zip(images[0],z)) if x!=y] for z in images[1:]];assert len(diff[0])==1 and diff[0]==diff[1];i=diff[0][0];assert images[1][i]-images[0][i]==32 and images[2][i]-images[1][i]==32
  # Report both slopes separately. Do not silently average nonlinear
  # timing if a memory-bank interaction changes between repetitions.
  slopes=[(y['ticks']-x['ticks'])/32 for x,y in zip(measures,measures[1:])];steps=[(y['intervals']-x['intervals'])/32 for x,y in zip(measures,measures[1:])];op_delta={k:[(measures[2]['opcode'].get(k,[0,0])[i]-measures[1]['opcode'].get(k,[0,0])[i])/32 for i in (0,1)] for k in sorted(set(measures[2]['opcode'])|set(measures[1]['opcode']))};assert sum(v[1] for v in op_delta.values())==slopes[1];out[tag]=dict(inline_words=length,sequence_sha256=sha(f),measures=measures,ticks_per_store_plus_control=slopes,intervals_per_store_plus_control=steps,opcode_per_store_plus_control=op_delta,repeat_count_image_word=i)
 print(name,'ticks',out['old']['ticks_per_store_plus_control'],out['new']['ticks_per_store_plus_control'],flush=True);return dict(cell=name,bits=bits,shape=c['shape'],size=size,start=start,pattern=pattern,**out)
with ThreadPoolExecutor(max_workers=4) as e:done=list(e.map(task,jobs))
assert sha(prefix/lib)==versions['new'] and sha(w/'prefix-v677'/lib)==versions['old'];report=dict(schema='gcc-pdp6-hi-store-timing-v689',parent_sha256=sha(parent),compiler_sha256=versions,model=V['MODEL'],tool_sha256={k:sha(b/k) for k in ('das','dlink','pdp6','pdp6-aap-batch-v1','dxrconvert')},support_sha256=sha(crt),printer_reports={tag:sha(w/(tag+'-printer.json')) for tag in versions},base_pdp6_sequence_identities=identities,rows=done,pairs=len(done),fresh_guest_runs=len(done)*2*3*2,profile_runs=len(done)*2*3,limitations=['Per-store slopes include common outer repeat control. Full guest profile includes setup and result checks; the slope excludes constant overhead.','Constant pointer operand symbol resolved to fixed oracle DATA address.','Selected register and memory-slot forms, both ABIs; no claim for arbitrary pointer/index/alias contexts.','Repeated writes to the same address are not a full application workload. Model time is not calibrated wall time.']);(work/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print('PASS',len(done),'paired contexts',report['fresh_guest_runs'],'guest runs',flush=True)
