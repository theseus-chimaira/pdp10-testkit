#!/usr/bin/env python3
"""Join the v237 replays to v233 and refresh the source producer IDs.

This is a finite identity audit: no new timing model, reachability claim,
or production installation. Retain all historical negative controls.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT/'manifests'
PARENT = M/'PDP6-GCC-INDEX-REPAIR-FINAL-20261206-V236.json'
SCRIPTS = {
    'runtime': 'recheck-gcc-pdp6-runtime-v237.py',
    'injections': 'audit-gcc-pdp6-injection-rebind-v237.py',
    'controls': 'test-gcc-pdp6-provenance-controls-v237.py',
    'provenance': 'audit-gcc-pdp6-provenance-v237.py',
    'supplementary-provenance': 'audit-gcc-pdp6-supplementary-provenance-v237.py',
    'image-forms': 'audit-gcc-pdp6-image-forms-v237.py',
    'observer': 'verify-gcc-pdp6-observer-rebind-v237.py',
    'floating': 'audit-gcc-pdp6-floating-plain-v237.py',
    'count': 'audit-gcc-pdp6-count-context-rebind-v237.py',
    'index-forms': 'audit-gcc-pdp6-index-forms-v237.py',
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def strip_fields(row, *fields):
    return {k:v for k,v in row.items() if k not in fields}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','build-gcc','work','hooks','output'):
        ap.add_argument('--'+k,type=Path,required=True)
    a=ap.parse_args();w=a.work;root=ROOT.parent;prior=load(PARENT)
    require(sha(PARENT)=='a93cc3f094656c5f7a46799eba19b54cc8712b00e2721dc023e2fef0f0315f6b','v233 anchor')
    ancestry={PARENT.name:sha(PARENT)}
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'parent report '+n);ancestry[n]=h
    # Keep compiler-independent static timing samples bound to the exact
    # measurement code and retained reports; the MD length delta does
    # not extend any of their bounded operand domains.
    older = M/'PDP6-GCC-STATIC-SPECIAL-FINAL-20261206-V232.json'
    prev=prior
    for tag in ('COUNT-CONTEXT-FINAL-20261206-V235','REBIND-FINAL-20261206-V234','STATIC-LENGTH-FINAL-20261206-V233'):
        f=M/('PDP6-GCC-'+tag+'.json');require(sha(f)==prev['parent_sha256'],'lineage '+tag);prev=load(f);ancestry[f.name]=sha(f)
        for n,h in prev['manifests'].items():require(sha(M/n)==h,'ancestry '+n);ancestry[n]=h
    require(sha(older)==prev['parent_sha256'],'v232 lineage')
    for tag in ('SPECIAL','WORD'):
        f=M/('PDP6-GCC-STATIC-%s-FINAL-20261206-V%d.json'%(tag,232 if tag=='SPECIAL' else 231))
        q=load(f);require(sha(f)==sha(older),'static extension lineage '+tag);ancestry[f.name]=sha(f)
        for n,h in q['manifests'].items():require(sha(M/n)==h,'static timing report '+n);ancestry[n]=h
        for n,h in q['new_evidence_source_sha256'].items():require(sha(root/n)==h,'static timing source '+n)
        if tag=='SPECIAL':
            older=M/'PDP6-GCC-STATIC-WORD-FINAL-20261206-V231.json'
            require(sha(older)==q['parent_sha256'],'v231 lineage')
    for n,h in prior['new_evidence_source_sha256'].items():require(sha(root/n)==h,'v233 evidence source '+n)
    def bound(final,name):
        f=M/final;q=M/name;require(sha(q)==load(f)['manifests'][name],'historical manifest '+name);ancestry[final]=sha(f);ancestry[name]=sha(q);return load(q)
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';cc1=lib/'cc1';ccsha=sha(cc1);require(ccsha==prior['driver_selection']['cc1']==sha(a.build_gcc/'cc1'),'compiler')
    sources=prior['source_sha256'];drift={}
    for n,h in sources.items():
        cur=sha(root/n)
        if cur==h:continue
        d=prior['retained_source_drift'][n];require(d['retained_sha256']==h,'retained source '+n)
        if 'snapshot' in d:require(sha(d['snapshot'])==h,'snapshot '+n)
        else:
            repo,rel=n.split('/',1);blob=subprocess.check_output(['git','-C',root/repo,'show',d['commit']+':'+rel]);require(hashlib.sha256(blob).hexdigest()==h,'committed source '+n)
        drift[n]=dict(d,current_sha256=cur)
    for n,h in prior['tools_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    require(not (a.prefix/'bin/kcc').exists(),'KCC isolation')
    require(sha(w/'kcc-runtime-v237')==prior['kcc_observed_sha256'],'runtime KCC')
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    for n,h in prior['generated'].items():require(sha(a.build_gcc/n)==h,'generated '+n)
    reports={};report_hashes={};scripts={}
    for tag,script in SCRIPTS.items():
        p=w/(tag+'-v237.json');r=load(p);reports[tag]=r;report_hashes[tag]=sha(p);scripts[script]=sha(ROOT/'tools'/script)
        require(r['parent_sha256']==sha(PARENT) and r.get('script_sha256',r.get('source_sha256',{}).get('pdp10-testkit/tools/'+script))==scripts[script],'report identity '+tag)
        require(r['cc1_sha256'] if 'cc1_sha256' in r else r['driver_selection']['cc1'],'compiler field '+tag)
        require(r.get('cc1_sha256',r.get('driver_selection',{}).get('cc1'))==ccsha,'compiler identity '+tag)
        for n,h in r.get('manifest_sha256',{}).items():require(sha(M/n)==h,'report ancestry '+n)
        require(r['source_complete'] is False and r['deployment_ready'] is False,'unexpected promotion '+tag)
    rt=reports['runtime'];oldrt=bound('PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V226.json','PDP6-GCC-RUNTIME-RECHECK-20261206-V226.json')
    require(rt['source_sha256']==sources and rt['archive_sha256']==prior['archive_sha256'] and rt['archive_members']==263 and rt['gcc_objects']==oldrt['gcc_objects'] and len(rt['gcc_objects'])==72 and rt['changed_g3_objects']==0,'runtime replay')
    for n,h in rt['archive_sha256'].items():
        folder=w/'runtime-v237';raw=n.startswith('raw72/');p=folder/('raw' if raw else 'native')/Path(n).name if 'freestanding/' in n else folder/'archives'/n
        require(sha(p)==h,'rebuilt archive '+n)
    inj=reports['injections'];oi=bound('PDP6-GCC-OBSERVER-REBIND-FINAL-20261206-V228.json','PDP6-GCC-INJECTION-REBIND-20261206-V228.json')
    require(len(inj['injections'])==24 and sum(x['witnesses'] for x in inj['injections'])==864 and inj['retained_guest_runs']==48,'injection coverage')
    require([strip_fields(x,'gdb_log_sha256') for x in inj['injections']]==[strip_fields(x,'gdb_log_sha256') for x in oi['injections']],'injection semantic delta')
    for x in inj['injections']:
        d=w/'injections-v237'/x['configuration'];require(sha(d/'gdb.log')==x['gdb_log_sha256'],'injection log '+d.name)
        for n,h in x['assembly_sha256'].items():require(sha(d/n)==h,'injection assembly '+d.name)
    im=reports['image-forms'];require(im['runtime_report_sha256']==report_hashes['runtime'] and len(im['natural'])==924 and len(im['floating'])==126 and len(im['hook_rows'])==14 and im['runtime_members']==263 and im['natural_roots']==669,'image domain')
    ledger=bound('PDP6-GCC-FLOATING-JOIN-FINAL-20261206-V227.json','PDP6-GCC-FORM-REBIND-20261206-V227.json');require(im['forms']==ledger['forms'] and im['policies']==ledger['policies'] and len(im['forms'])==2254 and sum(im['counts'].values())==2254,'bounded forms')
    require(sha(a.hooks/'hooks-v116.json')==im['hook_results_sha256'],'current hook report')
    hook=load(a.hooks/'hooks-v116.json');require(len(hook)==16 and sum(len(r['synthetic']) for r in hook)==384,'hook domain')
    tx=reports['observer'];oldtx=bound('PDP6-GCC-OBSERVER-REBIND-FINAL-20261206-V228.json','PDP6-GCC-OBSERVER-VERIFY-20261206-V228.json')
    require(tx['report_sha256']==report_hashes['injections'] and tx['image_report_sha256']==report_hashes['image-forms'] and tx['transactions']==oldtx['transactions'] and tx['marked_intervals']==1536 and tx['exact_image_map_bindings']==96 and tx['old_extra_read_rejected'] and tx['wide_negative_guest_results']==4 and tx['sc_negative_traces']==16,'transaction domain')
    # Compare complete per-cell semantics, not just aggregate counts.
    provenance=[]
    for tag,oldname,n,scalar in (('provenance','PROVENANCE-REBIND',844,296),('supplementary-provenance','SUPPLEMENTARY-PROVENANCE',80,80)):
        r=reports[tag];o=bound('PDP6-GCC-PROVENANCE-REBIND-FINAL-20261206-V229.json','PDP6-GCC-'+oldname+'-20261206-V229.json')
        require(len(r['rows'])==n and r['scalar_configurations']==scalar,'producer domain '+tag)
        require(strip_fields(r,'cc1_sha256','parent_sha256','schema','script_sha256','retained_source_drift','rows')==strip_fields(o,'cc1_sha256','parent_sha256','schema','script_sha256','retained_source_drift','rows'),'producer aggregate delta '+tag)
        for x,y in zip(r['rows'],o['rows']):
            require(strip_fields(x,'command_sha256','trace_log_sha256')==strip_fields(y,'command_sha256','trace_log_sha256'),'producer semantic delta '+x['cell'])
            d=w/(tag+'-v237')/x['cell'];require(sha(d/'command.json')==x['command_sha256'] and sha(d/'trace.log')==x['trace_log_sha256'] and sha(d/'oracle.c')==x['input_sha256'] and sha(d/'oracle.s')==x['assembly_sha256'],'producer artifact '+x['cell'])
            require(Path(load(d/'command.json')[0]).resolve()==cc1.resolve(),'producer compiler '+x['cell'])
        provenance.extend(r['rows'])
    require(len({x['cell'] for x in provenance})==924,'producer cells')
    co=reports['controls'];oc=bound('PDP6-GCC-PROVENANCE-REBIND-FINAL-20261206-V229.json','PDP6-GCC-PROVENANCE-CONTROLS-20261206-V229.json')
    require(co['declaration_probes']==5832 and [strip_fields(r,'trace_log_sha256') for r in co['rows']]==[strip_fields(r,'trace_log_sha256') for r in oc['rows']] and strip_fields(co['fallback'],'log_sha256')==strip_fields(oc['fallback'],'log_sha256') and [strip_fields(r,'log_sha256') for r in co['declaration_rows']]==[strip_fields(r,'log_sha256') for r in oc['declaration_rows']],'control semantic delta')
    print('PASS all 924 producer cells and positive/negative controls match prior semantics',flush=True)
    # Rebind exact source alternatives to the new generated table. Only
    # the seven reviewed definitions change; no unreviewed output body.
    inv=bound('PDP6-GCC-REBIND-FINAL-20261206-V234.json','PDP6-GCC-REBIND-AUDIT-20261206-V234.json')
    md=bound(PARENT.name,'PDP6-GCC-MD-INVENTORY-20261206-V236.json');oldmd=bound('PDP6-GCC-STATIC-LENGTH-FINAL-20261206-V233.json','PDP6-GCC-MD-INVENTORY-20261206-V233.json')
    require(md['cc1_sha256']==ccsha and md['actual_cc1_states']==oldmd['actual_cc1_states'],'MD identity')
    current={g['code']:(r,g) for r in md['definitions'] for g in r.get('generated',[])};old={g['code']:(r,g) for r in oldmd['definitions'] for g in r.get('generated',[])}
    require(len(current)==len(old)==563 and set(current)==set(old),'MD domain')
    changed={code for code,(r,g) in current.items() if r['sha256']!=old[code][0]['sha256']};require(changed==set(prior['changed_md_codes'])=={82,192,193,268,269,270,387},'MD change scope')
    S=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-source-inventory-v230.py'));body=S['body'];out=(a.build_gcc/'insn-output.c').read_text();emit=(a.build_gcc/'insn-emit.c').read_text()
    count=reports['count'];oldcount=bound('PDP6-GCC-COUNT-CONTEXT-FINAL-20261206-V235.json','PDP6-GCC-COUNT-CONTEXT-20261206-V235.json');require(count['paths']==oldcount['paths'] and count['profiles']==oldcount['profiles'] and count['samples_sha256']==oldcount['samples_sha256'] and count['vectors_sha256']==oldcount['vectors_sha256'] and count['samples']==16618,'count rebind');countids={x['id'] for x in count['paths'] if x['previous_status']=='unobserved-template-context-review'};require(len(countids)==42,'count context domain')
    for fn,k in (('samples.tsv','samples_sha256'),('vectors.tsv','vectors_sha256')):require(sha(w/'count-v237'/fn)==count[k],'count artifact')
    nf=reports['index-forms'];require(nf['image_report_sha256']==report_hashes['image-forms'] and nf['new_forms']==8 and nf['combined_bounded_forms']==2262 and nf['samples']==544 and len(nf['cells'])==16 and nf['repeat_identical'],'new regression join')
    require(sha(w/'index-forms-v237/samples.tsv')==sha(w/'index-forms-v237/repeat.tsv')==nf['samples_sha256'] and sha(w/'index-forms-v237/vectors.tsv')==nf['vectors_sha256'],'new sample identity')
    require(not {tuple(r['form']) for r in nf['new_joins']} & {tuple(r['form']) for r in im['forms']},'new form overlap')
    require(im['floating_report_sha256']==report_hashes['floating'] and reports['floating']['translation_units']==300,'floating report binding')
    require(rt['kcc_runtime_sha256']==prior['kcc_observed_sha256'] and rt['kcc_requalified'] is False,'runtime KCC scope')
    static=[];dynamic=[];lowering=[];excluded=[]
    for x in inv['static_paths']:
        code=x['code'];r,g=current[code];prev,pg=old[code];alt=next(y for y in r['alternatives'] if y['id']==x['id']);require(g==pg and r['action']==prev['action'] and r['guard']==prev['guard'] and alt.get('template',r['action'][1:-1])==x['template'],'static template '+x['id'])
        if code not in changed:require(alt['constraints']==x['constraints'] and r['operands']==prev['operands'],'unreviewed operand change')
        status=x['status'];evidence='historical-static-join'
        if x['id'] in countids:status='synthetic-printer-machine-context';evidence='count-v237'
        # The real C failures exercised five exact output patterns in
        # v236, but retain bounded classification until the full source
        # semantic and sequence inventory is joined.
        if code in (192,193,268,269,270):status='targeted-regression-witness';evidence='index-ac0-v236'
        if code==82:status='synthetic-recognizer-printer-machine-context';evidence='sstorehi-v236'
        static.append(dict(x,constraints=alt['constraints'],operands=r['operands'],definition_sha256=r['sha256'],status=status,evidence=evidence))
    for x in inv['dynamic_roots']:
        r,g=current[x['code']];require(g['output_format']==3 and x['id']==r['id'] and x['alternatives']==[y['id'] for y in r['alternatives']],'dynamic identity '+x['id']);b=body(out,'output_%d'%x['code']);require(hashlib.sha256(b.encode('ascii')).hexdigest()==x['generated_body_sha256'],'dynamic body '+x['id']);dynamic.append(x)
    for x in inv['lowering_roots']:
        r,g=current[x['code']];require(g['output_format']==0 and x['id']==r['id']+('/split' if g['role']=='split' else ''),'lowering identity '+x['id']);b=body(emit,x['function']);require(hashlib.sha256(b.encode('ascii')).hexdigest()==x['body_sha256'],'lowering body '+x['id']);lowering.append(x)
    for x in inv['excluded']:
        r,g=current[x['code']];require(r['classification']=='excluded' and r['id']==x['id'] and g['role']==x['role'],'excluded identity '+x['id']);excluded.append(x)
    require(len(static)==382 and len(dynamic)==125 and sum(len(x['alternatives']) for x in dynamic)==195 and len(lowering)==104 and len(excluded)==87,'inventory counts')
    require({x['id'] for x in md['definitions'] if x['classification']=='metadata'}==set(inv['metadata']),'metadata domain')
    states=dict(Counter(x['status'] for x in static));require(states=={'natural-template-witness':94,'synthetic-printer-machine-context':42,'targeted-regression-witness':5,'synthetic-recognizer-printer-machine-context':1,'unobserved-template-context-review':235,'zero-output':4,'split-only':1},'static witness domain')
    report=dict(schema='gcc-pdp6-rebind-audit-v237',parent_sha256=sha(PARENT),manifest_sha256=ancestry,cc1_sha256=ccsha,report_sha256=report_hashes,script_sha256=sha(Path(__file__)),scripts_sha256=scripts,retained_source_drift=drift,static_paths=static,static_path_states=states,dynamic_roots=dynamic,lowering_roots=lowering,excluded=excluded,metadata=inv['metadata'],source_inventory_counts=inv['source_inventory_counts'],source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 382 current static paths, 195 dynamic alternatives, 104 lowering roots; no context promotion',flush=True)


if __name__=='__main__':main()
