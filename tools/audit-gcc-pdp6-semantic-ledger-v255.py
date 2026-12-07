#!/usr/bin/env python3
"""Bind the 283 original semantic obligations to 285 current paths.

Close only the 17 register/index-mask reductions with actual strict
recognition and independent execution. Keep timing and lowering open.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-indexed-mask-semantics-v255.py'))
sha,load,require=V['sha'],V['load'],V['require']
PARENT,ANCHOR,LIB=V['PARENT'],V['ANCHOR'],V['LIB']
ORIGIN=M/'PDP6-GCC-STATIC-LENGTH-FINAL-20261206-V233.json'
ORIGIN_SHA='598ee9d5c111d8e3e1282a366cf774f272d6b43a6c84198adde0303d60bd6d61'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();w=a.work
    require(sha(PARENT)==ANCHOR,'v254 anchor');p=load(PARENT)
    ancestry=dict(p['manifest_sha256'],**p['manifests'])
    for n,h in ancestry.items():require(sha(M/n)==h,'ancestry '+n)
    require(sha(ORIGIN)==ORIGIN_SHA,'v233 anchor')
    ancestry[ORIGIN.name]=ORIGIN_SHA
    o=load(ORIGIN)
    for n,h in o['manifests'].items():
        require(sha(M/n)==h,'v233 report '+n);ancestry[n]=h
    seq=load(M/'PDP6-GCC-STATIC-SEQUENCE-20261206-V233.json')
    old=[r for r in seq['paths'] if r['observed_events']==0 and r['words'] and not r['split_sentinel']]
    require(len(old)==283 and all(r['status']=='unobserved-template-context-review' for r in old),'historical obligations')
    require(p['static_context_review_required']==283 and p['static_candidate_coverage_complete']
            and len(p['static_witness_ledger'])==384,'parent scope')
    prefix=Path(p['private_prefix']);lib=prefix/LIB.parent;build=Path(p['compiler_build'])
    require(sha(lib/'cc1')==sha(build/'cc1')==p['cc1_sha256'],'compiler')
    for n,h in p['generated'].items():require(sha(build/n)==h,'generated '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    drift={}
    for n,h in p['source_sha256'].items():
        current=sha(ROOT.parent/n)
        if current==h:continue
        d=p['retained_source_drift'][n]
        require(d['retained_sha256']==h,'retained source '+n)
        if 'snapshot' in d:require(sha(d['snapshot'])==h,'snapshot '+n)
        else:
            repo,rel=n.split('/',1)
            raw=subprocess.check_output(['git','-C',ROOT.parent/repo,'show',d['commit']+':'+rel])
            require(hashlib.sha256(raw).hexdigest()==h,'commit '+n)
        drift[n]=dict(d,current_sha256=current)
    inv=load(M/'PDP6-GCC-MD-INVENTORY-20261207-V252.json')
    require(inv['cc1_sha256']==p['cc1_sha256'],'inventory')
    defs={g['code']:d for d in inv['definitions'] for g in d.get('generated',[]) if g['code'] in V['SPEC']}
    require(set(defs)==set(V['SPEC']),'proof definition domain')
    m=load(w/'masks-v255.json');c=load(w/'constraints-v255.json')
    reports={}
    scripts={}
    for tag,r,script,fn in (
      ('INDEXED-MASK-SEMANTICS',m,'test-gcc-pdp6-indexed-mask-semantics-v255.py','masks-v255.json'),
      ('INDEXED-MASK-CONSTRAINTS',c,'test-gcc-pdp6-indexed-mask-constraints-v255.py','constraints-v255.json')):
        s='tools/'+script
        require(r['parent_sha256']==ANCHOR and r['cc1_sha256']==p['cc1_sha256']
                and r['script_sha256']==sha(ROOT/s) and not r['source_complete'] and not r['deployment_ready'],'report '+tag)
        name='PDP6-GCC-'+tag+'-20261207-V255.json'
        reports[name]=sha(w/fn);scripts[s]=sha(ROOT/s)
    require(m['md_sha256']==p['source_sha256']['pdp10-gcc/gcc/config/pdp10/pdp10.md'],'MD proof identity')
    proofs={r['code']:r for r in m['proofs']}
    require(len(proofs)==len(m['proofs'])==17 and set(proofs)==set(defs),'proof set')
    for code,d in defs.items():
        r=proofs[code]
        want=V['prove'](d,code,V['MD']['parse'](d['source'])[0][2][0])
        require(r['definition_sha256']==d['sha256'] and r['id']==d['alternatives'][0]['id']
                and r['alternative']==0 and json.loads(json.dumps(want))=={k:r[k] for k in want},'proof replay')
    require(len(m['profiles'])==4 and len(m['rows'])==235 and all(r['printer_cases']==235 for r in m['profiles']),'printer set')
    for r in m['profiles']:
        d=w/'masks-v255'/r['profile']
        for f,k in (('printer.s','printer_sha256'),('probe.dobj','object_sha256'),('probe.gdb','script_sha256'),('seed.s','seed_sha256')):
            require(sha(d/f)==r[k],'printer artifact '+r['profile']+' '+f)
    require(c['positive_controls']==68 and c['negative_controls']==176 and len(c['profiles'])==4,'strict controls')
    for r in c['profiles']:
        d=w/'constraints-v255'/r['profile']
        for f,k in (('probe.gdb','script_sha256'),('seed.s','seed_sha256'),('gdb.log','log_sha256')):
            require(sha(d/f)==r[k],'constraint artifact')
        require(len(r['observed'])==len(c['rows'])==61,'constraint domain')
        for i,(got,q) in enumerate(zip(r['observed'],c['rows'])):
            require(got[0]==i and (got[1]==q['code'] and got[2]==1 and got[3]==0)==(q['kind']=='valid'),'constraint expectation')
    require(m['guest_runs']==2*len(m['guests']) and m['positive_checks']==2*sum(g['checks'] for g in m['guests'] if not g['negative']),'guest totals')
    require({g['code'] for g in m['guests'] if not g['negative']}==set(proofs),'guest code set')
    for g in m['guests']:
        d=w/'masks-v255'/g['cell']
        require(sha(d/'oracle.s')==g['source_sha256'] and [sha(d/('%d.dobj'%i)) for i in range(2)]==g['objects'],'guest inputs '+g['cell'])
        for f,k in (('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):
            require(sha(d/f)==g[k],'guest artifact '+g['cell'])
        require(g['expected']==([1,1] if g['negative'] else [0,0]),'guest expectation')
    # Bind original obligation IDs, not an arbitrary subtraction of the
    # number of new witnesses. Carry alternatives are the only expansion.
    cur={r['id']:r for r in p['static_witness_ledger']}
    carry=load(M/'PDP6-GCC-CARRY-OVERLAP-AUDIT-20261207-V248.json')
    carry_map={d['old_id']+'/alt0':[r['id'] for r in d['alternatives']] for d in carry['changed_definitions'] if d['code'] in (135,136)}
    ledger=[];seen=set()
    proof_name='PDP6-GCC-INDEXED-MASK-SEMANTICS-20261207-V255.json'
    ctrl_name='PDP6-GCC-INDEXED-MASK-CONSTRAINTS-20261207-V255.json'
    for r in old:
        ids=carry_map.get(r['id'],[r['id']])
        paths=[]
        for n in ids:
            q=cur[n]
            require(q['code']==r['code'] and n not in seen,'path mapping '+n)
            seen.add(n)
            done=q['code'] in proofs
            if done:require(proofs[q['code']]['id']==n,'semantic proof path')
            paths.append(dict(id=n,code=q['code'],alternative=q['alternative'],
                definition_sha256=q['definition_sha256'],candidate_witness=q['evidence_report'],
                candidate_witness_sha256=q['evidence_sha256'],
                semantic_state='reviewed-bounded-register-word-equivalence' if done else 'open',
                semantic_report=proof_name if done else None,
                semantic_report_sha256=reports[proof_name] if done else None,
                constraints_report=ctrl_name if done else None,
                constraints_report_sha256=reports[ctrl_name] if done else None,
                timing_state='open',lowering_state='separate-review'))
        ledger.append(dict(original_id=r['id'],original_code=r['code'],paths=paths,
                           semantic_complete=all(x['semantic_state']!='open' for x in paths)))
    require(len(seen)==285 and sum(len(r['paths'])==2 for r in ledger)==2,'285 current paths')
    require(len(ledger)==283 and sum(r['semantic_complete'] for r in ledger)==17,'semantic closure')
    # Preserve the original natural/split/zero classification separately.
    remainder=[dict(id=q['id'],code=q['code'],alternative=q['alternative'],
        definition_sha256=q['definition_sha256'],status=q['status'],
        semantic_state='not-in-v233-283-obligation-domain') for q in p['static_witness_ledger'] if q['id'] not in seen]
    require(len(remainder)==99,'remaining separate domain')
    expected={r['original_id']:r for r in ledger}
    def verify(rows):
        require(len(rows)==283 and len({r['original_id'] for r in rows})==283,'obligation cardinality')
        require({r['original_id']:r for r in rows}==expected,'obligation identity/closure')
    verify(ledger)
    for bad in (ledger[:-1],ledger+[ledger[0]],
                [dict(ledger[0],semantic_complete=True)]+ledger[1:],
                [dict(ledger[0],paths=[])]+ledger[1:]):
        try:verify(bad)
        except ValueError:pass
        else:raise ValueError('bad semantic ledger accepted')
    # A deliberately changed RTL operation must fail the algebraic proof.
    d=defs[256];tree=V['MD']['parse'](d['source'])[0][2][0]
    tree[2][0]='ior:SI'
    try:V['prove'](d,256,tree)
    except ValueError:pass
    else:raise ValueError('wrong RTL Boolean operation accepted')
    states=Counter(x['semantic_state'] for r in ledger for x in r['paths'])
    require(states=={'reviewed-bounded-register-word-equivalence':17,'open':268},'path states')
    result=dict(p,checkpoint='v255',schema='gcc-pdp6-semantic-ledger-v255',
        parent_sha256=ANCHOR,private_work=str(w),manifest_sha256=dict(ancestry,**{PARENT.name:ANCHOR}),
        manifests=reports,report_files={proof_name:'masks-v255.json',ctrl_name:'constraints-v255.json'},
        scripts_sha256=scripts,script_sha256=sha(__file__),retained_source_drift=drift,
        semantic_obligations_original=283,semantic_current_path_count=285,
        semantic_obligations_closed=17,semantic_current_paths_closed=17,
        static_context_review_required=266,semantic_current_paths_pending=268,
        semantic_ledger=ledger,semantic_separate_static_paths=remainder,
        semantic_ledger_negative_controls=5,semantic_bit_truth_checks=17*8,
        new_static_printer_cases=940,new_static_positive_checks=m['positive_checks'],
        new_guest_runs=m['guest_runs'],new_negative_guest_runs=2*sum(g['negative'] for g in m['guests']),
        strict_semantic_positive_controls=68,strict_semantic_negative_controls=176,
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 283 obligations / 285 current paths; 17 reviewed; 266 obligations / 268 paths open; five negative controls')


if __name__=='__main__':main()
