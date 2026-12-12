#!/usr/bin/env python3
"""Reassemble the exact clean-build G462 corpus with both existing DAS modes."""
import collections,concurrent.futures,hashlib,json,os,subprocess,sys
from pathlib import Path
w=Path(sys.argv[1]);prefix=Path(os.environ['PDP10_PREFIX']);old=Path.home()/'tmp/gcc-phase-h-volatile-halfword-production-v1028.hk6Q66';out=w/'extra-legacy-v1452';out.mkdir();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();das=prefix/'bin/das';nf=Path.home()/'tmp/gcc-phase-h-no-fold-v992.tzld4N/das-v992';assert sha(das)=='3dad6b08cb539528d8b620d9eeb6b3c6e0360aa6e2eb5877f97164fa24730d87' and sha(nf)=='a87d510c4f4336f07c84fcd340a6513171ba2e11532143e2df9edc7a753687c0';base=old/'extra-v1036/results.jsonl';assert sha(base)=='77d3af1c9bf1645828d0ee9207cdfa703559a43323bda15a96cfef07d7f65724';a={(x['domain'],x['cell']):x for x in map(json.loads,base.open())};b=list(map(json.loads,open(w/'extra-v1445/results.jsonl')));assert len(a)==len(b)==462

def task(x):
 k=x['domain'],x['cell'];q=a[k];d=out/k[0]/k[1];d.mkdir(parents=True);r=dict(domain=k[0],cell=k[1],status='PASS');res=k[0].startswith('residual');flags=['-B','-F','-C'] if res else ['-c'];nflags=['-B','-C'] if res else ['-c'];z={}
 for tag,row in (('old',q),('new',x)):
  asm=Path(row['assembly']);assert sha(asm)==row['new_sha256'];z[tag]={}
  for name,tool,args in (('legacy',das,flags),('nofold',nf,nflags)):
   obj=d/(tag+'-'+name+'.dobj');subprocess.run([tool,*args,'-o',obj,asm],check=True,cwd=d,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=60);z[tag][name]=sha(obj)
 r['objects']=z;r['asm_exact']=x['new_sha256']==q['new_sha256'];r['legacy_changed']=z['old']['legacy']!=z['new']['legacy'];r['nofold_changed']=z['old']['nofold']!=z['new']['nofold'];r['candidate_cross_mode_exact']=z['new']['legacy']==z['new']['nofold'];r['control_cross_mode_exact']=z['old']['legacy']==z['old']['nofold'];return r
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(task,b))
counts=dict(collections.Counter((r['domain']+':'+str(r['legacy_changed'])+':'+str(r['candidate_cross_mode_exact'])+':'+str(r['control_cross_mode_exact'])) for r in rows));report=dict(schema='gcc-g-legacy-v1452',rows=rows,counts=counts,legacy_sha256=sha(das),no_fold_sha256=sha(nf));(out/'report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(counts,flush=True)
