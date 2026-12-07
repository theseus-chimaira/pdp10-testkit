#!/usr/bin/env python3
"""Join the v234 replays to v233 and refresh the source producer IDs.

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
PARENT = M/'PDP6-GCC-STATIC-LENGTH-FINAL-20261206-V233.json'
SCRIPTS = {
    'runtime': 'recheck-gcc-pdp6-runtime-v234.py',
    'injections': 'audit-gcc-pdp6-injection-rebind-v234.py',
    'controls': 'test-gcc-pdp6-provenance-controls-v234.py',
    'provenance': 'audit-gcc-pdp6-provenance-v234.py',
    'supplementary-provenance': 'audit-gcc-pdp6-supplementary-provenance-v234.py',
    'image-forms': 'audit-gcc-pdp6-image-forms-v234.py',
    'observer': 'verify-gcc-pdp6-observer-rebind-v234.py',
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
    require(sha(PARENT)=='598ee9d5c111d8e3e1282a366cf774f272d6b43a6c84198adde0303d60bd6d61','v233 anchor')
    ancestry={PARENT.name:sha(PARENT)}
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'parent report '+n);ancestry[n]=h
    # Keep compiler-independent static timing samples bound to the exact
    # measurement code and retained reports; the MD length delta does
    # not extend any of their bounded operand domains.
    older = M/'PDP6-GCC-STATIC-SPECIAL-FINAL-20261206-V232.json'
    require(sha(older)==prior['parent_sha256'],'v232 lineage')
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
    for n,h in prior['tools_sha256'].items():require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    for n,h in prior['generated'].items():require(sha(a.build_gcc/n)==h,'generated '+n)
    reports={};report_hashes={};scripts={}
    for tag,script in SCRIPTS.items():
        p=w/(tag+'-v234.json');r=load(p);reports[tag]=r;report_hashes[tag]=sha(p);scripts[script]=sha(ROOT/'tools'/script)
        require(r['parent_sha256']==sha(PARENT) and r['script_sha256']==scripts[script],'report identity '+tag)
        require(r['cc1_sha256'] if 'cc1_sha256' in r else r['driver_selection']['cc1'],'compiler field '+tag)
        require(r.get('cc1_sha256',r.get('driver_selection',{}).get('cc1'))==ccsha,'compiler identity '+tag)
        for n,h in r.get('manifest_sha256',{}).items():require(sha(M/n)==h,'report ancestry '+n)
        require(r['source_complete'] is False and r['deployment_ready'] is False,'unexpected promotion '+tag)
    rt=reports['runtime'];oldrt=bound('PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V226.json','PDP6-GCC-RUNTIME-RECHECK-20261206-V226.json')
    require(rt['source_sha256']==sources and rt['archive_sha256']==prior['archive_sha256'] and rt['archive_members']==263 and rt['gcc_objects']==oldrt['gcc_objects'] and len(rt['gcc_objects'])==72 and rt['changed_g3_objects']==0,'runtime replay')
    for n,h in rt['archive_sha256'].items():
        folder=w/'runtime-v234';raw=n.startswith('raw72/');p=folder/('raw' if raw else 'native')/Path(n).name if 'freestanding/' in n else folder/'archives'/n
        require(sha(p)==h,'rebuilt archive '+n)
    inj=reports['injections'];oi=bound('PDP6-GCC-OBSERVER-REBIND-FINAL-20261206-V228.json','PDP6-GCC-INJECTION-REBIND-20261206-V228.json')
    require(len(inj['injections'])==24 and sum(x['witnesses'] for x in inj['injections'])==864 and inj['retained_guest_runs']==48,'injection coverage')
    require([strip_fields(x,'gdb_log_sha256') for x in inj['injections']]==[strip_fields(x,'gdb_log_sha256') for x in oi['injections']],'injection semantic delta')
    for x in inj['injections']:
        d=w/'injections-v234'/x['configuration'];require(sha(d/'gdb.log')==x['gdb_log_sha256'],'injection log '+d.name)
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
            d=w/(tag+'-r2-v234')/x['cell'];require(sha(d/'command.json')==x['command_sha256'] and sha(d/'trace.log')==x['trace_log_sha256'] and sha(d/'oracle.c')==x['input_sha256'] and sha(d/'oracle.s')==x['assembly_sha256'],'producer artifact '+x['cell'])
            require(Path(load(d/'command.json')[0]).resolve()==cc1.resolve(),'producer compiler '+x['cell'])
        provenance.extend(r['rows'])
    require(len({x['cell'] for x in provenance})==924,'producer cells')
    co=reports['controls'];oc=bound('PDP6-GCC-PROVENANCE-REBIND-FINAL-20261206-V229.json','PDP6-GCC-PROVENANCE-CONTROLS-20261206-V229.json')
    require(co['declaration_probes']==5832 and [strip_fields(r,'trace_log_sha256') for r in co['rows']]==[strip_fields(r,'trace_log_sha256') for r in oc['rows']] and strip_fields(co['fallback'],'log_sha256')==strip_fields(oc['fallback'],'log_sha256') and [strip_fields(r,'log_sha256') for r in co['declaration_rows']]==[strip_fields(r,'log_sha256') for r in oc['declaration_rows']],'control semantic delta')
    print('PASS all 924 producer cells and positive/negative controls match prior semantics',flush=True)
    # Refresh the source inventory without silently promoting context
    # evidence. Only seven length attributes changed, all output bodies
    # and lowering function bodies must match the v230 hashes.
    inv=bound('PDP6-GCC-SOURCE-INVENTORY-FINAL-20261206-V230.json','PDP6-GCC-SOURCE-INVENTORY-20261206-V230.json')
    md=load(M/'PDP6-GCC-MD-INVENTORY-20261206-V233.json');seq=load(M/'PDP6-GCC-STATIC-SEQUENCE-20261206-V233.json');require(md['cc1_sha256']==seq['cc1_sha256']==ccsha,'MD identity')
    current={g['code']:(r,g) for r in md['definitions'] for g in r.get('generated',[])};require(len(current)==563,'MD generated domain')
    S=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-source-inventory-v230.py'));body=S['body'];out=(a.build_gcc/'insn-output.c').read_text();emit=(a.build_gcc/'insn-emit.c').read_text()
    static=[];staticref={x['old_id']:x for x in seq['paths']}
    for x in inv['static_paths']:
        ref=staticref[x['id']];r,g=current[x['code']];alt=next(y for y in r['alternatives'] if y['id']==ref['id']);require(g['output_format'] in (1,2) and alt['constraints']==x['constraints'] and alt.get('template',r['action'][1:-1])==x['template'],'static template '+x['id'])
        static.append(dict(x,id=ref['id'],definition=r['id'],length=ref['length'],status=ref['status'],old_id=x['id']))
    dynamic=[];lowering=[];excluded=[]
    for x in inv['dynamic_roots']:
        r,g=current[x['code']];require(g['output_format']==3 and x['id']==r['id'] and x['alternatives']==[y['id'] for y in r['alternatives']],'dynamic identity '+x['id']);b=body(out,'output_%d'%x['code']);require(hashlib.sha256(b.encode('ascii')).hexdigest()==x['generated_body_sha256'],'dynamic body '+x['id']);dynamic.append(x)
    for x in inv['lowering_roots']:
        r,g=current[x['code']];require(g['output_format']==0 and x['id']==r['id']+('/split' if g['role']=='split' else ''),'lowering identity '+x['id']);b=body(emit,x['function']);require(hashlib.sha256(b.encode('ascii')).hexdigest()==x['body_sha256'],'lowering body '+x['id']);lowering.append(x)
    for x in inv['excluded']:
        r,g=current[x['code']];require(r['classification']=='excluded' and r['id']==x['id'] and g['role']==x['role'],'excluded identity '+x['id']);excluded.append(x)
    require(len(static)==382 and len(dynamic)==125 and sum(len(x['alternatives']) for x in dynamic)==195 and len(lowering)==104 and len(excluded)==87,'inventory counts')
    require({x['id'] for x in md['definitions'] if x['classification']=='metadata'}==set(inv['metadata']),'metadata domain')
    require(len({x['id'] for x in static})==382 and set(x['id'] for x in static)=={x['id'] for x in seq['paths']},'static current identity')
    for n,h in inv['historical_sample_sha256'].items():require(sha(M/n)==h,'historical price data '+n)
    report=dict(schema='gcc-pdp6-rebind-audit-v234',parent_sha256=sha(PARENT),manifest_sha256=ancestry,cc1_sha256=ccsha,report_sha256=report_hashes,script_sha256=sha(Path(__file__)),scripts_sha256=scripts,retained_source_drift=drift,static_paths=static,dynamic_roots=dynamic,lowering_roots=lowering,excluded=excluded,metadata=inv['metadata'],source_inventory_counts=inv['counts'],source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 382 current static paths, 195 dynamic alternatives, 104 lowering roots; no context promotion',flush=True)


if __name__=='__main__':main()
