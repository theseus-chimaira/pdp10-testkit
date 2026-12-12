import json,sys,hashlib,os,runpy,collections,concurrent.futures
from pathlib import Path
q,x=map(Path,sys.argv[1:]);root=Path.home()/'git/pdp10-testkit';sys.path.insert(0,str(root/'tools'));C=runpy.run_path(str(root/'tools/test-gcc-pdp6-runtime-compat-v169.py'));O,L=C['O'],C['L'];sha=C['sha'];prefix=x/'prefix-v1007';b=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';report=q/'extra-transition-v1013/report.json';d=json.loads(report.read_text());assert d['counts']=={'OBJECT_CHANGED':26,'EXACT':436};assert sha(b/'das')==d['new_assembler'];out=q/'extra-replay-v1016';out.mkdir();env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
for src,name in ((root/'support/crt0-upstream-v1.s','crt'),(root/'support/abort-v1.s','abort')):L['run']([b/'das','-B','-C','-o',out/(name+'.dobj'),src],out/(name+'.log'),env)
arcs={}
for arch in ('base','pdp6'):
 for bits in (71,72):
  raw='raw72/' if bits==72 else '';names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a');arcs[arch,bits]={n:O['archive'](lib/n) for n in names}
def task(r):
 z=out/r['domain']/r['cell'];z.mkdir(parents=True);obj=Path(r['object_dir'])/'new.dobj';assert sha(obj)==r['new_object'];arch=next(v[7:] for v in r['args'] if v.startswith('-march='));bits=int(next(v[12:-3] for v in r['args'] if v.startswith('-mlong-long-')));a=arcs[arch,bits];roots=[out/'crt.dobj',obj,out/'abort.dobj'];L['run']([b/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',z/'guest.dxr','-M',z/'guest.map',*roots,*[lib/n for n in a]],z/'link.log',env);addr,link=C['replay'](roots,a,z,(),False);logs=C['execute'](b,z,z/'guest.dxr',addr,env,False);print(r['domain'],r['cell'],'PASS',flush=True);return dict(domain=r['domain'],cell=r['cell'],status='PASS',object_sha256=sha(obj),**link,logs=logs)
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as e:rows=list(e.map(task,[r for r in d['rows'] if r['status']=='OBJECT_CHANGED']))
(out/'report.json').write_text(json.dumps(dict(schema='gcc-pdp6-extra-no-fold-replay-v1015',parent_sha256=sha(report),rows=rows,guest_runs=2*len(rows)),indent=2,sort_keys=True)+'\n');print('PASS',len(rows),flush=True)
