import runpy, pathlib, os, sys, json, itertools, subprocess
from concurrent.futures import ThreadPoolExecutor
P=pathlib.Path; w=P(sys.argv[1]); root=P.cwd(); prefix=P(os.environ['PDP10_PREFIX']); b=prefix/'bin'; lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
C=runpy.run_path('tools/test-gcc-pdp6-runtime-compat-v169.py'); O=C['O'];sha=lambda p:C['sha'](P(p))
dep=json.load(open('manifests/PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json'))
for n,h in dep['installed_files'].items():
 if n.endswith('/libgcc.a') or n.endswith('/libp10c-v2.a'):assert sha(prefix/n)==h,n
control=P('/home/theseus/tmp/gcc-phase-h-single-ibp-v624.LwfYWhcK/matrix-v624/report.json');assert sha(control)=='94182c499514723a636502a4ea6fcd036ee5a3a528a7f254d1e6273f0e37f35c'
q=json.load(open(control));expect={r['cell']:r for r in q['rows']}
cc1=w.parent/'build-v624/gcc/cc1';assert sha(cc1)=='ce0273f49f9a400d4d5d57b3fb931cc36312271be9de8e0f2a7e2427588667bf';stage='-B'+str(cc1.parent)+'/'
parent=json.load(open('manifests/PDP6-GCC-PHASE-H-MATRIX-20261209-V591.json'));srcs={r['cell']:r for r in map(json.loads,open(dep['corpus']['path'])) if r['domain']=='natural'}
# Every weak primary family from V620 with a primary PDP6 ABI71 cell.
weak=json.load(open(P.home()/'tmp/gcc-phase-h-symbolic-ea-v618.EuobYAlA/small-v620.json'))
names={r['test'] for r in weak['rows'] if r['tie'] or r['small_win'] or r['unchanged'] or r['small_change']}
groups=[g for g in parent['rows'] if g['test'] in names and g['arch']=='pdp6' and g['bits']==71];assert len(groups)==len(names)==39
flags=['','-fexpensive-optimizations','-fforce-mem','-freorder-blocks','-fno-gcse','-fexpensive-optimizations -fforce-mem','-fno-gcse -fexpensive-optimizations']
prior=P.home()/'tmp/gcc-phase-h-v589.yIKLP0/run';crt=prior/'crt.dobj';abort=prior/'abort.dobj';archives=('freestanding/libp10c-v2.a','pdp6/libgcc.a'); arcs={n:O['archive'](lib/n) for n in archives}
env=dict(os.environ);env.update(PDP10_PREFIX=str(prefix))
for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','CPATH','C_INCLUDE_PATH','DAS_SCRATCH'):env.pop(n,None)
def task(job):
 g,mask=job;v=g['variants']['Os'];s=srcs.get(v['cell']) or next(srcs[x['cell']] for x in g['variants'].values() if x['cell'] in srcs);assert sha(s['source'])==s['source_sha256'];d=w/(g['test']+'-%02d'%mask);d.mkdir()
 args=v['args'];extra=flags[mask].split();asm=d/'test.s';obj=d/'test.dobj'
 r=dict(test=g['test'],mask=mask,flags=extra,status='FAIL')
 try:
  with (d/'compile.log').open('wb') as out:subprocess.run([b/'pdp10-dec-none-gcc',stage,*args,*extra,s['source'],'-o',asm],env=env,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=60)
  with (d/'assemble.log').open('wb') as out:subprocess.run([b/'das','-B','-F','-C','-o',obj,asm],env=env,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=60)
  with (d/'link.log').open('wb') as out:subprocess.run([b/'dlink','--integer-abi=71','-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',crt,obj,abort,*[lib/n for n in archives]],env=env,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=60)
  _,link=C['replay']([crt,obj,abort],arcs,d,(),False)
  z=O['words'](d/'guest.dxr');tot,bss=z[1]>>18,z[1]&0o777777;text=z[2]>>18
  r.update(status='PASS',words=[text,tot-text,bss],delta_os=tot+bss-sum(expect[v['cell']]['image_words']),delta_o2=tot+bss-sum(g['variants']['O2']['image_words']),**link)
  if mask==0:assert sha(obj)==expect[v['cell']]['object_sha256'],'baseline identity'
 except Exception as e:r.update(status='FAIL',error=str(e))
 return r
with ThreadPoolExecutor(max_workers=4) as pool:
 rows=list(pool.map(task,itertools.product(groups,range(len(flags)))))
for g in groups:
 rr=[r for r in rows if r['test']==g['test']];print(g['test'],[(r['mask'],r.get('delta_os'),r.get('delta_o2'),r.get('error')) for r in rr],flush=True)
(w/'report.json').write_text(json.dumps(dict(schema='gcc-pdp6-phase-h-weak-policy-v631-experiment',compiler_sha256=sha(cc1),flags=flags,rows=rows,scope='Exploratory compile/link only, no guest acceptance.'),indent=2,sort_keys=True)+'\n')
