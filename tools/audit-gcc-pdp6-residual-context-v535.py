#!/usr/bin/env python3
"""Bind the final 2338 direct V524 context gaps to V489 observations.

The raw HI oracle checks machine precision, not the C exact16 type.
All new result checks and watched data requests reuse current V500
printer sequences. No full timing or release acceptance is inferred.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def read(p,h):
    require(sha(p)==h,'anchor '+str(p));return json.loads(Path(p).read_text())

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p=arg.prefix.resolve();w=arg.work.resolve()
    dep=read(M/'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json','fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f')
    sys=read(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    old=read(M/'PDP6-GCC-PHASE-G-PRODUCER-CONTEXT-20261209-V524.json','453c4b604d21d49b730c906170b313f60a055974c7ea83d85d7d5775c4a2f7d6')
    v510=read(M/'PDP6-GCC-PHASE-G-CURRENT-CONTEXT-20261209-V510.json','b143c075c1b94ff254ac1d1b9aedd95b5d5cf40372abd2d72920662108e6343d')
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';ccsha=dep['compiler_sha256']
    def bind():
        require(sha(cc)==ccsha==old['compiler_sha256'],'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'installed '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
        require(subprocess.check_output(['git','-C',str(ROOT.parent/'pdp10-gcc'),'rev-parse','HEAD'],text=True).strip()==dep['source_commit'],'source commit')
    bind()
    q=old['reports']['acceptance-v523'];a=read(Path(q['path']),q['sha256'])
    require(len(a['rows'])==508 and a['candidate_cc1_sha256']==ccsha and not a['qualification_complete'],'prior')
    scripts={
      'contexts-v525':('test-gcc-pdp6-pair-field-context-v525.py','86ced471f46ada6a8460f0027cc86bb851ea02fd8e22f03a4631ca59c42dfd2a',1650,392,8052,4128,16104),
      'extract-v526':('test-gcc-pdp6-extract-context-v526.py','2389efd760f3dd5d5d88e5c11e211e9e2ec9a6991476d0b4fc4e8bc234bdfe9c',568,164,2840,3040,5680),
      'raw-signed-v532':('test-gcc-pdp6-raw-signed-exact16-v532.py','f562eede0114f60d172976da5f1c1cb5a218b66ff3fd7523f55f574475e87279',120,64,480,4800,960),
    }
    contexts={(r['family'],r['profile'],r['index']):r for r in a['context_rows'] if r['status']=='PRINTER_OBSERVED'}
    gaps={k for k,r in contexts.items() if not any(not x['negative'] for x in r.get('guests',[]))}
    require(len(contexts)==4432 and len(gaps)==2338,'prior extent')
    joined=set();totals=Counter();reports={};families=Counter()
    for tag,(script,digest,n,groups,intervals,requests,checks) in scripts.items():
        f=w/(tag+'.json');r=read(f,digest)
        require(r['script_sha256']==sha(ROOT/'tools'/script) and r['compiler_sha256']==ccsha,'report identity')
        require(r['replay_sha256']==v510['reports']['dynamic-v500']['sha256'],'printer identity')
        require(r['counts']=={'PASS':groups} and (r['contexts'],r['intervals'],r['requests'],r['positive_checks'])==(n,intervals,requests,checks),'result extent '+tag)
        reports[tag]=dict(path=str(f),sha256=digest,script=script,script_sha256=r['script_sha256'])
        for z in r['rows']:
            d=w/tag/z['cell']
            for file,k in [('oracle.s','source_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')]:require(sha(d/file)==z[k],'guest artifact '+file)
            for i,h in enumerate(z['objects']):require(sha(d/('%d.dobj'%i))==h,'object')
            if not z['negative']:
                require(sha(d/'watch.log')==z['watch_sha256'],'watch')
                require(len(z['vector_indices'])==len(z['groups'])==z['intervals'] and sum(map(len,z['groups']))==z['requests'],'request extent')
            for i in z['indices']:
                key=(z['family'],z['profile'],i);x=contexts[key]
                require(key in gaps,'not a residual context')
                seq=Path(v510['work'])/'dynamic-v500'/key[0]/key[1]/('seq-%03d.s'%i)
                require(sha(seq)==x['sequence_sha256'],'current sequence')
                x['guests'].append(dict(report=tag,cell=z['cell'],negative=z['negative']))
                if z['negative']:continue
                require(key not in joined,'duplicate');joined.add(key);families[key[0]]+=1
                ix=[j for j,k in enumerate(z['vector_indices']) if k==i];require(ix,'interval join')
                x['current_ordered_request_evidence']=dict(report=tag,cell=z['cell'],interval_indices=ix,requests_scope='ordered watched data/slot words only, no instruction/literal/scratch trace claim',timing_qualified=False)
                if tag=='raw-signed-v532':
                    x['raw_hi_contract']='18-bit machine sign extension of a right-justified 16-bit value; typed C exact16 conversion separate'
                    x['raw_execution_gap_resolved']=x.pop('execution_gap')
        totals.update({k:r[k] for k in ('contexts','intervals','requests','positive_checks','model_runs','negative_model_runs')})
    require(joined==gaps,'residual extent')
    gc=sum(any(not g['negative'] for g in c.get('guests',[])) for c in contexts.values())
    rc=sum(bool(c.get('current_ordered_request_evidence')) for c in contexts.values())
    require((gc,rc)==(4432,4306),'current context totals')
    missing=Counter(c['family'] for c in contexts.values() if not c.get('current_ordered_request_evidence'))
    for r in a['rows']:
        require(not r['qualification_complete'],'premature acceptance')
        if r['group']=='dynamic':
            codes=set(r['current_codes']);members=[c for c in contexts.values() if c['code'] in codes]
            r['current_guest_contexts']=sum(any(not g['negative'] for g in c.get('guests',[])) for c in members)
            r['current_ordered_request_contexts']=sum(bool(c.get('current_ordered_request_evidence')) for c in members)
    a.update(schema='gcc-pdp6-residual-context-v535',prior_acceptance_sha256=q['sha256'],residual_reports=reports,residual_family_contexts=dict(families),residual_totals=dict(totals),dynamic_guest_contexts=gc,ordered_request_contexts=rc,remaining_direct_guest_contexts=0,remaining_direct_request_contexts=4432-rc,remaining_request_families=dict(missing),signed_store_typed_context_gap=0,typed_exact16_scope='raw HI fragment checks complete; numeric C exact16 pointer defect separately tracked, not qualified by this V489 report',qualification_complete=False,full_context_complete=False,release_ready=False,script_sha256=sha(__file__))
    bind()
    with arg.output.open('x') as out:json.dump(a,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',len(a['rows']),'obligations',gc,'guest contexts',rc,'request contexts',dict(totals),'request gaps',dict(missing),flush=True)
if __name__=='__main__':main()
