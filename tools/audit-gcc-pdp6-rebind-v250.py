#!/usr/bin/env python3
"""Consolidate v248 main producer, compiled-table and partial static rebind."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT='PDP6-GCC-REBIND-PARTIAL-20261207-V249.json'
ANCHOR='678f463a4b7c86f22fd43e0877a75d0836fad46b4f8749cea5bb05f366a35206'
FAMILIES=('compare','minmax','control','special','scalar','floating')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:raise ValueError(msg)


def write(p,x):
    with p.open('x',encoding='ascii') as f:
        json.dump(x,f,sort_keys=True,indent=2);f.write('\n')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();w=a.work
    require(sha(M/PARENT)==ANCHOR,'v249 anchor')
    p=load(M/PARENT)
    for n,h in p['manifests'].items():
        require(sha(M/n)==h,'v249 evidence '+n)
    cc=Path(p['private_prefix'])/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    build=Path(p['compiler_build'])
    require(sha(cc)==sha(build/'cc1')==p['cc1_sha256'],'compiler')
    for n,h in p['generated'].items():
        require(sha(build/n)==h,'generated '+n)
    for n,h in p['archive_sha256'].items():
        require(sha(cc.parent/n)==h,'archive '+n)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(Path(p['private_prefix'])/'bin'/n)==h,'tool '+n)
    drift={}
    for n,h in p['source_sha256'].items():
        actual=sha(ROOT.parent/n)
        if actual==h:continue
        d=p['retained_source_drift'][n]
        require(d['retained_sha256']==h,'retained source '+n)
        if 'snapshot' in d:require(sha(d['snapshot'])==h,'snapshot '+n)
        else:
            repo,rel=n.split('/',1)
            raw=subprocess.check_output(['git','-C',ROOT.parent/repo,'show',
                                        d['commit']+':'+rel])
            require(hashlib.sha256(raw).hexdigest()==h,'commit '+n)
        drift[n]=dict(d,current_sha256=actual)

    ancestry=dict(p['manifest_sha256'])
    for n,h in ancestry.items():require(sha(M/n)==h,'ancestry '+n)
    v240='PDP6-GCC-DIV-LITERAL-FINAL-20261206-V240.json'
    v248='PDP6-GCC-CARRY-REPAIR-FINAL-20261207-V248.json'
    prev=load(M/v240)
    for n in ('PDP6-GCC-MOVE-ARITH-FINAL-20261206-V239.json',
              'PDP6-GCC-LOGIC-CONTEXT-FINAL-20261206-V238.json',
              'PDP6-GCC-REBIND-FINAL-20261206-V237.json'):
        require(sha(M/n)==prev['parent_sha256'],'ancestor '+n)
        ancestry[n]=sha(M/n);prev=load(M/n)
    v237=prev
    def old237(n):
        require(sha(M/n)==v237['manifests'][n],'v237 report '+n)
        ancestry[n]=sha(M/n);return load(M/n)
    old=old237('PDP6-GCC-PROVENANCE-REBIND-20261206-V237.json')
    ref={x['cell']:x for x in old['rows']}
    require(len(ref)==844,'reference domain')
    names=[x['cell'] for x in sorted(old['rows'],
            key=lambda r:(r['bits'],r['arch'],r['opt'],r['fixture']))]
    im=load(M/'PDP6-GCC-IMAGE-FORMS-20261207-V249.json')
    images={r['cell']:r['assembly_sha256'] for r in im['natural']}
    scripts={}
    def report(filename,script,anchor=ANCHOR):
        f=w/filename;r=load(f);s='tools/'+script
        require(r['parent_sha256']==anchor and r['cc1_sha256']==p['cc1_sha256']
                and r['script_sha256']==sha(ROOT/s),'report identity '+filename)
        require(not r['source_complete'] and not r['deployment_ready'],
                'report scope '+filename)
        scripts[s]=sha(ROOT/s);return r
    rows=[];chunks=[]
    for start in range(0,844,48):
        stop=min(start+48,844);tag='main-%03d-v250'%start
        r=report(tag+'.json','audit-gcc-pdp6-provenance-v250.py',p['parent_sha256'])
        require(r['chunk']==[start,stop] and len(r['rows'])==stop-start
                and r['trace_sha256']==old['trace_sha256'],'chunk domain '+tag)
        require([x['cell'] for x in r['rows']]==names[start:stop],
                'chunk ordering '+tag)
        for x in r['rows']:
            n=x['cell'];y=ref[n];d=w/tag/n
            for k in ('input_sha256','assembly_sha256','trace_rows',
                      'split_rows','late_rows','scalar_rows'):
                require(x[k]==y[k],'producer mismatch '+n+' '+k)
            require(sha(d/'oracle.c')==x['input_sha256'] and
                    sha(d/'oracle.s')==x['assembly_sha256']==images[n] and
                    sha(d/'trace.log')==x['trace_log_sha256'] and
                    sha(d/'command.json')==x['command_sha256'] and
                    Path(load(d/'command.json')[0]).resolve()==cc.resolve(),
                    'fresh artifacts '+n)
            rows.append(x)
        chunks.append(dict(file=tag+'.json',sha256=sha(w/(tag+'.json')),
                           chunk=[start,stop]))
    require(len(rows)==844 and len({x['cell'] for x in rows})==844 and
            sum(x['scalar_rows'] is not None for x in rows)==296,'main coverage')
    main_report=dict(schema='gcc-pdp6-main-provenance-v250',
                     parent_sha256=ANCHOR,cc1_sha256=p['cc1_sha256'],
                     script_sha256=sha(__file__),chunks=chunks,rows=rows,
                     main_cells=844,scalar_cells=296,
                     historical_report_sha256=ancestry[
                         'PDP6-GCC-PROVENANCE-REBIND-20261206-V237.json'],
                     source_complete=False,deployment_ready=False)
    su=load(M/'PDP6-GCC-SUPPLEMENTARY-PROVENANCE-20261207-V249.json')
    require(len(su['rows'])==80 and su['scalar_configurations']==80 and
            set(images)==set(ref)|{r['cell'] for r in su['rows']},
            'combined producer domain')

    controls=report('controls-v250.json','test-gcc-pdp6-provenance-controls-v250.py',
                    p['parent_sha256'])
    oc=load(M/'PDP6-GCC-PROVENANCE-CONTROLS-20261206-V241.json')
    require(controls['declaration_probes']==5832 and
            len(controls['declaration_rows'])==12,'declaration scope')
    def equal_except(a,b,skip):
        return {k:v for k,v in a.items() if k not in skip}=={
                k:v for k,v in b.items() if k not in skip}
    for x,y in zip(controls['rows'],oc['rows']):
        require(equal_except(x,y,{'trace_log_sha256'}),'producer control')
    require(len(controls['rows'])==len(oc['rows'])==2 and
            equal_except(controls['fallback'],oc['fallback'],{'log_sha256'}),
            'fallback control')
    for x,y in zip(controls['declaration_rows'],oc['declaration_rows']):
        require(equal_except(x,y,{'log_sha256'}),'declaration control')
    ct=report('compiled-table-v250.json','audit-gcc-pdp6-compiled-table-v250.py')
    require(ct['compiled_rows']==563 and ct['static_strings']==477 and
            ct['changed_codes']==[135,136] and ct['dynamic_bodies_identical']==125
            and ct['lowering_bodies_identical']==104,'compiled table domain')
    ann=report('annotated-v250.json','audit-gcc-pdp6-annotated-rebind-v250.py')
    require(ann['identical_after_label_normalization']==924 and
            ann['annotation_count']==723913 and ann['repaired_carry_observed']==0
            and len(ann['rows'])==924,'annotated domain')
    require({x['cell']:x['plain_sha256'] for x in ann['rows']}==images,
            'annotated image domain')
    idx=report('index-forms-v250.json','audit-gcc-pdp6-index-forms-v250.py')
    oi=old237('PDP6-GCC-INDEX-FORMS-20261206-V237.json')
    for k in ('cells','forms','new_joins','samples','vectors_sha256','samples_sha256'):
        require(idx[k]==oi[k],'index evidence '+k)
    require(idx['new_forms']==8 and idx['combined_bounded_forms']==2262
            and idx['samples']==544,'index domain')
    forms={tuple(x['form']) for x in im['forms']}
    extra={tuple(x['form']) for x in idx['new_joins']}
    require(len(forms)==2254 and len(extra)==8 and not forms&extra,
            'combined observed forms')
    div=report('div-v250.json','audit-gcc-pdp6-div-literal-rebind-v250.py')
    require(div['cases']==36 and div['retained_samples']==252 and
            div['retained_positive_checks']==504,'DIV domain')

    matrices=[];path_ids=set()
    for family in FAMILIES:
        script='audit-gcc-pdp6-static-replay-v250'+(
            '' if family in ('compare','minmax') else 'a')+'.py'
        r=report('static-'+family+'-v250.json',script)
        require(r['family']==family and r['source_report_sha256']==
                ancestry[r['source_report']],'static ancestry '+family)
        prior=load(M/r['source_report'])
        require(set(r['path_ids'])=={x['id'] for x in prior['paths']} and
                not path_ids&set(r['path_ids']),'static path domain '+family)
        path_ids.update(r['path_ids'])
        require(len(r['profiles'])==4,'profile scope')
        for x,y in zip(r['profiles'],prior['profiles']):
            require(x['profile']==y['profile'] and
                    x['printer_sha256']==y['printer_sha256'] and
                    x['object_sha256']==y['object_sha256'] and
                    x['cases']==y.get('cases',y.get('printer_cases')),
                    'static object '+family)
        matrices.append(dict(r,report_sha256=sha(w/('static-'+family+'-v250.json'))))
    require(len(path_ids)==87 and sum(x['cases'] for x in matrices)==8606,
            'static extension coverage')
    static_report=dict(schema='gcc-pdp6-static-replay-consolidated-v250',
                       parent_sha256=ANCHOR,cc1_sha256=p['cc1_sha256'],
                       script_sha256=sha(__file__),matrices=matrices,
                       paths=87,cases=8606,div_cases=36,
                       pending_families=['count','logic','movement'],
                       source_complete=False,deployment_ready=False)

    # Keep candidate witness coverage distinct from current identity coverage.
    states=p['static_path_states']
    pending=sum(states[k] for k in ('synthetic-printer-machine-context',
              'synthetic-logic-printer-machine-context',
              'synthetic-move-arith-printer-machine-context'))
    require(pending==159 and p['static_candidate_witnesses']-pending==193,
            'static witness accounting')
    main_name=w/'main-consolidated-v250.json'
    static_name=w/'static-consolidated-v250.json'
    for f,data in ((main_name,main_report),(static_name,static_report)):
        if f.exists():require(load(f)==data,'consolidated repeat '+f.name)
        else:write(f,data)
    published={
        'PDP6-GCC-PROVENANCE-REBIND-20261207-V250.json':main_name,
        'PDP6-GCC-STATIC-REPLAY-20261207-V250.json':static_name,
        'PDP6-GCC-PROVENANCE-CONTROLS-20261207-V250.json':w/'controls-v250.json',
        'PDP6-GCC-COMPILED-TABLE-20261207-V250.json':w/'compiled-table-v250.json',
        'PDP6-GCC-ANNOTATED-REBIND-20261207-V250.json':w/'annotated-v250.json',
        'PDP6-GCC-INDEX-FORMS-20261207-V250.json':w/'index-forms-v250.json',
        'PDP6-GCC-DIV-LITERAL-REBIND-20261207-V250.json':w/'div-v250.json',
    }
    result=dict(p,checkpoint='v250',schema='gcc-pdp6-rebind-partial-v250',
                parent_sha256=ANCHOR,private_work=str(w),
                manifest_sha256=dict(ancestry,**{PARENT:ANCHOR},**p['manifests']),
                manifests={n:sha(f) for n,f in published.items()},
                scripts_sha256=scripts,script_sha256=sha(__file__),
                retained_source_drift=drift,main_producer_cells=844,
                main_producer_cells_pending=0,producer_cells=924,
                scalar_observer_cells=376,producer_provenance_rebind_complete=True,
                declaration_probes=5832,early_split_controls=24,
                derived_reconstruction_controls=42,fallback_controls=2,
                full_current_form_ledger_rebound=True,qualified_observed_forms=2262,
                index_model_intervals=544,compiled_table_rows=563,
                compiled_static_strings=477,annotated_outputs=924,
                annotation_count=723913,static_extension_paths_rebound=87,
                static_extension_printer_cases=8606,div_printer_cases=36,
                static_witnesses_rebound=193,static_retained_witnesses_pending=159,
                static_pending_families=['count','logic','movement'],
                static_context_evidence_rebind_complete=False,
                source_complete=False,deployment_ready=False,new_guest_runs=0)
    write(a.output,result)
    print('PASS 924 producer cells; 376 scalar cells; 5832 controls; 2262 forms; '
          '193/352 candidate static witnesses rebound')


if __name__=='__main__':main()
