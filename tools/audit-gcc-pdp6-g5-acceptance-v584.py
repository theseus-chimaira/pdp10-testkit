#!/usr/bin/env python3
"""Consolidate bounded G5 source and form references for installed V570.
No new broad simulation; retain historical identities and scope limits.
G6/G7 and the full release gate remain separate.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-direct-policy-v574.py'))
sha,load,require=(V[k] for k in ('sha','load','require'))
ANCHORS={
 'V572':('PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json','e14c16ca7660a7f74e2dce038b1317cec7ff52f73849eaf5bd61d15586a096d4'),
 'V573':('PDP6-GCC-PHASE-G-POLICY-REVIEW-20261209-V573.json','3650b2aadb974b0a116da1049f54d88571583f50065de5610a690ee210f289e1'),
 'V574':('PDP6-GCC-PHASE-G-DIRECT-POLICY-20261209-V574.json','97afa42703d7aca4f7bf0661cbdc8f8cd04f9ae0798a80c376c6f7d31eb6ad72'),
 'V575':('PDP6-GCC-PHASE-G-REMAINING-POLICY-20261209-V575.json','b6d00cee62410374da1028f8aec4e1c1bb196595a03941415c498c57c6fd2a83'),
 'V576':('PDP6-GCC-PHASE-G-TAIL-POLICY-20261209-V576.json','bf6b8dc7eb1617a49eb2d634541749d2667c1eb2bb632f355d4a81169f018aa2'),
 'V577':('PDP6-GCC-PHASE-G-STATIC-APPLICABILITY-20261209-V577.json','16bb748cd6ef19b9126a5b7c817218ba2c88fdff0a9e8828bbfb74add1c62011'),
 'V580':('PDP6-GCC-PHASE-G-TIMING-POLICY-20261209-V580.json','f160672ee580f20930375760cc474773594108a8946e4318afa419ea9b806b39'),
 'V581':('PDP6-GCC-PHASE-G5-CONTROL-20261209-V581.json','0e9383bc74ff7147f3f68de3fc9e330f9f25fe5e4148ce6fbe742160b66498f2'),
 'V582':('PDP6-GCC-PHASE-G-RUNTIME-DELTA-20261209-V582.json','ea709ba64fac5bd724bb29deff38d4d1cef86350e4bb3e1dcb6d27785bdf56b4'),
 'V583':('PDP6-GCC-PHASE-G-RUNTIME-POLICY-20261209-V583.json','32866ca4aca3b2428fef97cb24e456cd2095416496ba6c09796cddca0569f357'),
 'V550':('PDP6-GCC-PHASE-G-CURRENT-FAMILY-PRODUCER-20261209-V550.json','e0b6b32ccc10973ec564efc75164ac4586d7b1596b2efa6168944df37c27d837'),
 'V557':('PDP6-GCC-PHASE-G-DYNAMIC-FAMILY-REBIND-20261209-V557.json','3c24793519f54c7f63650ceedea9506a318c70160f45d0e81372a8a780a27c0f'),
 'V345':('PDP6-GCC-PHASE-G-RUNTIME-FORMS-20261208-V345.json','24cb346b968a3acdadb681fda9da79891c56e62c8803f292f778a9291301a085'),
 'V347':('PDP6-GCC-PHASE-G-RUNTIME-LINKED-PRICE-20261208-V347.json','68494d03e71e11af80cf9e895ba58e832853ad341394992a0c47cb634e68eb09'),
 'V353':('PDP6-GCC-PHASE-G-POINTER-SIZE-20261208-V353.json','8f4f0f01a912c1a85eb70ee0d18b2cf42e345f209ca0c76c5625d1d4063cd35d'),
}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prefix',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    d={k:load(M/n,h) for k,(n,h) in ANCHORS.items()}
    dep=d['V572'];gcc=ROOT.parent/'pdp10-gcc';lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    for base,files in ((a.prefix,dep['installed_files']),(gcc,dep['source_sha256'])):
        for n,h in files.items():require(sha(base/n)==h,'identity '+n)
    for k in ('V550','V557'):
        for n,h in d[k]['installed_files'].items():
            if not n.endswith('/cc1'):require(dep['installed_files'][n]==h,'retained runtime identity '+n)
        for n,h in d[k]['source_sha256'].items():
            if n!='gcc/config/pdp10/pdp10.c':require(sha(gcc/n)==h,'retained source '+n)
    require(dep['corpus']['exact_target_objects']==1386,'cost-only source impact')
    ref=dep['corpus'];require(sha(ref['path'])==ref['sha256'],'V571 corpus')
    ref=dep['reports']['index-v567'];x=load(ref['path'],ref['sha256'])
    for n,r in x['v531_reports'].items():require(sha(r['path'])==r['sha256'],'current report '+n)
    invref=x['v531_reports']['inventory-v547'];inv=load(invref['path'],invref['sha256'])
    require(not inv['unresolved_profile_atoms'],'profile atoms')
    for n,h in inv['source_sha256'].items():
        if n!='gcc/config/pdp10/pdp10.c':require(sha(gcc/n)==h,'inventory source '+n)
    # Cost-only V570 changed the one admitted cost function. Keep old
    # compiler hashes on historical evidence; bind with V572.
    require(sha(dep['source_patch']['path'])==dep['source_patch']['sha256'],'cost patch')
    fl=dep['reports']['float-v568'];load(fl['path'],fl['sha256'])
    ledger=load(M/'PDP6-GCC-PRICE-LEDGER-20261206-V217.json',x['price_policy_ledger_sha256'])
    dyn={tuple(z['form']) for k in ('dynamic_sequence_evidence','dynamic_ap_sequence_evidence') for r in x[k].values() for z in r.get('instructions',[])}
    form_refs={tuple(r['form']):'V217' for r in ledger['forms'] if tuple(r['form']) in dyn}
    require(len(form_refs)==261,'historical exact forms')
    for k,states in [('V573',('BOUNDED_ALIAS_POLICY','BOUNDED_SHIFT_POLICY')),
                     ('V574',('BOUNDED_MODEL_PASS',)),
                     ('V575',('BOUNDED_POLICY_PASS','RETAINED_BOUNDED_POLICY')),
                     ('V576',('BOUNDED_POLICY_PASS','SEMANTIC_PASS_CONDITIONAL_TIMING'))]:
        for r in d[k]['forms']:
            if r['status'] in states:
                f=tuple(r['form'])
                require(f not in form_refs,'overlapping accounting '+str(f))
                ref='V580' if r['status']=='SEMANTIC_PASS_CONDITIONAL_TIMING' else k
                form_refs[f]=ref
    require(set(form_refs)==dyn and len(dyn)==553 and d['V580']['timing_tail_qualified'],'form extent')
    stat={r['id']:r for r in d['V577']['rows']}
    require(len(stat)==450 and not any(r['status']=='review-failure' for r in stat.values()),'static contracts')
    roots={r['id']:r for r in x['rows']}
    require(len(roots)==508,'obligation extent')
    rows=[];failures=[];preelim=set()
    for r in x['rows']:
        ident=r['id'];group=r['group'];row=dict(id=ident,group=group,definition_sha256=r['current_source_identity']['definition_sha256'])
        try:
            require(r['source_bound'],'unbound source')
            if group=='semantic':
                refs=r['v531_static_family_references']
                require(refs and all(q['original_id'] in stat for q in refs),'static reference')
                row.update(evidence='V577',paths=[q['original_id'] for q in refs],
                           historical_family=r['shared_bounded_family_reference']['original_manifest'])
            elif group=='lowering':
                q=r['current_generator_evidence']
                require(q in ('natural-v542','directed-v543','divmod-v546','abi-v545','KI10-only-DFSC-v543'),'lowering evidence')
                row.update(evidence=q,excluded=q=='KI10-only-DFSC-v543')
            elif group=='dynamic':
                q=r['v531_encoded_policy'];b=r['v531_bounded_family_evidence']
                require(b['kind'] in ('current-direct-context','exact-current-printer-and-image-rebind','current-elision-decision-and-natural-output'),'family')
                refs=set();context=q['contexts']
                if isinstance(context,list):
                    require(not q['unresolved_sequences'],'sequence gap')
                    for c in context:
                        h=c['sequence_sha256']
                        seq=x['dynamic_sequence_evidence'][h]
                        if seq['status']!='PASS_POLICY':
                            require(h in q.get('pre_elimination_sequences',[]) and c.get('elimination_witnesses'),'uneliminated prelink rejection')
                            preelim.add(h)
                            for wit in c['elimination_witnesses']:
                                seq2=x['dynamic_ap_sequence_evidence'][wit['sequence_sha256']]
                                require(seq2['status']=='PASS_POLICY','AP witness')
                                refs.update(tuple(z['form']) for z in seq2['instructions'])
                        else:refs.update(tuple(z['form']) for z in seq['instructions'])
                    require(refs<=set(form_refs),'missing form')
                else:
                    require(q['kind']=='elision-and-natural' and b['deleted']+b['retained']==b['decisions'],'elision policy')
                row.update(evidence=b['kind'],contexts=len(context) if isinstance(context,list) else context,
                           forms=[list(f) for f in sorted(refs)],cost_references=sorted({form_refs[f] for f in refs}))
            else:raise ValueError('unknown root group')
            row['status']='bounded-reference-reviewed'
        except Exception as e:
            row.update(status='UNRESOLVED',error=str(e));failures.append(row)
        rows.append(row)
    require(len(preelim)==12,'pre-elimination set')
    counts=Counter(r['classification'] for r in x['all_definition_references'])
    require(counts=={'candidate':533,'excluded':91,'metadata':6},'definition extent')
    for r in x['all_definition_references']:
        require(set(r['root_refs'])<=set(roots) and set(r['static_refs'])<=set(stat),'definition reference '+r['id'])
        if r['classification']=='candidate':
            require(r['root_refs'] or r['static_refs'] or r.get('floating_reference'),'candidate gap '+r['id'])
    nodata=Counter();watched=0
    for r in x['context_rows']:
        if r['status']!='PRINTER_OBSERVED':continue
        if r.get('current_ordered_request_evidence'):
            require(not r.get('data_request_policy'),'duplicate request disposition');watched+=1
        else:
            require(r.get('data_request_policy'),'missing request disposition')
            for z in x['dynamic_sequence_evidence'][r['sequence_sha256']]['instructions']:
                op=int(z['opcode'],8)
                require(not z['indirect'] and not z['relocation'] and
                        (op in (0o405,0o201) or (op==0o200 and not z['index'] and z['y']<16)),
                        'no-data-core admission')
                nodata[z['opcode']]+=1
    require(nodata=={'405':84,'200':48,'201':42} and watched==4306,'no-data counts')
    # Rebind eight changed runtime archives to the tested V353 candidates.
    rt=d['V582'];require(not rt['failures'] and len(rt['rows'])==8,'runtime delta')
    tested={r['archive']:r['candidate_sha256'] for r in d['V353']['archive_rows']}
    replaced={r['archive'] for r in rt['rows']}
    require(set(tested)==replaced,'runtime changed set')
    for r in rt['rows']:require(sha(lib/r['archive'])==r['sha256']==tested[r['archive']],'runtime candidate')
    for n,h in d['V345']['installed_sha256'].items():
        if n.endswith('.a') and n.startswith('lib/gcc-lib/') and n.split('3.2/',1)[1] not in replaced:
            require(sha(a.prefix/n)==h,'retained runtime archive '+n)
    oldmembers=[r for r in d['V345']['rows'] if r['archive'] not in replaced]
    require(len(oldmembers)+rt['members']==263,'runtime members')
    pending={tuple(f) for f in rt['unjoined_forms']}
    fresh={tuple(r['form']) for r in d['V583']['forms'] if r['status']=='BOUNDED_POLICY_PASS'}
    require(pending==fresh and len(fresh)==9,'runtime form gaps')
    known={tuple(f) for f,n in d['V345']['forms']}
    knownledger={tuple(r['form']) for r in ledger['forms']}
    knownlinked={tuple(r['form']) for r in d['V347']['form_joins']}
    runtime_refs=[]
    for f in sorted(tuple(f) for f in rt['new_forms']):
        refs=[k for k,s in [('V217',knownledger),('V347',knownlinked),('V583',fresh)] if f in s]
        if f in form_refs:refs.append(form_refs[f])
        require(refs,'new runtime form '+str(f))
        runtime_refs.append(dict(form=list(f),references=sorted(set(refs))))
    artifacts=d['V353']['artifact_sha256']
    for n,h in artifacts.items():require(sha(Path(d['V353']['work'])/n)==h,'optional caller artifact '+n)
    for n,h in d['V347']['tool_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'runtime tool '+n)
    g5=d['V581'];require(g5['passed']==g5['profiles']==16 and len(g5['requirements'])==9,'G5 matrix')
    for n,h in g5['source_sha256'].items():require(sha(ROOT/n)==h,'G5 source '+n)
    for n,h in g5['tool_sha256'].items():require(sha(a.prefix/'bin'/n)==h,'G5 tool '+n)
    for r in g5['rows']:
        q=Path(g5['work'])/r['profile']
        for n,k in [('test.s','assembly_sha256'),('test.dobj','object_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')]:
            require(sha(q/n)==r[k],'G5 artifact '+r['profile']+'/'+n)
    report=dict(schema='gcc-pdp6-g5-acceptance-v584',parents=ANCHORS,compiler_sha256=dep['compiler_sha256'],
                source_commit=dep['source_commit'],script_sha256=sha(__file__),rows=rows,failures=failures,
                root_counts=dict(Counter(r['group'] for r in rows)),definition_counts=dict(counts),
                dynamic_form_refs=[dict(form=list(f),reference=ref) for f,ref in sorted(form_refs.items())],
                direct_no_data_contexts=126,direct_watched_contexts=watched,static_paths=len(stat),
                runtime_members=263,runtime_changed_members=rt['members'],runtime_new_form_refs=runtime_refs,
                optional_caller_artifacts=len(artifacts),g5_requirements=g5['requirements'],g5_profiles=16,g5_model_runs=32,
                g5_control_flow_complete=True,bounded_g5_reference_review_complete=not failures,
                scope='PDP6/base G5 control-flow and enumerated bounded root/form-reference review. Not universal timing, arbitrary linked states, or full V54/G6/G7 release acceptance.',
                source_complete=False,full_phase_g_complete=False,release_ready=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('G5',report['g5_control_flow_complete'],'bounded review',report['bounded_g5_reference_review_complete'],
          'roots',report['root_counts'],'forms',len(form_refs),'runtime',report['runtime_members'],'failures',failures[:4],flush=True)

if __name__=='__main__':main()
