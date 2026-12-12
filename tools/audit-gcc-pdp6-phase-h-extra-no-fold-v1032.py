# Reuse the frozen V432 source selection and command-line construction.
import hashlib,json,os,runpy,subprocess,sys,shutil,re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from collections import Counter
root=Path(sys.argv[3]).resolve(); src=root/'tools/audit-gcc-pdp6-candidate-lowering-v432.py'
sys.path.insert(0,str(root/'tools')); v=runpy.run_path(str(src)); w=Path(sys.argv[1]); w.mkdir(); prefix=Path(os.environ['PDP10_PREFIX']); clean=Path.home()/'tmp/gcc-phase-g-coeff-v429.qjdCU8Vz'; cc=Path(sys.argv[2]).resolve(); cand=prefix/'bin/pdp10-dec-none-gcc'; stage='-B'+str(cc.parent)+'/'; env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
parents={n:v['load'](v['M']/n,h) for n,h in v['PARENTS'].items()}
def parent(version):return next(r for k,r in parents.items() if k.endswith('-V%d.json'%version))
old,reach,residual,wide,system=map(parent,(364,371,372,384,389));cw,sw,vw=map(Path,(old['work'],system['work'],wide['work']))
# Execute only the unchanged, side-effect-free job-selection portion of V432.
s=src.read_text(); start=s.index('    ctx = load(cw/'); end=s.index('    def task(j):',start); import textwrap
scope=dict(v,Path=Path,Counter=Counter,parent=parent,cw=cw,sw=sw,vw=vw,old=old,residual=residual,system=system)
exec(textwrap.dedent(s[start:end]),scope);jobs=scope['jobs']; prior=v['load'](clean/'corpus-v432.json',v['load'](v['M']/'PDP6-GCC-PHASE-G-WIDE-COEFFICIENT-20261209-V443.json','c6b4ee3fd0fb001e1344bbbe8a2f0b4d68ccdd6e086e02d5d5506b5c3b362bd7')['reports']['corpus']['sha256']); rows={(r['domain'],r['cell']):r for r in prior['rows']};sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert len(jobs)==len(rows)==1386
# V571 retained installed-V570 assembly is the immediate control.
dep=json.loads((root/'manifests/PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json').read_text()); cp=Path(dep['corpus']['path']); assert sha(cp)==dep['corpus']['sha256']
rows={(r['domain'],r['cell']):r for r in map(json.loads,cp.read_text().splitlines())}
assert len(rows)==1386
jobs=[j for j in jobs if j[0]!='natural']; assert len(jobs)==462
control=Path('/home/theseus/tmp/gcc-phase-h-halfword-folds-production-v1007.6Vl6lx/extra-v1009/results.jsonl'); assert sha(control)=='e84189fcdafd31117249bd0fffb5f6c452a8e088e587696b015dd50132044215'
qualified={(r['domain'],r['cell']):r for r in map(json.loads,control.read_text().splitlines())}
assert len(qualified)==462
candidate_sha=sha(cc)
assert Path(subprocess.check_output([cand,stage,'-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==cc
print('Replaying',len(jobs),'frozen non-natural cells, compiler',candidate_sha,flush=True)
def task(j):
 domain,n,src,sh,ref,ah,args,local=j;d=w/domain/n;d.mkdir(parents=True);r=rows[domain,n];base=Path(qualified[domain,n]['assembly']);out=d/('caller-v334.s' if domain=='lowering' else Path(n.split('/')[-1]).stem+'.s' if domain=='floating' else 'oracle.s')
 try:
  assert sha(src)==sh==r['source_sha256'] and sha(base)==qualified[domain,n]['new_sha256']
  inp=src
  if local:(d/src.name).write_bytes(src.read_bytes());inp=Path(src.name)
  with (d/'compile.log').open('w') as f:subprocess.run([str(cand),stage,*args,str(inp),'-o',out.name],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=90)
  if sha(out)==sha(base): status='EXACT'
  else:
   obj=[]
   for path,tag in ((base,'old'),(out,'new')):
    dest=d/(tag+'.dobj'); cmd=([Path('/home/theseus/tmp/gcc-phase-h-no-fold-v992.tzld4N/das-v992'),'-B','-C','-o',dest,path] if domain.startswith('residual') or domain=='natural' else [Path('/home/theseus/tmp/gcc-phase-h-no-fold-v992.tzld4N/das-v992'),'-c','-o',dest,path]);subprocess.run(cmd,cwd=d,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,check=True,timeout=90);obj.append(sha(dest))
   status='OBJECT_IDENTICAL' if obj[0]==obj[1] else 'OBJECT_CHANGED'
  return dict(domain=domain,cell=n,status=status,source=str(src),source_sha256=sh,old_sha256=sha(base),new_sha256=sha(out),args=args,assembly=str(out))
 except Exception as e:return dict(domain=domain,cell=n,status='ERROR',error=str(e),source=str(src),args=args)
counts=Counter()
with (w/'results.jsonl').open('x') as f,ThreadPoolExecutor(max_workers=4) as ex:
 for i,r in enumerate(ex.map(task,jobs),1):
  counts[r['status']]+=1;f.write(json.dumps(r)+'\n');f.flush()
  if i%100==0 or r['status']=='ERROR':print(i,dict(counts),r.get('error',''),flush=True)
assert sha(cc)==candidate_sha
assert sum(counts.values())==462 and not counts['ERROR']
print('FINAL',dict(counts),flush=True)
