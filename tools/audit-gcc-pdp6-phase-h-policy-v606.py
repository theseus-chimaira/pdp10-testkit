import runpy, pathlib, os, sys, json, itertools, subprocess
from concurrent.futures import ThreadPoolExecutor
P=pathlib.Path; w=P(sys.argv[1]); root=P.cwd(); prefix=P(os.environ['PDP10_PREFIX']); b=prefix/'bin'; lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
C=runpy.run_path('tools/test-gcc-pdp6-runtime-compat-v169.py'); O=C['O'];sha=lambda p:C['sha'](P(p))
dep=json.load(open('manifests/PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json'))
for n,h in dep['installed_files'].items():
 if n.endswith('/libgcc.a') or n.endswith('/libp10c-v2.a'):assert sha(prefix/n)==h,n
q=json.load(open('manifests/PDP6-GCC-PHASE-H-EXPMED-COST-20261209-V602.json'));expect={r['cell']:r for r in q['os_matrix']['rows']}
assert sha(lib/'cc1')=='59c5c2e4ffe30c43a4fc443a824d2e84c60e5cdcf58d287f2ce31b27029a58dc'
parent=json.load(open('manifests/PDP6-GCC-PHASE-H-MATRIX-20261209-V591.json'));srcs={r['cell']:r for r in map(json.loads,open(dep['corpus']['path'])) if r['domain']=='natural'}
names=['main-candidate-gcc-pdp6-packed-mixed-byte-v194','main-candidate-gcc-pdp6-packed-di-roots-v199','main-candidate-gcc-pdp6-packed-volatile-grid-v188','main-candidate-gcc-pdp6-packed-mixed-grid-v194']
groups=[g for g in parent['rows'] if g['test'] in names and g['arch']=='pdp6' and g['bits']==71];assert len(groups)==4
flags=['', '-fexpensive-optimizations','-fforce-mem','-freorder-blocks','-fbranch-count-reg','-fno-gcse','-fno-regmove','-fno-strength-reduce','-fno-peephole2','-fexpensive-optimizations -fforce-mem','-fno-gcse -fexpensive-optimizations','-fno-gcse -fno-regmove','-fexpensive-optimizations -freorder-blocks','-fforce-mem -freorder-blocks','-fexpensive-optimizations -fforce-mem -freorder-blocks -fbranch-count-reg']
prior=P.home()/'tmp/gcc-phase-h-v589.yIKLP0/run';crt=prior/'crt.dobj';abort=prior/'abort.dobj';archives=('freestanding/libp10c-v2.a','pdp6/libgcc.a'); arcs={n:O['archive'](lib/n) for n in archives}
env=dict(os.environ);env.update(PDP10_PREFIX=str(prefix))
for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','CPATH','C_INCLUDE_PATH','DAS_SCRATCH'):env.pop(n,None)
def task(job):
 g,mask=job;v=g['variants']['Os'];s=srcs[v['cell']];assert sha(s['source'])==s['source_sha256'];d=w/(g['test']+'-%02d'%mask);d.mkdir()
 args=v['args'];extra=flags[mask].split();asm=d/'test.s';obj=d/'test.dobj'
 r=dict(test=g['test'],mask=mask,flags=extra,status='FAIL')
 try:
  with (d/'compile.log').open('wb') as out:subprocess.run([b/'pdp10-dec-none-gcc',*args,*extra,s['source'],'-o',asm],env=env,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=60)
  with (d/'assemble.log').open('wb') as out:subprocess.run([b/'das','-B','-F','-C','-o',obj,asm],env=env,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=60)
  with (d/'link.log').open('wb') as out:subprocess.run([b/'dlink','--integer-abi=71','-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',crt,obj,abort,*[lib/n for n in archives]],env=env,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=60)
  _,link=C['replay']([crt,obj,abort],arcs,d,(),False)
  z=O['words'](d/'guest.dxr');tot,bss=z[1]>>18,z[1]&0o777777;text=z[2]>>18
  r.update(status='PASS',words=[text,tot-text,bss],delta_os=tot+bss-sum(expect[v['cell']]['image_words']),delta_o2=tot+bss-sum(g['variants']['O2']['image_words']),**link)
  if mask==0:assert sha(obj)==expect[v['cell']]['object_sha256'],'baseline identity'
 except Exception as e:r.update(status='FAIL',error=str(e))
 return r
with ThreadPoolExecutor(max_workers=3) as pool:
 rows=list(pool.map(task,itertools.product(groups,range(len(flags)))))
for g in groups:
 rr=[r for r in rows if r['test']==g['test']];print(g['test'],[(r['mask'],r.get('delta_os'),r.get('delta_o2'),r.get('error')) for r in rr],flush=True)
(w/'report.json').write_text(json.dumps(dict(schema='gcc-pdp6-phase-h-os-policy-v606-experiment',compiler_sha256=sha(lib/'cc1'),flags=flags,rows=rows,scope='Exploratory compile/link only, no guest acceptance.'),indent=2,sort_keys=True)+'\n')
