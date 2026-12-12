#!/usr/bin/env python3
"""Map the complete original G2/G5 work queue to installed v322.

This is source and generated-code identity, not proof of operand contexts,
semantic reachability, request order, timing or qualification closure.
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
 'PDP6-GCC-CONTEXT-REBIND-20261208-V309.json':'c232c80a72d7d97d32d4be7ea49977e3da91e7d8a2bc3e78d53429b9e91210fd',
 'PDP6-GCC-COMBINED-REPAIR-20261208-V322.json':'7514154c1dc11c09669674123834b8bb74754cddb150de10ee500a7169002e9e',
 'PDP6-GCC-DYNAMIC-COVERAGE-LEDGER-20261208-V321.json':'65563b6c3da5b82c5fc46288952a6e911a5a4ea8ccbe65140d99a98f0ce299d1',
 'PDP6-GCC-NATURAL-ANNOTATION-REBIND-20261207-V305.json':'0fc52256af89a2b5af7fc60a26f08655b229b41b027aca1b6582617b2d828244',
}
REPAIRS={56,57,100,101,147,390}
LENGTH_ONLY={89,93,94,241,430}
CHANGED_MD=(REPAIRS-{56,57})|LENGTH_ONLY


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):return json.loads(Path(p).read_text())


def require(ok,message):
    if not ok:raise ValueError(message)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','build','inventory','output'):ap.add_argument('--'+key,type=Path,required=True)
    a=ap.parse_args();parents=[]
    for name,h in ANCHORS.items():require(sha(M/name)==h,'parent '+name);parents.append(load(M/name))
    p309,p322,p321,p305=parents
    def report(parent,name):
        f=Path(parent['private_work'])/name;require(sha(f)==parent['reports'][name],'report '+name);return load(f)
    old=report(p305,'inventory-v305.json');queue=report(p309,'source-v309.json');new=load(a.inventory);replay=report(p322,'replay-v322.json')
    require(sha(a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1')==sha(a.build/'cc1')==new['cc1_sha256']==p322['cc1_sha256']==replay['cc1_sha256'],'compiler')
    md=ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.md'
    for name,h in p322['source_sha256'].items():require(sha(md.parent/name)==h,'backend source '+name)
    for name,h in new['source_sha256'].items():require(sha(ROOT.parent/'pdp10-gcc'/name)==h,'inventory source '+name)
    for exe,file,field in (('genoutput','insn-output.c','generated_output_sha256'),('gencodes','insn-codes.h','generated_codes_sha256')):
        require(subprocess.check_output([a.build/exe,'pdp10.md'],cwd=md.parent)==(a.build/file).read_bytes() and sha(a.build/file)==new[field],'generated '+file)
    require(len(new['actual_cc1_states'])==len(new['profiles'])==64 and not new['unresolved_profile_atoms'] and len(new['negative_controls'])==3,'profile evidence')
    require(replay['all_pass'] and set(p322['repaired_codes'])==REPAIRS and p322['corrected_default_length_cases']==302,'v322 repair extent')
    require(sha(p321['report_path'])==p321['report_sha256'],'dynamic ledger');dynamic=load(p321['report_path']);dy={r['id']:r for r in dynamic['obligations']};require(len(dy)==121,'dynamic extent')
    od,nd=old['definitions'],new['definitions'];require(len(od)==len(nd)==630,'definition count')
    mapping={};codes=set();changes=[]
    for before,after in zip(od,nd):
        og,ng=before.get('generated',[]),after.get('generated',[])
        strip=lambda rows:[{k:v for k,v in g.items() if k!='name'} for g in rows]
        require(strip(og)==strip(ng),'generated structure '+before['id']);cs={g['code'] for g in ng};require(not codes&cs,'duplicate generated code');codes|=cs
        require(before['kind']==after['kind'] and before.get('operands')==after.get('operands'),'definition shape '+before['id'])
        if before['sha256']!=after['sha256']:
            require(len(cs)==1 and cs<=CHANGED_MD,'unreviewed definition change');c=next(iter(cs))
            require(before['id']==after['id'] or c==430,'unexpected renamed definition')
            if c in LENGTH_ONLY:require(before['guard']==after['guard'] and before['action']==after['action'],'length-only action change')
            changes.append(dict(code=c,old_id=before['id'],current_id=after['id'],old_sha256=before['sha256'],current_sha256=after['sha256'],kind='length_only' if c in LENGTH_ONLY else 'repaired_md'))
        else:require(before['id']==after['id'],'unchanged definition ID')
        mapping[before['id']]=after
    require(len(mapping)==630 and len(codes)==625 and {r['code'] for r in changes}==CHANGED_MD,'definition delta extent')
    obligations=[]
    for r in queue['obligations']:
        before=r['current_id'];n=mapping[before];cs=[g['code'] for g in n.get('generated',[])];require(r['current_codes']==cs,'obligation code mapping');q=dict(r);q.update(previous_id=before,previous_sha256=r['current_sha256'],current_id=n['id'],current_sha256=n['sha256'],qualification_complete=False,current_source_bound=True,current_context_bound=False)
        if r['id'] in dy:
            prior=dy[r['id']];require(prior['codes']==cs,'dynamic code mismatch');q['v321_bounded_state']=prior['state']
            if set(cs)&REPAIRS:q['v322_bounded_state']='REPAIR_EVIDENCE_AVAILABLE'
            elif set(cs)&LENGTH_ONLY:q['v322_bounded_state']='LENGTH_REPAIR_EVIDENCE_AVAILABLE'
            else:q['v322_bounded_state']='PRIOR_BOUNDED_EVIDENCE_REBIND_REQUIRED'
        else:q['v322_bounded_state']='SEMANTIC_OR_LOWERING_REBIND_REQUIRED'
        obligations.append(q)
    require(len(obligations)==508 and len({r['id'] for r in obligations})==508,'queue extent');kinds=Counter(r['kind'] for r in obligations);require(kinds=={'semantic':197,'semantic-residual':86,'dynamic':108,'dynamic-residual':13,'lowering':104},'queue groups')
    paths=[]
    for r in queue['static_paths']:
        n=mapping[r['definition']];require(r['definition_sha256']==n['sha256'] and r['code'] in [g['code'] for g in n.get('generated',[])],'static path identity');paths.append(dict(r,definition=n['id'],definition_sha256=n['sha256'],current_source_bound=True,current_observation=False))
    require(len(paths)==450 and len({r['id'] for r in paths})==450,'static path extent')
    expected={r['id']:(r['current_id'],r['current_sha256'],tuple(r['current_codes'])) for r in obligations}
    def check(rows):require(len(rows)==508 and len({r['id'] for r in rows})==508 and {r['id']:(r['current_id'],r['current_sha256'],tuple(r['current_codes'])) for r in rows}==expected,'queue identity')
    check(obligations)
    for bad in (obligations[:-1],obligations+[obligations[0]],[dict(obligations[0],current_sha256='0'*64)]+obligations[1:]):
        try:check(bad)
        except ValueError:pass
        else:raise ValueError('negative accepted')
    result=dict(schema='gcc-pdp6-source-inventory-v333',parent_sha256=ANCHORS,script_sha256=sha(__file__),inventory_sha256=sha(a.inventory),cc1_sha256=new['cc1_sha256'],definitions=630,generated_entries=625,profiles=64,changed_md=changes,printer_only_repairs=[56,57],unchanged_definitions=621,obligation_counts=dict(kinds),obligations=obligations,static_paths=paths,negative_controls=3,source_complete=False,cost_rebind_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('630 definitions, 625 codes, 508 obligations, 450 static paths mapped; no implicit closure')

if __name__=='__main__':main()
