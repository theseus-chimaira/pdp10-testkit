#!/usr/bin/env python3
"""Index frozen Phase G obligations against bounded current evidence.

Final RTL counts are not lowering reachability, and absence from the
natural corpus is not an unsupported-path disposition. Never convert
an observation or a bounded oracle into a full acceptance flag.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
ANCHORS = {
    'PDP6-GCC-PHASE-G-DEPLOYMENT-20261208-V333.json': '334b2edfee1483eac858ab8a68c75eed9af8fc0001b4be2eaed1c4eb5f9b5f03',
    'PDP6-GCC-PHASE-G-STATIC-20261208-V334.json': '49d7eaa72011fd8f1144a2745a8f5f06b8eeded7e60ebaf1231bc82b0cd020a5',
    'PDP6-GCC-PHASE-G-DYNAMIC-20261208-V336.json': 'bcdaf30974cfd56788de84208e13decfea05c388de5de5d5f5625608fda33627',
    'PDP6-GCC-PHASE-G-NARROW-20261208-V341.json': 'cd04e2d190f152d16f73d4084e9c1fee919971f683f2a17f4cef22bd83a5a2fe',
    'PDP6-GCC-PHASE-G-RESIDUAL-20261208-V343.json': '44b94dc96b2002282117d8022ab6677fdd3b8b8dfc323a6533c70508490b0548',
    'PDP6-GCC-REBIND-FINAL-20261207-V261.json': 'a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986',
    'PDP6-GCC-PHASE-G-PRODUCER-LENGTH-20261208-V368.json': '7891d0b51fba5018e3dba92f9b45669dd27634f2bff86d8d93d859628d3b73e0',
    'PDP6-GCC-PHASE-G-CLEAN-CONTEXT-20261208-V364.json': '32337c783672fbc4c05d3fdf545520fd2c59f9c73eaeb9de27b2f7e1d40d41e5',
    'PDP6-GCC-PHASE-G-CORPUS-COST-20261208-V366.json': 'eef4b8ba1532b3774b495be7cf8e3ea0584d70e7451855a2324a3099163a71a4',
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prefix', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    reports = []
    for name, digest in ANCHORS.items():
        require(sha(M/name) == digest, name)
        reports.append(json.loads((M/name).read_text()))
    dep, static, dynamic, narrow, residual, hist, current, clean, cost = reports
    for k,h in clean['installed_sha256'].items():
        require(sha(a.prefix/k)==h,'install '+k)
    for k,h in clean['tool_sha256'].items():
        require(sha(a.prefix/'bin'/k)==h,'tool '+k)
    w=Path(clean['work'])
    require(sha(w/'prefix-v361/lib/gcc-lib/pdp10-dec-none/3.2/cc1')==current['candidate_cc1_sha256']==clean['candidate_cc1_sha256'],'candidate')
    for k,h in clean['generated_sha256'].items():
        require(sha(w/'build-v361/gcc'/k)==h,'generated '+k)
    inventory=Path(dep['work'])/'inventory-v333.json'
    require(sha(inventory)==dep['reports']['inventory-v333.json'],'inventory')
    inv=json.loads(inventory.read_text())
    defs={x['id']:x for x in inv['definitions']}
    require(dynamic['dynamic']['counts']=={'PASS':48} and clean['counts']['lowering_profiles']==130,'bounded domain extent')
    source=dep['source_rebind'];obligations=source['obligations']
    require(len(obligations)==len({x['id'] for x in obligations})==508,'obligation extent')
    nset=set(narrow['bounded_original_groups']);rest={x['original_id']:x for x in residual['groups']};old={x['original_id']:x for x in hist['semantic_ledger']}
    require(len(nset)==86 and len(rest)==197 and not nset&set(rest) and set(old)==nset|set(rest),'semantic extent')
    ann=Counter();length=Counter()
    for k,v in current['annotation_counts']:ann[tuple(k[:2])]+=v
    for k,v in current['length_counts']:length[tuple(k[:2])]+=v
    paths=defaultdict(list)
    for s in static['static_joins']['static_paths']:paths[s['definition']].append(s)
    require(sum(map(len,paths.values()))==450,'static extent')
    rows=[];counts=defaultdict(Counter)
    for x in obligations:
        kind=x['kind'];name=x['id'].split(':',1)[1];group='semantic' if kind.startswith('semantic') else 'dynamic' if kind.startswith('dynamic') else kind
        require(x['current_source_bound'] and defs[x['current_id']]['sha256']==x['current_sha256'],'source '+name)
        codes=set(x['current_codes']);static_paths=paths[x['current_id']]
        if group=='semantic':
            if name in rest:
                proof=rest[name];require(proof['current_sha256']==x['current_sha256'],'semantic source '+name);pkeys={(p['code'],p['alternative']) for p in proof['paths']};bounded='v343';dispositions=[p['disposition'] for p in proof['paths']]
            else:
                require(name in nset,'missing semantic '+name);pkeys={(p['code'],p['alternative']) for p in old[name]['paths']};require(all(p['definition_sha256']==x['current_sha256'] for p in old[name]['paths']),'narrow definition '+name);bounded='v341';dispositions=[]
            require(all(c in codes for c,_ in pkeys),'code map '+name)
        else:
            pkeys={p for p in set(ann)|set(length) if p[0] in codes};bounded='v336_domain' if group=='dynamic' else 'v364_domain';dispositions=[]
        nr=sum(ann[p] for p in pkeys);lr=sum(length[p] for p in pkeys)
        rows.append(dict(id=x['id'],group=group,current_id=x['current_id'],current_codes=sorted(codes),definition_sha256=x['current_sha256'],source_bound=True,bounded_evidence=bounded,semantic_path_dispositions=dispositions,final_annotation_observations=nr,final_length_observations=lr,observed_alternatives=[dict(code=c,alternative=b,annotations=ann[c,b],length_samples=length[c,b]) for c,b in sorted(pkeys)],static_path_observations=[dict(id=p['id'],disposition=p['observation_disposition']) for p in static_paths],remaining=x['original_obligations'],qualification_complete=False))
        counts[group].update(dict(total=1,with_final_annotation=int(nr>0),with_length_sample=int(lr>0),with_both=int(nr>0 and lr>0),with_static_path=int(bool(static_paths)),full_acceptance_open=1))
    require({k:v['total'] for k,v in counts.items()}=={'semantic':283,'dynamic':121,'lowering':104},'group totals')
    result=dict(schema='gcc-pdp6-phase-g-acceptance-index-v369',parent_sha256=ANCHORS,script_sha256=sha(__file__),candidate_cc1_sha256=clean['candidate_cc1_sha256'],rows=rows,counts={k:dict(v) for k,v in counts.items()},classification_changed=False,acceptance_complete=False,release_ready=False,limitations=['Final output observations do not prove all operands or intermediate lowering reachability.','Domain-level dynamic/lowering evidence is not an exact per-root oracle join.','No automatic disposition for unobserved paths.','Ordered requests and per-context timing require separate joins.'])
    with a.output.open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print(result['counts'])


if __name__=='__main__':main()
