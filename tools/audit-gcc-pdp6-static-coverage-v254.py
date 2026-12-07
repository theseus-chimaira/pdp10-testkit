#!/usr/bin/env python3
"""Source-bound static witness ledger for the unchanged v252 compiler.

Every current candidate static alternative has exactly one primary
witness classification. This is coverage, not complete RTL semantics
or timing qualification. Preserve explicit zero-output and split-only
states. Bind new execution artifacts and all historical report identities.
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
PARENT=M/'PDP6-GCC-REBIND-FINAL-20261207-V253.json'
ANCHOR='0e3329cb2b50eeff48329b48816e735fff8a464453bad05f3f1eab262b6add0f'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-rebind-partial-v249.py'))
sha,load,require=V['sha'],V['load'],V['require']


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();w=a.work
    require(sha(PARENT)==ANCHOR,'v253 anchor');p=load(PARENT)
    ancestry=dict(p['manifest_sha256'],**p['manifests'])
    for n,h in ancestry.items():require(sha(M/n)==h,'ancestry '+n)
    def bound(n):
        require(sha(M/n)==ancestry[n],'historical '+n);return load(M/n)
    prefix=Path(p['private_prefix']);lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    build=Path(p['compiler_build'])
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
            raw=subprocess.check_output(['git','-C',ROOT.parent/repo,'show',
                                        d['commit']+':'+rel])
            require(hashlib.sha256(raw).hexdigest()==h,'commit '+n)
        drift[n]=dict(d,current_sha256=current)
    require(p['static_witnesses_rebound']==358 and p['static_context_evidence_rebind_complete']
            and p['static_retained_witnesses_pending']==0,'parent coverage')
    inv=bound('PDP6-GCC-MD-INVENTORY-20261207-V252.json')
    require(inv['cc1_sha256']==p['cc1_sha256'],'current inventory')
    definitions={d['id']:d for d in inv['definitions']}
    domain={}
    for d in definitions.values():
        for g in d.get('generated',[]):
            if d['classification']!='candidate' or g['output_format'] not in (1,2):continue
            for alt in d['alternatives']:
                key=alt['id']
                require(key not in domain,'ambiguous static path '+key)
                domain[key]=(d,g,alt)
    require(len(domain)==384,'current static domain')
    hist=bound('PDP6-GCC-REBIND-AUDIT-20261206-V241.json')
    rows={r['id']:dict(r,evidence_checkpoint=241) for r in hist['static_paths']}
    require(len(rows)==382,'historical static domain')
    for version,tag,status in V['EXTENSIONS']:
        n=V['manifest'](tag,version)
        for x in bound(n)['paths']:
            r=rows[x['id']]
            require(r['status']=='unobserved-template-context-review' and r['code']==x['code'],'extension '+x['id'])
            r.update(status=status,evidence_checkpoint=version)
    carry=bound('PDP6-GCC-CARRY-OVERLAP-AUDIT-20261207-V248.json')
    for d in carry['changed_definitions']:
        olds=[n for n,r in rows.items() if r['code']==d['code']]
        require(len(olds)==1 and rows[olds[0]]['status']=='unobserved-template-context-review','old carry')
        del rows[olds[0]]
        current=definitions[d['new_id']]
        require(current['alternatives']==d['alternatives'],'carry alternatives')
        for alt in d['alternatives']:
            rows[alt['id']]=dict(id=alt['id'],code=d['code'],definition=d['new_id'],
                definition_sha256=current['sha256'],constraints=alt['constraints'],
                status='targeted-carry-regression-witness',evidence_checkpoint=248)
    xor=[r for r in rows.values() if r['code']==274]
    require(len(xor)==1 and xor[0]['status']=='unobserved-template-context-review','XOR path')
    d,g,alt=domain[xor[0]['id']]
    xor[0].update(definition_sha256=d['sha256'],constraints=alt['constraints'],
                  status='targeted-xordisi-regression-witness',evidence_checkpoint=252)
    for x in p['new_static_paths']:
        r=rows[x['id']]
        require(r['status']=='unobserved-template-context-review' and r['code']==x['code'],'pair path')
        r.update(status='synthetic-pair-arithmetic-guest-context',evidence_checkpoint=253)
    require(Counter(r['status'] for r in rows.values())==p['static_path_states'],'parent path state')
    require({k for k,r in rows.items() if r['status']=='unobserved-template-context-review'}==
            {r['id'] for r in p['static_work_queue']},'parent pending domain')
    static=bound('PDP6-GCC-STATIC-REPLAY-20261207-V253.json')
    matrices={x['family']:set(x['path_ids']) for x in static['matrices']}
    family={
        'synthetic-compare-sequence-guest-context':'compare',
        'synthetic-control-stack-printer-machine-context':'control',
        'synthetic-fp-printer-machine-context':'floating',
        'synthetic-logic-printer-machine-context':'logic',
        'synthetic-minmax-sequence-guest-context':'minmax',
        'synthetic-move-arith-printer-machine-context':'movement',
        'synthetic-printer-machine-context':'count',
        'synthetic-scalar-mask-printer-machine-context':'scalar',
        'synthetic-special-printer-machine-context':'special'}
    report_for={
        'natural-template-witness':'PDP6-GCC-ANNOTATED-REBIND-20261207-V253.json',
        'targeted-regression-witness':'PDP6-GCC-INDEX-RETAINED-20261207-V253.json',
        'synthetic-recognizer-printer-machine-context':'PDP6-GCC-INDEX-RETAINED-20261207-V253.json',
        'synthetic-div-literal-context':'PDP6-GCC-DIV-LITERAL-REBIND-20261207-V253.json',
        'targeted-carry-regression-witness':'PDP6-GCC-CARRY-REBIND-20261207-V253.json',
        'targeted-xordisi-regression-witness':'PDP6-GCC-XORDISI-OVERLAP-20261207-V252.json',
        'synthetic-pair-arithmetic-guest-context':'PDP6-GCC-PAIR-NEG-BIAS-20261207-V253.json',
        'zero-output':'PDP6-GCC-MD-INVENTORY-20261207-V252.json',
        'split-only':'PDP6-GCC-MD-INVENTORY-20261207-V252.json'}
    # The historical natural category is broader than the 924 annotated
    # corpus alone. Bind the historical path classification through the
    # full v253 rebind rather than claiming every path occurs in that grid.
    report_for['natural-template-witness']=PARENT.name
    ancestry[PARENT.name]=ANCHOR
    new_reports={};scripts={}
    counts=Counter()
    for tag,folder,script,expect,checks,runs,printer in (
        ('integer','integer-r5-v254','test-gcc-pdp6-integer-sequences-v254.py',15,9480,156,564),
        ('pointer','pointer-r4-v254','test-gcc-pdp6-pointer-narrow-v254.py',6,21792,400,288)):
        f=w/(tag+'-v254.json');r=load(f);s='tools/'+script
        require(r['parent_sha256']==ANCHOR and r['cc1_sha256']==p['cc1_sha256']
                and r['script_sha256']==sha(ROOT/s) and not r['source_complete']
                and not r['deployment_ready'],'new report identity '+tag)
        name='PDP6-GCC-'+tag.upper()+'-SEQUENCES-20261207-V254.json'
        new_reports[name]=sha(f);scripts[s]=sha(ROOT/s)
        require(len(r['paths'])==expect and r['positive_checks']==checks
                and r['new_guest_runs']==runs and len(r['guests'])*2==runs,
                'new scope '+tag)
        require(len(r['profiles'])==4 and sum(q['printer_cases'] for q in r['profiles'])==printer,'printer domain')
        domain_pairs={tuple(x) for x in r['paths']};seen=set()
        for q in r['profiles']:
            d=w/folder/q['profile']
            require(q['printer_cases']==len(q['rows']),'printer cases')
            for fn,k in (('printer.s','printer_sha256'),('probe.dobj','object_sha256'),('probe.gdb','script_sha256'),('seed.s','seed_sha256')):
                require(sha(d/fn)==q[k],'printer artifact '+tag+' '+fn)
            seen.update(tuple(x[:2]) for x in q['rows'])
        require(seen==domain_pairs,'new emitted path domain')
        require(2*sum(q['checks'] for q in r['guests'] if not q['negative'])==checks,'positive domain')
        for q in r['guests']:
            d=w/folder/q['cell']
            require(sha(d/'oracle.s')==q['source_sha256'] and
                    [sha(d/('%d.dobj'%i)) for i in range(2)]==q['objects'],'guest inputs '+q['cell'])
            for fn,k in (('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):
                require(sha(d/fn)==q[k],'guest artifact '+q['cell']+' '+fn)
            require(q['expected']==([1,1] if q['negative'] else [0,0]),'guest expectation')
        status='synthetic-'+tag+'-sequence-guest-context'
        chosen=[q for q in rows.values() if (q['code'],domain[q['id']][2]['index']) in domain_pairs]
        require(len(chosen)==expect and all(q['status']=='unobserved-template-context-review' for q in chosen),'new paths '+tag)
        for q in chosen:q.update(status=status,evidence_checkpoint=254)
        report_for[status]=name;counts.update(printer_cases=printer,positive_checks=checks,
            guest_runs=runs,negative_guest_runs=2*sum(q['negative'] for q in r['guests']))
    require(counts==dict(printer_cases=852,positive_checks=31272,guest_runs=556,negative_guest_runs=60),'new totals')
    require(set(rows)==set(domain),'exact current MD path domain')
    ledger=[]
    for n,r in sorted(rows.items(),key=lambda x:(x[1]['code'],x[0])):
        d,g,alt=domain[n]
        require(r['code']==g['code'] and r['definition']==d['id'] and
                r['definition_sha256']==d['sha256'] and r['constraints']==alt['constraints'],'source path '+n)
        status=r['status'];require(status!='unobserved-template-context-review','uncovered '+n)
        if status in family:
            f=family[status];require(n in matrices[f],'historical printer path '+n)
            evidence='PDP6-GCC-STATIC-REPLAY-20261207-V253.json'
        else:f=None;evidence=report_for[status]
        require(evidence in ancestry or evidence in new_reports,'evidence identity')
        ledger.append(dict(id=n,code=g['code'],alternative=alt['index'],definition=d['id'],
            definition_sha256=d['sha256'],constraints=alt['constraints'],guard=d['guard'],
            profiles=d['profiles'],status=status,evidence_checkpoint=r['evidence_checkpoint'],
            historical_evidence=r.get('evidence'),evidence_report=evidence,
            evidence_sha256=new_reports.get(evidence,ancestry.get(evidence)),
            replay_family=f,semantic_complete=False,timing_complete=False))
    states=Counter(q['status'] for q in ledger)
    require(len(ledger)==384 and states['zero-output']==4 and states['split-only']==1,'static disposition')
    expected={q['id']:(q['code'],q['alternative'],q['definition_sha256'],q['evidence_sha256']) for q in ledger}
    def verify(candidate):
        require(len(candidate)==len(expected) and len({q['id'] for q in candidate})==len(expected),'missing or duplicate path')
        require({q['id']:(q['code'],q['alternative'],q['definition_sha256'],q['evidence_sha256']) for q in candidate}==expected,'path identity')
    verify(ledger)
    bad=[ledger[:-1],ledger+[ledger[0]],
         [dict(ledger[0],definition_sha256='0'*64)]+ledger[1:],
         [dict(ledger[0],evidence_sha256='0'*64)]+ledger[1:],
         [dict(ledger[0],alternative=99)]+ledger[1:]]
    for x in bad:
        try:verify(x)
        except ValueError:pass
        else:raise ValueError('negative ledger accepted')
    result=dict(p,checkpoint='v254',schema='gcc-pdp6-static-coverage-v254',parent_sha256=ANCHOR,
        private_work=str(w),manifest_sha256=ancestry,manifests=new_reports,
        report_files={n:('integer-v254.json' if 'INTEGER' in n else 'pointer-v254.json') for n in new_reports},
        scripts_sha256=scripts,script_sha256=sha(__file__),retained_source_drift=drift,
        static_candidate_witnesses=379,static_witnesses_rebound=379,
        static_retained_witnesses_pending=0,static_unwitnessed_after_printer=0,
        static_work_queue=[],static_path_states=dict(states),static_witness_ledger=ledger,
        static_candidate_coverage_complete=True,static_coverage_negative_controls=len(bad),
        static_context_evidence_rebind_complete=True,new_static_paths=[q for q in ledger if q['evidence_checkpoint']==254],
        new_static_printer_cases=counts['printer_cases'],new_static_positive_checks=counts['positive_checks'],
        new_guest_runs=counts['guest_runs'],new_negative_guest_runs=counts['negative_guest_runs'],
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 384 exact source paths; 379 current witnesses; 4 zero; 1 split; 5 ledger negative controls')


if __name__=='__main__':main()
