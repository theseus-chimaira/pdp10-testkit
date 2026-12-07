#!/usr/bin/env python3
"""Bind the v252 raw-pair XOR constraint fix to v251 evidence.

Keep complete historical v248 witness coverage separate from v252
qualification. A byte-identical natural emission is not a full replay
of producer traces, runtime archives or static contexts.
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
PARENT=M/'PDP6-GCC-STATIC-REBIND-FINAL-20261207-V251.json'
ANCHOR='ef3a30c04c0d4294a8ce25cdf3bef877b6c09672012102c9c1c6b682b91f3549'
V250='ae3d5ec8b915ef8c61870e9c5ca73b63c3c9afdc5da481c0b104346f5d45f744'
E=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-compiled-table-v250.py'))
sha,load,require=E['sha'],E['load'],E['require']


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();w=a.work
    require(sha(PARENT)==ANCHOR,'v251 anchor');p=load(PARENT)
    require(p['static_witnesses_rebound']==352 and
            p['static_context_evidence_rebind_complete'],'v248 rebind')
    for n,h in dict(p['manifest_sha256'],**p['manifests']).items():
        require(sha(M/n)==h,'ancestry '+n)
    build=w/'build-v252/gcc';prefix=w/'prefix-v252'
    oldbuild=Path(p['compiler_build'])
    lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    ccsha=sha(build/'cc1')
    require(sha(lib/'cc1')==ccsha and sha(oldbuild/'cc1')==p['cc1_sha256']
            and ccsha!=p['cc1_sha256'],'compiler identities')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    require(not (prefix/'bin/kcc').exists(),'KCC isolation')
    for n,h in p['archive_sha256'].items():
        require(sha(lib/n)==h,'retained archive '+n)
    generated={n:sha(build/n) for n in p['generated']}
    require({n for n,h in generated.items() if h!=p['generated'][n]}==
            {'insn-extract.c','insn-output.c','insn-recog.c'},'generated delta')
    for n,h in p['generated'].items():
        require(sha(oldbuild/n)==h,'old generated '+n)
    # Check the precise change to the actual generated recognizer.
    text=(oldbuild/'insn-recog.c').read_text()
    before='  if (rtx_equal_p (x4, operands[2]))\n    {\n      return 274;'
    after='  if (rtx_equal_p (x4, operands[2])\n      && (!TARGET_71BIT))\n    {\n      return 274;'
    require(text.count(before)==1 and
            text.replace(before,after)==(build/'insn-recog.c').read_text(),
            'recognizer delta')
    sources=dict(p['source_sha256']);key='pdp10-gcc/gcc/config/pdp10/pdp10.md'
    require(sha(w/'before-v252-pdp10.md')==sources[key],'old MD source')
    sources[key]=sha(ROOT.parent/key)
    require(sources[key]=='1d621e8b7f1fcaf8623c9ab44fbb483583f32e0795ffca807bbd5aa87e55193f',
            'new MD source')
    drift={}
    for n,h in sources.items():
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
    files={
        'PDP6-GCC-XORDISI-OVERLAP-20261207-V252.json':('overlap-v252.json','test-gcc-pdp6-xordisi-overlap-v252.py'),
        'PDP6-GCC-XORDISI-NATURAL-20261207-V252.json':('natural-v252.json','audit-gcc-pdp6-xordisi-natural-v252.py'),
        'PDP6-GCC-XORDISI-TARGET-20261207-V252.json':('target-v252.json','audit-gcc-pdp6-xordisi-target-v252.py'),
        'PDP6-GCC-MD-INVENTORY-20261207-V252.json':('md-v252.json','inventory-gcc-pdp6-md-v122.py'),
    }
    hashes={};scripts={}
    for n,(f,s) in files.items():
        hashes[n]=sha(w/f);scripts['tools/'+s]=sha(ROOT/'tools'/s)
        r=load(w/f);require(r['cc1_sha256']==ccsha,'report compiler '+n)
        if f!='md-v252.json':
            require(r['parent_sha256']==V250 and
                    r['script_sha256']==scripts['tools/'+s],'report identity '+n)
    r=load(w/'overlap-v252.json')
    require(r['old_cc1_sha256']==p['cc1_sha256'] and r['strict_cases']==48 and
            r['positive_guest_runs']==8 and r['negative_guest_runs']==8 and
            r['wrong_result_guest_runs']==8 and r['positive_checks']==168 and
            len(r['guests'])==12,'regression domain')
    for g in r['guests']:
        d=w/'overlap-v252'/g['cell']
        require(sha(d/'oracle.s')==g['source_sha256'] and
                [sha(d/('%d.dobj'%i)) for i in range(2)]==g['objects'],
                'guest artifacts '+g['cell'])
        for f,k in (('guest.dxr','image_sha256'),('guest.map','map_sha256'),
                    ('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):
            require(sha(d/f)==g[k],'guest identity '+g['cell']+' '+f)
    n=load(w/'natural-v252.json');t=load(w/'target-v252.json')
    require(n['regression_sha256']==sha(w/'overlap-v252.json')==
            t['regression_sha256'] and n['identical']==924 and n['changed']==0
            and len({x['cell'] for x in n['rows']})==924 and
            t['identical']==6 and t['natural_occurrences']==12,'natural domain')
    oldmd=load(M/'PDP6-GCC-MD-INVENTORY-20261207-V248.json');md=load(w/'md-v252.json')
    def defs(m):
        return {g['code']:(d,g) for d in m['definitions'] for g in d.get('generated',[])}
    om,nm=defs(oldmd),defs(md)
    require(len(om)==len(nm)==563 and set(om)==set(nm) and
            oldmd['actual_cc1_states']==md['actual_cc1_states'] and
            len(md['actual_cc1_states'])==64,'inventory domain')
    require({c for c in om if om[c][0]['sha256']!=nm[c][0]['sha256']}=={274},
            'MD change scope')
    require(all(om[c][0]['profiles']==nm[c][0]['profiles'] for c in om if c!=274),
            'other profile states')
    require(all(v==('excluded' if '-71-' in k else 'guard-true')
                for k,v in nm[274][0]['profiles'].items()),'XOR ABI states')
    x,xops=E['decode'](oldbuild/'cc1');y,yops=E['decode'](build/'cc1')
    changed=[]
    for u,v in zip(x,y):
        c=u['code'];require(c==v['code'],'compiled order')
        require(u['name']==om[c][1]['name'] and v['name']==nm[c][1]['name'],
                'name binding')
        def semantic(r):return {k:z for k,z in r.items() if k!='name'}
        if semantic(u)!=semantic(v):changed.append(c)
        if c==274:
            require(u['templates']==v['templates'] and
                    [z['constraint'] for z in v['operands']]==['=&r','0','r'],
                    'corrected XOR constraints')
            for k in u:
                if k not in ('operands','name'):require(u[k]==v[k],'XOR table '+k)
        else:require(semantic(u)==semantic(v),'unrelated table '+str(c))
    require(changed==[274],'compiled table change')
    states=dict(p['static_path_states'])
    states['unobserved-template-context-review']-=1
    states['targeted-xordisi-regression-witness']=1
    queue=[z for z in p['static_work_queue'] if z['code']!=274]
    require(len(queue)==26 and sum(states.values())==384,'static domain')
    driver=dict(p['driver_selection'],cc1=ccsha)
    result=dict(schema='gcc-pdp6-xordisi-repair-final-v252',checkpoint='v252',
                compiler_version='v252',parent_sha256=ANCHOR,
                cc1_sha256=ccsha,old_cc1_sha256=p['cc1_sha256'],
                private_work=str(w),private_prefix=str(prefix),compiler_build=str(build),
                driver_selection=driver,source_sha256=sources,retained_source_drift=drift,
                generated=generated,archive_sha256=p['archive_sha256'],
                tools_sha256=p['tools_sha256'],manifests=hashes,
                manifest_sha256=dict(p['manifest_sha256'],**{PARENT.name:ANCHOR},**p['manifests']),
                scripts_sha256=scripts,script_sha256=sha(__file__),
                generated_codes=563,actual_cc1_profiles=64,compiled_table_changed_codes=changed,
                natural_assembly_identical=924,natural_target_configurations=6,
                natural_xordisi_occurrences=12,strict_cases=48,new_guest_runs=24,
                static_paths=384,static_candidate_witnesses=353,
                static_witnesses_rebound=1,static_retained_witnesses_pending=352,
                static_path_states=states,static_work_queue=queue,
                static_unwitnessed_after_printer=26,
                static_context_review_required=283,dynamic_context_review_required=121,
                lowering_roots=104,qualified_observed_forms_historical=2262,
                previous_runtime_rebind_complete=True,archive_rebuild_complete=False,
                full_current_form_ledger_rebound=False,natural_image_replay_complete=False,
                synthetic_rebind_complete=False,transaction_observer_rebind_complete=False,
                producer_provenance_rebind_complete=False,
                static_context_evidence_rebind_complete=False,
                current_das_requalified=False,kcc_requalified=False,
                source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS v252: exact MD/compiled-table delta 274, 24 guest runs, 924+6 natural outputs, 26 unwitnessed')


if __name__=='__main__':main()
