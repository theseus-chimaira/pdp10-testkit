#!/usr/bin/env python3
"""Rebind the complete installed member/export and two-base link ledger.

Use the previously verified root objects and independent v166 resolver.
Archive offsets may change; full export sets are the member identities.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
S=runpy.run_path(str(ROOT/'tools/install-gcc-pdp6-core-v333.py'))
R=S['R'];O,sha,require=R['O'],R['sha'],R['require']
D=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-runtime-deps-v166.py'))
PARENT='PDP6-GCC-PHASE-G-RUNTIME-20261208-V331.json'
PARENT_SHA='6dcee9956839c8467e38c5347652a1b188c9d7898c6cc3258df735867751833a'


def digest(words,off):
    n=words[off]
    return hashlib.sha256(b''.join(v.to_bytes(8,'little') for v in words[off+1:off+1+n])).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','install-report','rebind-report','work','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin,lib=prefix/'bin',prefix/R['LIB']
    require(sha(M/PARENT)==PARENT_SHA,'historical ledger');parent=json.loads((M/PARENT).read_text());m=parent['members'];ins=json.loads(a.install_report.read_text());rebind=json.loads(a.rebind_report.read_text())
    require(rebind['install_report_sha256']==sha(a.install_report) and len(rebind['rows'])==646 and all(r['status'] in ('FRESH_PASS','PRIOR_IDENTITY','CANDIDATE_IDENTITY') for r in rebind['rows']),'caller evidence')
    for k,h in ins['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
    for k,h in ins['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
    ars={k:O['archive'](lib/k) for k in m['archive_sha256']};words={k:O['words'](lib/k) for k in ars};old={};oldwords={}
    for k,h in m['archive_sha256'].items():
        rel=str(R['LIB']/k);f=Path(ins['backup'])/rel if rel in ins['files'] else lib/k
        require(sha(f)==h,'old archive '+k);old[k]=O['archive'](f);oldwords[k]=O['words'](f)
    evidence={(r['group']+':'+r['cell']):r for r in rebind['rows']};members=[];seen=set();mapping={}
    for r in m['members']:
        k,off=r['archive'],r['offset'];require(digest(oldwords[k],off)==r['object_sha256'],'prior member hash');names=set(r['disposition']);new_offsets={ars[k]['index'][n] for n in names};require(len(new_offsets)==1,'member split');new=new_offsets.pop();obj=ars[k]['members'][new];prev=old[k]['members'][off]
        require({n for n,kind,_,_ in obj['symbols'] if kind==1}==names and obj['integer_abi']==prev['integer_abi'],'export/ABI drift');require((k,new) not in seen,'member merge');seen.add((k,new));mapping[k,off]=new
        h=digest(words[k],new);same=h==r['object_sha256']
        for n in names:
            if n in r['execution_witnesses']:
                for ev in r['execution_witnesses'][n]:require([k,new] in evidence[ev]['selected'],'current callable provider '+n)
            else:require(same,'static/excluded member changed '+n)
        members.append(dict(archive=k,old_offset=off,offset=new,old_object_sha256=r['object_sha256'],object_sha256=h,identical=same,disposition=r['disposition'],execution_witnesses=r['execution_witnesses'],imports=sorted(n for n,kind,_,_ in obj['symbols'] if kind==2),text=len(obj['text']),data=len(obj['data']),bss=obj['bss'],relocations=len(obj['relocs']),abi=obj['integer_abi']))
    require(len(members)==263 and seen=={(k,off) for k,ar in ars.items() for off in ar['members']},'member coverage')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for key in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH'):env.pop(key,None)
    def task(r):
        k,off,arch,bits=(r[x] for x in ('archive','offset','arch','bits'));new=mapping[k,off];prior=Path(parent['work'])/'members/cases'/k/('%06o'%off)/arch;root=prior/'root.dobj';require(sha(root)==r['root_sha256'],'root identity');ro=O['object_data'](O['words'](root));providers=D['profile'](k,arch,bits);external=k.endswith('libp10stdio-daimos-v1.a');d=w/'cases'/k/('%06o'%new)/arch;d.mkdir(parents=True);cells=[]
        for base in (0,0o20):
            want,defs,loaded,deps,edges=D['oracle'](ro,providers,ars,base,external);require((loaded[1][0],loaded[1][1])==(k,new),'wrong target root');out=d/('image-%o.dxr'%base);mp=d/('image-%o.map'%base);args=[root,*[lib/x for x in providers]];cmd=[bin/'dlink','--integer-abi=%d'%bits,'-b','%o'%base,'-o',out,'-M',mp]
            if external:cmd+=['-A',prior/'external.map']
            with (d/('link-%o.log'%base)).open('wb') as log:subprocess.run(list(map(str,cmd+args)),env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=30)
            require(D['read'](out)==want,'DXR mismatch');require({s:int(v,8) for s,v in (l.split() for l in mp.read_text().splitlines())}==defs,'map mismatch');cell=dict(base=base,image_sha256=sha(out),map_sha256=sha(mp),loaded=[[x,y] for x,y,_ in loaded[1:]],extractions=deps,symbol_relocations=edges)
            if external:
                bad=d/('missing-%o.dxr'%base);rr=subprocess.run(list(map(str,[bin/'dlink','--integer-abi=71','-b','%o'%base,'-o',bad,*args])),env=env,capture_output=True,timeout=30);log=d/('negative-%o.log'%base);log.write_bytes(rr.stdout+rr.stderr);require(rr.returncode!=0 and not bad.exists() and b'dsys_writechar' in log.read_bytes(),'missing external accepted');cell['negative_sha256']=sha(log)
            cells.append(cell)
        print(k,new,arch,'PASS',flush=True);return dict(archive=k,old_offset=off,offset=new,arch=arch,bits=bits,root_sha256=sha(root),cells=cells,status='PASS')
    with ThreadPoolExecutor(max_workers=4) as pool:profiles=list(pool.map(task,m['dependency_profiles']))
    require(len(profiles)==306 and sum(len(r['cells']) for r in profiles)==612,'profile extent')
    # Genuine console has its own link-only domain, with the real veneer.
    console=[];prior=Path(parent['work'])/'console';cc=R['C'];roots=[prior/(n+'.dobj') for n in ('crt','abort','syscall')];require([sha(f) for f in roots]==parent['console']['root_sha256'],'console roots')
    for r in parent['console']['rows']:
        arch=r['arch'];d=w/'console'/arch;d.mkdir(parents=True);o=prior/arch/'client.dobj';require(sha(o)==r['object_sha256'],'console client');names=['freestanding/libp10stdio-daimos-v1.a','freestanding/libp10stdio-v2.a','freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+'libgcc.a'];req=('printf','puts','putchar','vprintf','__p10stdio_vformat_v2')
        R['L']['run']([bin/'dlink','--integer-abi=71','-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,o,*[lib/k for k in names]],d/'link.log',env);addr,link=cc['replay']([*roots,o],{k:ars[k] for k in names},d,req,False);require(all(link[k]==r[k] for k in ('image_sha256','map_sha256','selected')),'console image changed');bad=d/'missing.dxr';rr=subprocess.run(list(map(str,[bin/'dlink','--integer-abi=71','-b','1000','-o',bad,*roots[:2],o,*[lib/k for k in names]])),env=env,capture_output=True,timeout=30);log=d/'negative.log';log.write_bytes(rr.stdout+rr.stderr);require(rr.returncode!=0 and not bad.exists() and b'dsys_writechar' in log.read_bytes(),'console negative');console.append(dict(arch=arch,status='LINK_PASS',negative_sha256=sha(log),**link))
    for k,h in ins['installed_sha256'].items():require(sha(prefix/k)==h,'post-run drift '+k)
    for k,h in ins['tool_sha256'].items():require(sha(bin/k)==h,'post-run tool drift '+k)
    report=dict(schema='gcc-pdp6-core-dependencies-v333',parent_sha256=PARENT_SHA,script_sha256=sha(__file__),install_report_sha256=sha(a.install_report),rebind_report_sha256=sha(a.rebind_report),archive_sha256={k:ar['sha256'] for k,ar in ars.items()},member_instances=len(members),changed_members=sum(not r['identical'] for r in members),exports=sum(len(r['disposition']) for r in members),callable_exports=sum(len(r['execution_witnesses']) for r in members),members=members,profiles=profiles,links=612,external_negative_cases=sum('negative_sha256' in c for r in profiles for c in r['cells']),console=console)
    require(report['changed_members']==10 and report['exports']==362 and report['callable_exports']==326 and report['external_negative_cases']==4 and len(console)==2,'ledger extent')
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('263 members, 362 exports, 612 links, 4 external negatives, 2 console links and 2 negatives PASS',flush=True)

if __name__=='__main__':main()
