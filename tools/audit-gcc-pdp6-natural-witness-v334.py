#!/usr/bin/env python3
"""Rebind historical natural-only static paths using a small witness set.

Select a deterministic greedy cover from the historical observations,
compile with current cc1, and independently compare encoded roots with
v325. Missing current paths remain open, not silently carried forward.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
ANCHORS={
 'PDP6-GCC-PHASE-G-DEPLOYMENT-20261208-V333.json':'334b2edfee1483eac858ab8a68c75eed9af8fc0001b4be2eaed1c4eb5f9b5f03',
 'PDP6-GCC-NATURAL-ANNOTATION-REBIND-20261207-V305.json':'0fc52256af89a2b5af7fc60a26f08655b229b41b027aca1b6582617b2d828244',
 'PDP6-GCC-INSTALL-CANDIDATE-20261208-V325.json':'328a278236ba5a546cb802e238677745be1e5374557663b6cbdb92534a779b38',
}
PAT=re.compile(r';\s*(\d+)\s+(\S+?)(?:/(\d+))?\s+\[length = (\d+)\]$')


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,message):
    if not ok:raise ValueError(message)


def observations(path,names):
    seen=Counter();unresolved=Counter()
    for line in path.read_text().splitlines():
        match=PAT.search(line)
        if not match:
            require('[length = ' not in line,'unparsed annotation');continue
        _,name,alt,_=match.groups();matches=[g for g in names.get(name,[]) if (alt is None and g['alternatives']<=1) or (alt is not None and g['alternatives']>1 and 1<=int(alt)<=g['alternatives'])]
        if len(matches)==1:seen[matches[0]['code'],0 if alt is None else int(alt)-1]+=1
        else:unresolved[name,alt or '']+=1
    return seen,unresolved


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','work','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin=prefix/'bin';parents=[]
    for name,h in ANCHORS.items():require(sha(M/name)==h,'parent '+name);parents.append(json.loads((M/name).read_text()))
    inst,old,v325=parents
    for k,h in inst['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
    for k,h in inst['install']['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
    inv=Path(inst['work'])/'inventory-v333.json';require(sha(inv)==inst['reports'][inv.name],'inventory');names=defaultdict(list)
    for d in json.loads(inv.read_text())['definitions']:
        for g in d.get('generated',[]):
            if g['role']=='insn':names[g['name']].append(g)
    def report(p,n):
        f=Path(p['private_work'])/n;require(sha(f)==p['reports'][n],'prior report '+n);return json.loads(f.read_text())
    oldrows={r['cell']:r for r in report(old,'rebind-v305.json')['rows']};current={r['cell']:r for r in report(v325,'compare-v325.json')['rows']};require(len(oldrows)==len(current)==924,'natural extent')
    paths={r['id']:r for r in inst['source_rebind']['static_paths'] if r['natural_observations'] and not r['strict_observations'] and not r['focused_observations'] and r['v301_state']!='retired_literal_guard'};require(len(paths)==34,'natural-only extent')
    cover=defaultdict(set)
    for id,r in paths.items():
        for cell in r['natural_observations']:cover[cell].add(id)
    remaining=set(paths);selected=[]
    while remaining:
        c=max(sorted(cover),key=lambda c:len(cover[c]&remaining));require(cover[c]&remaining,'cover gap');selected.append(c);remaining-=cover[c]
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    def task(cell):
        oldrow=oldrows[cell];key=cell if cell in current else cell.replace('-candidate-','-',1);r=current[key];q=r['candidate'];require(q['status']=='PASS','v325 candidate result');source=Path(old['private_work'])/'rebind-v305'/cell/'oracle.c';require(sha(source)==oldrow['source_sha256']==r['source_sha256'],'source identity');d=w/cell;d.mkdir();local=d/'oracle.c';local.write_bytes(source.read_bytes());arch,b,opt=r['arch'],r['bits'],r['opt'];flags=['-march='+arch,'-mlong-long-%dbit'%b,'-'+opt,'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-S']
        for extra,name in (([],'plain'),(['-dP'],'annotated')):
            asm=d/(name+'.s');obj=d/(name+'.dobj');cmd=[bin/'pdp10-dec-none-gcc',*flags,*extra,'oracle.c','-o',asm]
            with (d/(name+'-compile.log')).open('wb') as log:subprocess.run(list(map(str,cmd)),cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
            with (d/(name+'-assemble.log')).open('wb') as log:subprocess.run(list(map(str,[bin/'das','-B','-F','-C','-o',obj,asm])),cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(d/'plain.s')==q['assembly_sha256'],'v325 assembly delta '+cell);require(sha(d/'plain.dobj')==sha(d/'annotated.dobj')==q['object_sha256'],'encoded root delta '+cell)
        seen,unknown=observations(d/'annotated.s',names);found={id:seen[r['code'],r['alternative'] or 0] for id,r in paths.items() if seen[r['code'],r['alternative'] or 0]};print(cell,len(found),'paths',flush=True);return dict(cell=cell,status='PASS',source_sha256=sha(local),object_sha256=sha(d/'plain.dobj'),assembly_sha256=sha(d/'plain.s'),annotation_sha256=sha(d/'annotated.s'),observations=found,all_observations=[[c,alt,n] for (c,alt),n in sorted(seen.items())],unresolved=[[name,alt,n] for (name,alt),n in sorted(unknown.items())])
    with ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(task,selected))
    found=set().union(*(set(r['observations']) for r in rows));missing=sorted(set(paths)-found)
    report=dict(schema='gcc-pdp6-natural-witness-v334',parent_sha256=ANCHORS,script_sha256=sha(__file__),rows=rows,required_paths=sorted(paths),observed_paths=sorted(found),missing_paths=missing,source_complete=False,guest_runs=0)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print(len(found),'of',len(paths),'paths',len(rows),'current witnesses; missing:',missing,flush=True)

if __name__=='__main__':main()
