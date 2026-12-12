#!/usr/bin/env python3
"""Bind virtual-AP contexts through the existing actual elimination probe.

Do not rewrite virtual register syntax into an invented machine operand.
Re-execute V513 eliminate_regs and require exact resulting sequences;
reuse the established result/ordered-request evidence and V565 policy
classification on the resulting real instruction words.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy
import subprocess
import shutil
import os

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-dynamic-encoded-policy-v565.py'))
sha,read,require,classify=(V[k] for k in ('sha','read','require','classify'))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','prior','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p,w,b=arg.prefix.resolve(),arg.work.resolve(),arg.prior.resolve();w.mkdir()
    dep=read(M/'PDP6-GCC-PHASE-G-STATIC-FIELD-POLICY-20261209-V561.json','ff788ec534a0828c946b467117858161fc01c009afc18af756c2ffbf0f28fc44')
    sys=read(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    ledger=read(M/'PDP6-GCC-PRICE-LEDGER-20261206-V217.json','c40d261ba15f60e59b0498cb540236ffaa689d6468358e41e6617382e75e66e3')
    prior=read(M/'PDP6-GCC-PHASE-G-CONTEXT-GAP-CLOSURE-20261209-V520.json','15b33df55c31d03ed13bb5a78ef221a40db9dfd3e80545dc9081a727ba920b0f')
    sr=prior['reports']['stack-v513'];f=Path(sr['path']);old=read(f,sr['sha256']);oldwork=f.parent/'stack-v513'
    require(len(old['rows'])==36 and len(old['context_map'])==48 and not old['errors'],'prior stack extent')
    a=read(b/'index-v565.json','35238652bdd75158991e589a8b2744e7abca2fca9c8f3677da335d61b6db6f8c')
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';ccsha=dep['compiler_sha256'];src=ROOT.parent/'pdp10-gcc'
    require(a['candidate_cc1_sha256']==ccsha and a['dynamic_encoded_sequence_counts']=={'PASS_POLICY':1592,'FAIL':12},'prior classification')
    def bind():
        require(sha(cc)==ccsha,'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
        for k,h in a['price_policy_source_sha256'].items():require(sha(src/k)==h,'cost source '+k)
    bind()
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH'):env.pop(k,None)
    def replay(r):
        n=r['profile'];s=oldwork/n;d=w/n;d.mkdir()
        require(sha(s/'gdb.log')==r['log_sha256'] and sha(s/'probe.gdb')==r['script_sha256'],'prior probe')
        for f in ('probe.gdb','seed.c'):shutil.copyfile(s/f,d/f)
        with (d/'gdb.log').open('xb') as log:
            subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=240)
        log=(d/'gdb.log').read_text();require('exited normally' in log and 'Traceback' not in log and 'Python Exception' not in log,'probe completion')
        def markers(f):return [l for l in f.read_text().splitlines() if l.startswith(('CASE ','ELIM ','REJECT ','DONE '))]
        require(markers(s/'gdb.log')==markers(d/'gdb.log'),'elimination decisions')
        for i,h in r['sequences'].items():
            name='seq-%03d.s'%int(i)
            require(sha(s/name)==sha(d/name)==h and '<ap>' not in (d/name).read_text(),'eliminated sequence')
        require(sha(s/'seed.s')==sha(d/'seed.s'),'seed')
        print('PASS',n,len(r['sequences']),'actual eliminated sequences',flush=True)
        return dict(profile=n,sequences=r['sequences'],log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s'))
    with ThreadPoolExecutor(max_workers=4) as pool:profiles=list(pool.map(replay,old['profiles']))
    require(len(profiles)==4 and sum(len(r['sequences']) for r in profiles)==144,'elimination profile extent')
    T=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-natural-form-delta-v508.py'));O,F,A=T['O'],T['F'],T['T']
    model=F['V']['P']
    rt=read(M/'PDP6-GCC-PHASE-G-RUNTIME-FORMS-20261208-V345.json','24cb346b968a3acdadb681fda9da79891c56e62c8803f292f778a9291301a085')
    trace=Path(rt['work'])/'audit/das-trace-v345';require(sha(trace)==rt['trace_binary_sha256'],'trace binary')
    known={tuple(x['form']):x for x in ledger['forms']}
    seqs={}
    for r in profiles:
        for i,h in r['sequences'].items():seqs.setdefault(h,w/r['profile']/('seq-%03d.s'%int(i)))
    def encode(job):
        h,s=job;d=w/('encoded-'+h);d.mkdir();f=d/'seq.s';f.write_text('.text\n'+s.read_text())
        for exe,n in ((p/'bin/das','ordinary'),(trace,'trace')):
            with (d/(n+'.log')).open('xb') as log:subprocess.run([exe,'-c','-o',d/(n+'.dobj'),f],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=30)
        require(sha(d/'ordinary.dobj')==sha(d/'trace.dobj'),'trace object')
        obj=O['object_data'](O['words'](d/'ordinary.dobj'));kinds,_=A['trace'](d/'trace.log',obj['text']+obj['data'])
        rel={off:(typ,target,sym,add) for sec,typ,target,off,sym,add in obj['relocs'] if sec==1};ins=[]
        for i,(x,k) in enumerate(zip(obj['text'],kinds)):
            if k!='I':continue
            rr=rel.get(i);pool=None;ri=None
            if rr and tuple(rr[:3])==(1,1,0) and 0<=rr[3]<len(obj['text']) and kinds[rr[3]]=='L':pool=obj['text'][rr[3]];ri=rel.get(rr[3])
            z=classify(x,rr,pool,ri,model);z['offset']=i
            ff=F['form'](x,bool(rr),False);z['form']=list(ff)
            if ff in known:z['ledger_policy']=known[ff]['policy']
            ins.append(z)
        require(len(ins)==sum(l.strip() and not l.strip().endswith(':') for l in s.read_text().splitlines()),'instruction extent')
        return h,dict(sequence_sha256=h,source=str(s),status='PASS_POLICY',object_sha256=sha(d/'ordinary.dobj'),trace_sha256=sha(d/'trace.log'),instructions=ins,literal_words=kinds.count('L'))
    with ThreadPoolExecutor(max_workers=4) as pool:encoded=dict(pool.map(encode,sorted(seqs.items())))
    unresolved={h:r for h,r in a['dynamic_sequence_evidence'].items() if r['status']=='FAIL'}
    ctx={}
    for r in a['context_rows']:
        if r['status']!='PRINTER_OBSERVED' or r['sequence_sha256'] not in unresolved:continue
        require(r['current_ordered_request_evidence']['controlled_elimination'] and r['operand']['shape']=='stack','virtual AP scope')
        key=(r['profile'],r['index']);require(key not in ctx,'duplicate AP context')
        h=r['sequence_sha256'];require('<ap>' in Path(unresolved[h]['source']).read_text(),'not virtual AP')
        z=[x for x in r['controlled_elimination_witnesses'] if not x['negative']]
        require(len(z)==3 and {x['displacement'] for x in z}=={-3,-1,3},'elimination extent')
        for x in z:require(x['sequence_sha256'] in encoded,'elimination binding')
        ctx[key]=z
    require(len(ctx)==48 and set(ctx)=={(r['profile'],r['index']) for r in old['context_map']},'AP context extent')
    # Preserve pre-elimination forms as source-only. Price their actual
    # final witnesses, not the invalid virtual-register spelling.
    states=Counter();apinstances=0
    for r in a['rows']:
        if r['group']!='dynamic':continue
        e=r['v531_encoded_policy']
        if e['kind']=='review-required':
            for q in e['contexts']:
                if q['sequence_sha256'] not in unresolved:continue
                q['elimination_witnesses']=ctx[q['profile'],q['index']]
                for x in q['elimination_witnesses']:
                    apinstances+=len(encoded[x['sequence_sha256']]['instructions'])
            e['kind']='reviewed-encoded-contexts-and-actual-elimination'
            e['pre_elimination_sequences']=e.pop('unresolved_sequences')
            e['unresolved_sequences']=[]
        states[e['kind']]+=1
    require(states=={'reviewed-encoded-contexts':112,'reviewed-encoded-contexts-and-actual-elimination':2,'elision-and-natural':7},'root extent')
    a.update(schema='gcc-pdp6-dynamic-ap-policy-v566',dynamic_ap_profiles=profiles,dynamic_ap_contexts=48,dynamic_ap_final_witnesses=144,dynamic_ap_distinct_sequences=len(encoded),dynamic_ap_instruction_instances=apinstances,dynamic_ap_sequence_evidence=encoded,dynamic_encoded_root_states=dict(states),dynamic_encoded_policy_complete=True,dynamic_per_context_cost_complete=False,full_context_complete=False,qualification_complete=False,release_ready=False,script_sha256=sha(__file__))
    bind()
    with arg.output.open('x') as out:json.dump(a,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 48 AP contexts,144 actual elimination witnesses',len(encoded),'distinct sequences',apinstances,'instruction instances',dict(states),flush=True)
if __name__=='__main__':main()
