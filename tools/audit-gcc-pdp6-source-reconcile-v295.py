#!/usr/bin/env python3
"""Reconcile the historical static ledger and finite v279 source queue.

Source identity is not a semantic/producer/cost requalification. Every
original obligation is preserved even if its MD definition was repaired.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
OLD='a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986'
NEW='5d0f93bc48f1ccc4708bc57745211a5d7998b6acf1993aff1774084aaecdf94f'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-strict-rebind-v295.py'))
sha,load,require=(V[k] for k in ('sha','load','require'))
CHANGES={
 'define_insn:HRRZ':284,'define_insn:*extv_reg':285,
 'define_insn:*extv_mem':285,'define_insn:*extv_memsi':285,
 'define_insn:pdp10_blt_setup':282,'define_insn:*movdi':286,
 'define_insn:zero_extendqisi2':284,'define_insn:zero_extendhisi2':284,
 'define_insn:zero_extendsi':284,'define_insn:*extendqisi2':284,
 'define_insn:extendhisi2':284,'define_insn:sign_extendsi':284,
 'define_insn:c774713f9c424df1':287,
}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('coverage','inventory','prefix','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args()
    f=M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json'
    p=M/'PDP6-GCC-ILDB-CARRY-20261207-V294.json'
    sm=M/'PDP6-GCC-COVERAGE-SMALL-20261207-V280.json'
    require(sha(f)==OLD and sha(p)==NEW and sha(sm)==V['SMALL'],'manifest anchors')
    old,par,small=load(f),load(p),load(sm)
    require(sha(a.inventory)==V['NEW_MD'] and sha(a.coverage/'current-md-v279.json')==V['OLD_MD'],'MD inventories')
    require(sha(a.coverage/'artifact-hashes-v279.jsonl')==V['OLD_INDEX'],'artifact index')
    index={r['path']:r['sha256'] for r in map(json.loads,(a.coverage/'artifact-hashes-v279.jsonl').open())}
    for n in ('queue-v279.jsonl','coverage-ledger-v279.jsonl'):require(sha(a.coverage/n)==index[n],'queue identity '+n)
    inv=load(a.inventory)
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc)==inv['cc1_sha256']==par['cc1_sha256'],'compiler')
    md=ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.md'
    require(sha(md)==inv['md_sha256'],'current MD')
    defs={d['id']:d for d in inv['definitions']}
    prior={d['id']:d for d in load(a.coverage/'current-md-v279.json')['definitions']}
    require(len(defs)==len(prior)==630,'definition count')
    mappings={}
    for x in small['source_mappings']:
        u,v=x['old_id'],x['new_id']
        require(defs[v]['sha256']==x['new_sha256'],'v280 successor')
        mappings[u]=v
    # Pattern 30 changed in v287; preserve the exact RTL and guard.
    u,v='define_insn:f673a5ec2698048b','define_insn:c774713f9c424df1'
    parser=runpy.run_path(str(ROOT/'tools/inventory-gcc-pdp6-md-v122.py'))
    x,y=parser['parse'](prior[u]['source'])[0],parser['parse'](defs[v]['source'])[0]
    require(x[0:4]==y[0:4] and prior[u]['guard']==defs[v]['guard'],'pattern 30 RTL')
    require(any(g['code']==30 for g in defs[v]['generated']),'pattern 30 code')
    mf=M/'PDP6-GCC-MEMORY-EXTRACT-LENGTH-20261207-V287.json'
    require(sha(mf)=='c22aa9014643ae2fa24df41b531de5abd300f02cab6b1ae4819f2b4c23108e64','v287 anchor')
    require(load(mf)['source_delta']['pdp10.md']['new']==sha(md),'v287 MD')
    mappings[u]=v
    queue=[r for r in map(json.loads,(a.coverage/'queue-v279.jsonl').open())
           if r['kind'] in ('dynamic','dynamic-residual','semantic','semantic-residual','lowering')]
    counts=Counter(r['kind'] for r in queue)
    require(counts=={'dynamic':108,'dynamic-residual':13,'semantic':197,'semantic-residual':86,'lowering':104},'queue domain')
    ledger={r['id']:r for r in map(json.loads,(a.coverage/'coverage-ledger-v279.jsonl').open())}
    obligations=[];states=Counter()
    for r in queue:
        prev=r.get('current')
        k=prev['id'] if prev else r['id'].split(':',1)[1].split('/')[0]
        d=defs[mappings.get(k,k)]
        state='successor' if k!=d['id'] else 'definition-changed' if prev and prev['sha256']!=d['sha256'] else 'exact'
        if state=='exact':require(prev and prev['sha256']==d['sha256'],'exact source')
        if state=='definition-changed':require(d['id'] in CHANGES,'unexpected definition change')
        states[r['kind'],state]+=1
        obligations.append(dict(id=r['id'],kind=r['kind'],old_id=k,
                                old_sha256=prev['sha256'] if prev else None,
                                current_id=d['id'],current_sha256=d['sha256'],
                                current_codes=[g['code'] for g in d.get('generated',[])],
                                state=state,repair_checkpoint=CHANGES.get(d['id'],280 if state=='successor' else None),
                                original_obligations=ledger[r['id']]['unresolved_obligations'],
                                qualification_complete=False))
    require(len(obligations)==508,'obligation extent')
    hist={r['id']:r for r in old['static_witness_ledger']}
    require(len(hist)==384,'historical static ledger')
    current={}
    for d in defs.values():
        if d['classification']!='candidate':continue
        for g in d.get('generated',[]):
            if g['output_format'] not in (1,2):continue
            for alt in d.get('alternatives',[]):
                require(alt['id'] not in current,'duplicate static path')
                current[alt['id']]=(d,g,alt)
    require(len(current)==450,'current static ledger')
    historical={}
    for k,r in hist.items():
        name=r['evidence_report'];require(sha(M/name)==r['evidence_sha256'],'historical witness '+name)
        d=r['definition']
        n=mappings.get(d,d)+k[len(d):]
        require(n in current and n not in historical,'historical path mapping')
        if k==n:
            x,g,alt=current[n]
            require(x['sha256']==r['definition_sha256'] and alt['constraints']==r['constraints'],'unchanged definition/constraints')
        historical[n]=r
    fresh=[]
    for n,(d,g,alt) in sorted(current.items()):
        h=historical.get(n)
        state='new' if h is None else 'exact' if h['id']==n else 'successor'
        fresh.append(dict(id=n,code=g['code'],alternative=alt['index'],definition=d['id'],
                          definition_sha256=d['sha256'],constraints=alt['constraints'],
                          state=state,historical_path=h['id'] if h else None,
                          historical_evidence=h['evidence_report'] if h else None,
                          historical_evidence_sha256=h['evidence_sha256'] if h else None,
                          historical_disposition=h['status'] if h else None,
                          replay_family=h['replay_family'] if h else None,
                          required_rebind='historical-source-and-context' if h else 'v265/v266-focused-context',
                          qualification_complete=False))
    c=Counter(r['state'] for r in fresh)
    require(c=={'exact':382,'successor':2,'new':66},'static delta')
    # Negative controls for omission, duplication, and changed source ID.
    expected={r['id']:(r['definition_sha256'],r['code'],r['alternative']) for r in fresh}
    def check(rows):
        require(len(rows)==len(expected) and len({r['id'] for r in rows})==len(expected),'static extent')
        require({r['id']:(r['definition_sha256'],r['code'],r['alternative']) for r in rows}==expected,'static identity')
    check(fresh)
    for bad in (fresh[:-1],fresh+[fresh[0]],[dict(fresh[0],definition_sha256='0'*64)]+fresh[1:]):
        try:check(bad)
        except ValueError:pass
        else:raise ValueError('negative accepted')
    result=dict(schema='gcc-pdp6-source-reconcile-v295',parent_sha256=NEW,
                historical_sha256=OLD,cc1_sha256=sha(cc),script_sha256=sha(__file__),
                inventory_sha256=sha(a.inventory),source_counts=dict(c),
                obligation_counts=dict(counts),obligation_states=[dict(kind=k,state=s,count=n) for (k,s),n in sorted(states.items())],
                obligations=obligations,static_paths=fresh,negative_controls=3,
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 450 static source paths, 508 historical obligations;',dict(c),dict(states))


if __name__=='__main__':main()
