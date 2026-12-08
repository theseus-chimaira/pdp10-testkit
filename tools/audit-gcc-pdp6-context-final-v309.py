#!/usr/bin/env python3
"""Join current printer, source and exact no-library image witnesses.

Retain the original G2 obligations, including retired paths. This is
a bounded observation ledger, not whole-context qualification.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
CC='61203e355aae2fe34b1d137d675de0dc5370b1d20ac2b24f9f9d448330ba1c3d'
PARENT='fa2f0646dc5ad6815d117945743d7c51d1c1db9ff01405255f95d0ecdecd79e5'
REPORTS={
 'source-v309.json':'audit-gcc-pdp6-source-reconcile-v309.py',
 'strict-v309.json':'audit-gcc-pdp6-strict-rebind-v309.py',
 'tail-v309.json':'audit-gcc-pdp6-static-tail-v309.py',
 'tail-evidence-v309.json':'audit-gcc-pdp6-static-tail-evidence-v309.py',
 'dynamic-v309.json':'audit-gcc-pdp6-dynamic-replay-v309.py',
 'focused-r2-v309.json':'audit-gcc-pdp6-focused-rebind-v309.py',
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args()
    require(sha(a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1')==CC,'compiler')
    require(sha(M/'PDP6-GCC-HOOK-DIVIDER-PRICE-20261207-V308.json')==PARENT,'parent')
    rs=[]
    for n,s in REPORTS.items():
        r=load(a.work/n)
        require(r['cc1_sha256']==CC and r['script_sha256']==sha(ROOT/'tools'/s),'report identity '+n)
        rs.append(r)
    source,strict,tail,evidence,dynamic,focused=rs
    require(source['definition_counts']=={'identical':616,'retired_literal_guard':4,'repaired_unsigned_range':10},'source extent')
    require(strict['counts']=={'PASS_EXACT':64} and strict['cases']==37952 and
            strict['object_identical']==58 and strict['retired_forced_printer_cases']==556,'strict extent')
    require(tail['exact_objects']==14 and not tail['missing'] and
            sum(tail['observations'].values())==976,'tail extent')
    require(evidence['replay_report_sha256']==sha(a.work/'tail-v309.json') and
            evidence['totals']['groups']==448 and evidence['totals']['model_runs']==896,'tail guests')
    require(dynamic['counts']=={'PASS':48} and dynamic['cases']==5104 and
            dynamic['rejects']==80 and dynamic['guest_counts']=={'RETAINED_IDENTITY':68},'dynamic extent')
    require(focused['counts']=={'PASS':8} and focused['cases']==1504 and
            focused['guest_counts']=={'RETAINED_IDENTITY':138},'focused extent')
    p=M/'PDP6-GCC-STATIC-SOURCE-REBIND-20261207-V295.json'
    require(sha(p)==source['anchors'][p.name],'strict baseline')
    old=load(p);ow=Path(old['private_work']);before={}
    for n in ('strict-v295.json','strict-r2-v295.json'):
        q=ow/n;require(sha(q)==old['reports'][n],'prior strict report')
        for r in load(q)['rows']:before[r['family'],r['profile']]=r
    current={}
    for r in strict['rows']:
        key=r['family'],r['profile'];q=before[key]
        require(q['status']=='PASS_EXACT' and r['cases']==q['cases'] and
                r['printer_sha256']==q['printer_sha256'] and
                r.get('object_sha256')==q.get('object_sha256'),'prior/current strict delta')
        d=a.work/'strict-v309'/key[0]/key[1]
        require(sha(d/'printer.s')==r['printer_sha256'] and sha(d/'gdb.log')==r['log_sha256'],'current printer artifacts')
        if r['object_identical'] is True:
            require(sha(d/'probe.dobj')==r['object_sha256'],'current object')
        current[':'.join(key)]=r
    require(len(current)==len(before)==64,'profile identity')
    fkeys={r['family']+':'+r['profile']:r for r in focused['rows']}
    require(len(fkeys)==8,'focused domain')
    p=M/'PDP6-GCC-NATURAL-ANNOTATION-REBIND-20261207-V305.json'
    require(sha(p)==source['anchors'][p.name],'natural baseline')
    n=load(p);q=Path(n['private_work'])/'rebind-v305.json'
    require(sha(q)==n['reports'][q.name],'natural report')
    naturals={x['cell'] for x in load(q)['rows'] if x['status']=='RETAINED_IDENTITY'}
    require(len(naturals)==924 and n['natural_annotation_rebind_complete'],'natural identity')
    paths=[];statuses=Counter()
    for r in source['static_paths']:
        q=dict(r);id=q['id']
        if q['v301_state']=='retired_literal_guard':
            q['observation_disposition']='retired_not_reachable'
            q['current_observation']=False
        elif not q['prior_observation']:
            require(q['historical_disposition'] in ('zero-output','split-only'),'source disposition')
            q['observation_disposition']='source_disposition'
        else:
            require(set(q['strict_observations'])<=set(current),'strict join')
            require(set(q['natural_observations'])<=naturals,'natural join')
            require(set(q['focused_observations'])<=set(fkeys),'focused join')
            require(q['strict_observations'] or q['natural_observations'] or
                    q['focused_observations'] or id in tail['observations'],'missing path observation')
            q['current_observation']=True
            q['observation_disposition']='bounded_current_observation'
            if id in tail['observations']:q['tail_observations_v309']=tail['observations'][id]
        require(not q['qualification_complete'],'implicit closure')
        statuses[q['observation_disposition']]+=1;paths.append(q)
    require(statuses=={'bounded_current_observation':441,'retired_not_reachable':4,'source_disposition':5},'static disposition')
    obligations=source['obligations'];dy=Counter()
    for q in obligations:
        if q['kind'].startswith('dynamic'):
            old=bool(q.get('current_bounded_printer_rebind') or q.get('length_or_elision_rebind') or q.get('stack_address_bounded_review'))
            repaired=q['v301_state']=='repaired_bounded_semantics'
            require(not (old and repaired),'duplicate dynamic credit')
            q['v301_bounded_evidence']=old or repaired
            if old:q['v301_evidence_kind']='exact_replayed_prior_bounded_context'
            elif repaired:q['v301_evidence_kind']='fresh_v301_repair_guest'
            else:q['v301_evidence_kind']='pending'
            dy[q['v301_evidence_kind']]+=1
        require(not q['qualification_complete'],'implicit root closure')
    require(dy=={'exact_replayed_prior_bounded_context':28,'fresh_v301_repair_guest':10,'pending':83},'dynamic join')
    result=dict(schema='gcc-pdp6-context-final-v309',parent_sha256=PARENT,
                cc1_sha256=CC,script_sha256=sha(__file__),reports={n:sha(a.work/n) for n in REPORTS},
                static_dispositions=dict(statuses),dynamic_dispositions=dict(dy),
                static_paths=paths,obligations=obligations,
                strict_profiles=64,strict_cases=37952,forced_retired_cases=556,
                tail_profiles=14,tail_cases=976,focused_profiles=8,focused_cases=1504,
                dynamic_profiles=48,dynamic_cases=5104,rejected_dynamic=80,
                retained_guest_groups=448+68+138,retained_model_runs=896+136+276,
                fresh_model_runs=0,static_observation_rebind_complete=True,
                static_context_rebind_complete=False,dynamic_context_rebind_complete=False,
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',dict(statuses),dict(dy),result['retained_model_runs'],'retained model runs')


if __name__=='__main__':main()
