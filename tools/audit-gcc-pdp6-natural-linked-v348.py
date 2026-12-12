#!/usr/bin/env python3
"""Rebind emitted natural C words to the installed runtime and linker.

Reassemble the exact v346 assembly using the v345 DAS observer, compare
qualified v325 roots and independently replay both historical and live
links. Changed images are explicit review obligations, not retained runs.
The normalized timing policy is only a bounded form-level join.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
F=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-rebind-v219.py'))
V=runpy.run_path(str(ROOT/'tools/compare-gcc-pdp6-installed-v325.py'))
O,C,T,sha,require=V['O'],V['C'],F['T'],V['sha'],V['require']
ANCHORS={
 'PDP6-GCC-PHASE-G-RUNTIME-LINKED-PRICE-20261208-V347.json':'68494d03e71e11af80cf9e895ba58e832853ad341394992a0c47cb634e68eb09',
 'PDP6-GCC-PHASE-G-NATURAL-PRODUCER-20261208-V346.json':'f808b2ce33370a20db58fb7efcbb9c3775c4e92712a24793d09085f78632f2a4',
 'PDP6-GCC-PHASE-G-RUNTIME-FORMS-20261208-V345.json':'24cb346b968a3acdadb681fda9da79891c56e62c8803f292f778a9291301a085',
 'PDP6-GCC-INSTALL-CANDIDATE-20261208-V325.json':'328a278236ba5a546cb802e238677745be1e5374557663b6cbdb92534a779b38',
 'PDP6-GCC-IMAGE-FORMS-20261207-V261.json':'2ad25249f29c05abe54aff65fccb2a2838b5dcaf1473f043095a472b19504445',
}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin=prefix/'bin';lib=prefix/V['LIB']
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    live,prod,rt,v325,old=[load(M/n,h) for n,h in ANCHORS.items()]
    def bind():
        for k,h in live['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
        for k,h in live['installed_sha256'].items():require(sha(prefix/k)==h,'installation drift '+k)
    bind();pw=Path(prod['work']);trace=Path(rt['work'])/'audit/das-trace-v345';require(sha(trace)==rt['trace_binary_sha256'],'DAS observer');require(prod['tool_sha256']==rt['tool_sha256']==live['tool_sha256'],'parent tools')
    r=load(pw/'result.json',prod['report_sha256']);require(r['counts']=={'PASS_OBSERVED':924},'producer completion');baseline=load(Path(v325['private_work'])/'compare-v325.json',v325['reports']['compare-v325.json']);vwork=Path(v325['private_work']);oldstage=vwork/'install-stage-v322';oldlib=oldstage/V['LIB'];known={tuple(x['form']) for x in old['forms']}|{tuple(x['form']) for x in live['form_joins']};arcs={};historical={};rtk={}
    for x in rt['rows']:
        k=x['archive'];d=Path(x['artifact']);o=O['object_data'](O['words'](d/'trace.dobj'));require(sha(d/'trace.dobj')==x['object_sha256'] and sha(d/'trace.log')==x['trace_sha256'],'runtime provenance');ks,rew=T['trace'](d/'trace.log',o['text']+o['data']);require(rew==x['rewrites'],'runtime rewrite');rtk[k,x['offset']]=(o,ks[:len(o['text'])])
        if k not in arcs:arcs[k]=O['archive'](lib/k)
        require(o==arcs[k]['members'][x['offset']],'runtime member')
    require(len(rtk)==263,'runtime domain')
    for arch in ('base','pdp6'):
        for bits in (71,72):
            raw='raw72/' if bits==72 else '';keys=[raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a']
            for k in keys:
                if k not in historical:
                    f=oldlib/k;require(sha(f)==baseline['identities']['candidate'][str(f)],'historical archive');historical[k]=O['archive'](f)
    rows={x['cell']:x for x in r['rows']};require(len(rows)==924,'producer cells');env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('DAS_SCRATCH','GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(k,None)
    def run(cmd,log):
        with log.open('wb') as f:subprocess.run(list(map(str,cmd)),env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=120)
    def job(x):
        n=x['cell'];q=rows[n];b=x['candidate'];src=pw/n/'oracle.s';require(sha(src)==q['assembly_sha256']==b['assembly_sha256'] and q['object_sha256']==b['object_sha256'],'qualified assembly '+n);require(sha(pw/n/'oracle.c')==x['source_sha256'],'source '+n)
        olddir=next(d for d in (vwork/'compare-v325/candidate'/n,vwork/'compare-v324/candidate'/n) if (d/'oracle.dobj').is_file());require(sha(olddir/'oracle.dobj')==b['object_sha256'] and sha(olddir/'guest.dxr')==b['image_sha256'] and sha(olddir/'guest.map')==b['map_sha256'],'prior link '+n);art=Path(b['artifact']);require(all(sha(art/f)==b[k] for f,k in [('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')]),'prior executed image '+n)
        d=w/n;d.mkdir();out=d/'oracle.dobj';run([trace,'-B','-F','-C','-o',out,src],d/'trace.log');require(sha(out)==b['object_sha256'],'observed object '+n);o=O['object_data'](O['words'](out));k,rew=T['trace'](d/'trace.log',o['text']+o['data']);require('I' not in k[len(o['text']):],'instruction in DATA')
        roots=[olddir.parent/'crt.dobj',out,olddir.parent/'abort.dobj'];raw='raw72/' if x['bits']==72 else '';keys=[raw+'freestanding/libp10c-v2.a',('pdp6/' if x['arch']=='pdp6' else '')+raw+'libgcc.a'];addr,prev=C['replay'](roots,{k:historical[k] for k in keys},olddir,(),False);require(all(prev[k]==b[k] for k in prev),'prior link replay');run([bin/'dlink','--integer-abi=%d'%x['bits'],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,*[lib/k for k in keys]],d/'link.log');addr,link=C['replay'](roots,{k:arcs[k] for k in keys},d,(),False);objs,sel,defs=O['resolve']([O['object_data'](O['words'](f)) for f in roots],{k:arcs[k] for k in keys});tw,dw,bw,_,image=O['replay_image'](objs,defs,0o1000);start=len(objs[0]['text']);forms=F['form_counts'](o,k[:len(o['text'])],image[start:start+len(o['text'])],True);unknown=Counter();sites=[];rels={off for sec,typ,target,off,sym,add in o['relocs'] if sec==1}
        for i,kind in enumerate(k[:len(o['text'])]):
            if kind!='I':continue
            word=image[start+i];f=F['form'](word,i in rels,True)
            if f not in known:unknown[f]+=1;sites.append([i,'%012o'%word,list(f)])
        rtforms=Counter();pos=sum(len(o['text']) for o in objs[:3])
        for key,obj in zip(sel,objs[3:]):
            z,ks=rtk[key];require(z==obj,'selected member');rtforms.update(F['form_counts'](obj,ks,image[pos:pos+len(ks)],True));pos+=len(ks)
        require(pos==tw,'linked extent');status='IDENTICAL' if all(link[k]==b[k] for k in ('image_sha256','map_sha256')) else 'CHANGED_IMAGE_REVIEW'
        return dict(cell=n,status=status,arch=x['arch'],bits=x['bits'],opt=x['opt'],object_sha256=sha(out),source_sha256=x['source_sha256'],assembly_sha256=sha(src),trace_sha256=sha(d/'trace.log'),root_text_kinds=dict(Counter(k[:len(o['text'])])),rewrites=rew,prior_image_sha256=b['image_sha256'],prior_map_sha256=b['map_sha256'],prior_log_sha256=[b['aap_log_sha256'],b['simh_log_sha256']],image_words=[tw,dw,bw],forms=F['pairs'](forms),runtime_forms=F['pairs'](rtforms),unknown_sites=sites,**link)
    results=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for x in pool.map(job,baseline['rows']):
            results.append(x)
            if len(results)%100==0:print('PASS',len(results),'natural links',flush=True)
    total=Counter();runtime=Counter();sites=defaultdict(Counter)
    for x in results:
        total.update({tuple(f):n for f,n in x['forms']});runtime.update({tuple(f):n for f,n in x['runtime_forms']})
        for i,word,f in x['unknown_sites']:sites[tuple(f)][word]+=1
    require(len(results)==924,'natural extent');bind();out=dict(schema='gcc-pdp6-natural-linked-v348',parent_sha256=ANCHORS,script_sha256=sha(__file__),tool_sha256=live['tool_sha256'],installed_sha256=live['installed_sha256'],rows=results,counts=dict(Counter(x['status'] for x in results)),forms=F['pairs'](total),runtime_forms=F['pairs'](runtime),unknown_forms=[dict(form=list(f),instances=sum(c.values()),words=sorted(c.items())) for f,c in sorted(sites.items())],runtime_unknown=F['pairs'](Counter({f:n for f,n in runtime.items() if f not in known})),full_cost_complete=False,classification_changed=False,guest_runs=0)
    with a.output.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',out['counts'],'natural forms',len(total),'unknown',len(sites),'runtime unknown',len(out['runtime_unknown']),flush=True)

if __name__=='__main__':main()
