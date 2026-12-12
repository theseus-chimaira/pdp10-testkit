#!/usr/bin/env python3
"""Bind clean lowpart candidate objects to the independently qualified alias build."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-natural-link-rebind-v450.py'))
G=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
sha,require=V['sha'],V['require']
def read(p,h):
    require(sha(p)==h,'anchor '+str(p));return json.loads(Path(p).read_text())
def lines(p,h):
    require(sha(p)==h,'anchor '+str(p));return [json.loads(l) for l in p.read_text().splitlines()]
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('candidate','alias','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();d=a.candidate.resolve();old=a.alias.resolve();prefix=d/'prefix-v489';bin=prefix/'bin';lib=prefix/V['LIB']
    system=read(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    cc=lib/'cc1';ccsha='85ca282cf72c0f0b3c4f6e7b41f220090bb3a046111a4216bcce172c0cf81dd5'
    require(sha(cc)==sha(d/'build-v489/gcc/cc1')==ccsha,'candidate compiler')
    changed_host=('bin/pdp10-dec-none-gcc',str(V['LIB']/'cc1'),str(V['LIB']/'collect2'),str(V['LIB']/'tradcpp0'))
    for k,h in system['files'].items():
        if k not in changed_host:require(sha(prefix/k)==h,'target file '+k)
    for k,h in system['tool_sha256'].items():
        if k not in ('kcc','pdp10-dec-none-gcc'):require(sha(bin/k)==h,'tool '+k)
    before=lines(old/'corpus-v191/results.jsonl','94e5857b8ab0562d956e0a6161a356666ae1d159e8f448512b5585fff73e43da')
    after=lines(d/'corpus-v492/results.jsonl','0460a41519806502585e9d7dd78621d8ff22b47386831faf19a6967768627951')
    prior={(r['domain'],r['cell']):r for r in before}
    require(len(prior)==len(after)==1386,'corpus extent')
    rows=[];deltas=[]
    for r in after:
        key=r['domain'],r['cell'];q=prior[key];p=Path(r['assembly']);z=Path(q['assembly'])
        require(r['status']==q['status'] and r['source_sha256']==q['source_sha256'] and r['args']==q['args'],'case identity')
        require(sha(p)==r['new_sha256'] and sha(z)==q['new_sha256'],'assembly')
        same=r['new_sha256']==q['new_sha256'];obj=None
        if not same or r['status']=='OBJECT_CHANGED':
            obj=sha(p.parent/'new.dobj')
            require(obj==sha(z.parent/'new.dobj'),'target object delta '+str(key))
        if not same:require(r['domain']=='lowering' and r['status']=='OBJECT_IDENTICAL','unexpected assembly delta')
        if r['status']=='OBJECT_CHANGED':deltas.append(r)
        rows.append(dict(domain=key[0],cell=key[1],status='EXACT_ASSEMBLY' if same else 'EXACT_OBJECT',assembly_sha256=r['new_sha256'],object_sha256=obj))
    require(Counter(r['status'] for r in rows)=={'EXACT_ASSEMBLY':1374,'EXACT_OBJECT':12} and len(deltas)==16,'extent')
    # Reconstruct the changed packed images from the actual current roots.
    nat=read(M/'PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json','09100713f01779bcf3957eac764445de827ed6cc250bba1d71da006c7bc6f41c')
    meta={r['cell']:r for r in read(Path(nat['work'])/'linked.json',nat['reports']['linked.json'])['rows']}
    op=old/'corpus-v191/guests-v191';previous={r['cell']:r for r in lines(op/'results.jsonl','014b04bf8dfe3afdb66e7286868aeec1ec2ba5bff47357b922230349633c176e')}
    w=d/'linked-v493';w.mkdir();env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    for n,f in [('crt','crt0-upstream-v1.s'),('abort','abort-v1.s')]:
        V['run']([bin/'das','-F','-C','-O',w/(n+'.dobj'),ROOT/'support'/f],w/(n+'.log'),w,env)
        require(sha(w/(n+'.dobj'))==sha(op/(n+'.dobj')),'startup/abort')
    links=[]
    for r in deltas:
        n=r['cell'];z=meta[n];q=previous[n];dest=w/n;dest.mkdir()
        require(q['status']=='PASS','old result')
        raw='raw72/' if z['bits']==72 else '';keys=[raw+'freestanding/libp10c-v2.a',('pdp6/' if z['arch']=='pdp6' else '')+raw+'libgcc.a']
        roots=[w/'crt.dobj',Path(r['assembly']).parent/'new.dobj',w/'abort.dobj']
        V['run']([bin/'dlink','--integer-abi=%d'%z['bits'],'-b','1000','-o',dest/'guest.dxr','-M',dest/'guest.map',*roots,*[lib/k for k in keys]],dest/'link.log',dest,env)
        addr,link=V['C']['replay'](roots,{k:V['O']['archive'](lib/k) for k in keys},dest,(),False)
        require(all(link[k]==q[k] for k in link),'linked delta '+n)
        require(sha(op/n/'guest.dxr')==link['image_sha256'] and sha(op/n/'guest.map')==link['map_sha256'],'old image/map')
        G['verify_logs'](op/n,addr,('aap.log','simh.log'),(0,0),[q['logs']['aap_log_sha256'],q['logs']['simh_log_sha256']])
        links.append(dict(cell=n,object_sha256=sha(roots[1]),logs=q['logs'],image_words=q['image_words'],steps=q['steps'],**link))
        print('PASS',n,flush=True)
    require(len(links)==16 and sha(cc)==ccsha,'extent')
    result=dict(schema='gcc-pdp6-alias-lowpart-rebind-v493',compiler_sha256=ccsha,script_sha256=sha(__file__),rows=rows,counts=dict(Counter(r['status'] for r in rows)),changed_packed_links=links,retained_model_runs=32,full_phase_g_complete=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',len(rows),'target object identities',len(links),'packed image/map identities',flush=True)
if __name__=='__main__':main()
