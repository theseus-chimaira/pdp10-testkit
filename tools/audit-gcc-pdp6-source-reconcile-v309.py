#!/usr/bin/env python3
"""Preserve original G2 obligations through the v301 source repair.

Retired IMUL templates remain in the historical ledger, not the
reachable static domain. A source mapping is not context closure.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
ANCHORS={
 'PDP6-GCC-ANNOTATION-PRODUCER-20261207-V289.json':'0a2c069e957a2d5f5534da44ee2c7e06190f5b14604b26cb0cafaf2906ecfb2a',
 'PDP6-GCC-STATIC-SOURCE-REBIND-20261207-V295.json':'c1080c0d9f03018dd574a0b00b0712116c675186375f32a66edfc0e94a0bda3b',
 'PDP6-GCC-STATIC-TAIL-REBIND-20261207-V296.json':'ff61441e0c74eed65d719a1082c19e5930b5206e44feef8cc1abf8649901c704',
 'PDP6-GCC-DYNAMIC-LENGTH-STACK-20261207-V298.json':'647322e0c0c8192952b840775f9d9485c1f9d899158836903384f99ee38385ac',
 'PDP6-GCC-V300-FAILURE-REPAIR-20261207-V303.json':'30ea36876a291acc59e47ee35ee578a52dec11daace6aa08f3933f43c2451055',
 'PDP6-GCC-NATURAL-ANNOTATION-REBIND-20261207-V305.json':'0fc52256af89a2b5af7fc60a26f08655b229b41b027aca1b6582617b2d828244',
}
RANGE=set(range(20,30))
RETIRED=set(range(168,172))


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','build','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args()
    parents=[]
    for n,h in ANCHORS.items():
        require(sha(M/n)==h,'parent '+n)
        parents.append(load(M/n))
    p289,p295,p296,p298,p303,p305=parents
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc)==sha(a.build/'cc1')==p303['cc1_sha256']==p305['cc1_sha256'],'compiler')
    md=ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.md'
    def report(parent,n):
        p=Path(parent['private_work'])/n
        require(sha(p)==parent['reports'][n],'report '+n)
        return load(p)
    p=Path(p289['private_work'])/'annotation-r2-v289/inventory-v289.json'
    require(sha(p)=='c9c0315b61d716b44349103650ac425b79a154c22e6f6a4debad647875ad793c','old inventory')
    old=load(p)
    new=report(p305,'inventory-v305.json')
    require(sha(md)==new['md_sha256']==p303['source_sha256']['pdp10.md'],'current MD')
    for exe,file in (('genoutput','insn-output.c'),('gencodes','insn-codes.h')):
        require(subprocess.check_output([a.build/exe,'pdp10.md'],cwd=md.parent)==(a.build/file).read_bytes(),'regenerated '+file)
    require(sha(a.build/'insn-output.c')==new['generated_sha256'],'inventory generated')
    for n,h in p303['source_sha256'].items():require(sha(md.parent/n)==h,'source '+n)
    od={r['id']:r for r in old['definitions']};nd={r['id']:r for r in new['definitions']}
    require(len(od)==len(nd)==630 and set(od)==set(nd),'definition domain')
    changes=[];classes=Counter();codes={}
    for id,n in nd.items():
        o=od[id]
        og=o.get('generated',[]);ng=n.get('generated',[])
        require([{k:v for k,v in g.items() if k!='name'} for g in og]==
                [{k:v for k,v in g.items() if k!='name'} for g in ng],'generated structure '+id)
        for g in ng:
            require(g['code'] not in codes,'duplicate generated code');codes[g['code']]=n
        if n['sha256']==o['sha256']:
            require(all(n[k]==o[k] for k in n if k not in ('line','generated')),'unchanged definition metadata '+id)
            classes['identical']+=1
            continue
        require(len(ng)==1,'changed definition extent')
        c=ng[0]['code']
        require(n['operands']==o['operands'],'changed operands')
        if c in RETIRED:
            require(n['guard']=='0' and n['classification']=='excluded' and
                    set(n['profiles'].values())=={'excluded'},'retired guard '+id)
            state='retired_literal_guard'
        else:
            require(c in RANGE and n['guard']==o['guard'],'unexpected MD delta')
            state='repaired_unsigned_range'
        classes[state]+=1
        changes.append(dict(id=id,code=c,state=state,old_sha256=o['sha256'],new_sha256=n['sha256']))
    require(len(codes)==625 and classes=={'identical':616,'retired_literal_guard':4,'repaired_unsigned_range':10},'inventory delta')
    # Bind the actual repair evidence, not just the changed MD text.
    r=report(p303,'replay-r3-v301.json')
    final=report(p303,'final-v303.json')
    require(r['counts']=={'PASS':291} and final['fresh_guest_groups']==406,'repair extent')
    range_groups={}
    for row in r['results']:
        if row['phase']!='range':continue
        require(row['status']=='PASS' and len(row['models'])==2 and all(m['status']=='PASS' and m['actual']==m['expected'] for m in row['models']),'range result')
        c=row['row']['code']
        require(c in RANGE,'range code')
        range_groups.setdefault(c,[]).append(row['id'])
    require(set(range_groups)==RANGE and sum(map(len,range_groups.values()))==196,'range domain')
    rej=next(x for x in r['results'] if x['id']=='imul-rejection')
    log=Path(p303['private_work'])/'replay-r3-v301/imul-rejection/gdb.log'
    require(sha(log)==rej['log_sha256'] and sum(l.startswith('REJECT ') for l in log.read_text().splitlines())==8,'recognition negatives')
    src=report(p295,'source-v295.json')
    dynamic=report(p298,'dynamic-ledger-v298.json')
    dy={r['id']:r for r in dynamic['obligations']}
    obligations=[];states=Counter()
    for r in src['obligations']:
        q=dict(dy.get(r['id'],r))
        id=q['current_id'];n=nd[id]
        require(q['current_sha256']==od[id]['sha256'],'historical source identity')
        require(q['current_codes']==[g['code'] for g in n.get('generated',[])],'generated obligation identity')
        q['previous_sha256']=q['current_sha256'];q['current_sha256']=n['sha256']
        c=q['current_codes'][0] if len(q['current_codes'])==1 else None
        if c in RANGE:
            q.update(v301_state='repaired_bounded_semantics',v301_repair_groups=range_groups[c],
                     v301_remaining=['ordered requests and per-context timing','remaining producer and allocation contexts'])
        elif c in RETIRED:
            q.update(v301_state='retired_literal_guard',v301_repair_groups=['imul-rejection'],
                     v301_remaining=['retain historical obligation; verify exact MUL lowering in reachable producer contexts'])
        else:q['v301_state']='unchanged_definition'
        require(not q['qualification_complete'],'implicit closure')
        states[q['v301_state']]+=1;obligations.append(q)
    require(len(obligations)==508 and states=={'unchanged_definition':494,'repaired_bounded_semantics':10,'retired_literal_guard':4},'obligation delta')
    static=report(p296,'static-ledger-v296.json')['paths'];paths=[]
    for r in static:
        q=dict(r);d=nd[q['definition']]
        require(q['definition_sha256']==od[q['definition']]['sha256'],'static identity')
        q['previous_definition_sha256']=q['definition_sha256'];q['definition_sha256']=d['sha256']
        q['v301_state']='retired_literal_guard' if q['code'] in RETIRED else 'unchanged_definition'
        # Source mapping alone is not a current observation. Subsequent
        # replay ledger records fresh observations and retained evidence.
        q['prior_observation']=q['current_observation']
        q['current_observation']=False
        if q['code'] in RETIRED:q['retirement_evidence']='v301 literal zero guard and eight recognizer negatives'
        paths.append(q)
    require(len(paths)==450 and sum(x['v301_state']=='retired_literal_guard' for x in paths)==4,'static extent')
    expected={q['id']:(q['current_id'],q['current_sha256'],tuple(q['current_codes'])) for q in obligations}
    def check(rows):
        require(len(rows)==508 and len({q['id'] for q in rows})==508,'queue extent')
        require({q['id']:(q['current_id'],q['current_sha256'],tuple(q['current_codes'])) for q in rows}==expected,'queue identity')
    check(obligations)
    for bad in (obligations[:-1],obligations+[obligations[0]],[dict(obligations[0],current_sha256='0'*64)]+obligations[1:]):
        try:check(bad)
        except ValueError:pass
        else:raise ValueError('negative accepted')
    result=dict(schema='gcc-pdp6-source-reconcile-v309',cc1_sha256=sha(cc),script_sha256=sha(__file__),
                anchors=ANCHORS,definition_counts=dict(classes),generated_entries=len(codes),
                changed_definitions=changes,obligation_counts=dict(states),obligations=obligations,
                static_paths=paths,negative_controls=3,source_complete=False,
                deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 630 definitions, 625 generated codes, 508 obligations, 450 historical static paths',flush=True)


if __name__=='__main__':main()
