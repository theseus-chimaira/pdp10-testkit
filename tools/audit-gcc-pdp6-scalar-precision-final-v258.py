#!/usr/bin/env python3
"""Bind the scalar precision repair to the old and new exact compiler.

Retain historical semantic closures, but invalidate current-compiler
binding except for the ten paths actually reprinted or repaired here.
No runtime/archive rebuild, general producer or deployment claim.
"""
import argparse
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-narrow-address-v258.py'))
S=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-scalar-width-guards-v258.py'))
P=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-scalar-precision-v258.py'))
A=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-semantic-ledger-v256.py'))
E=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-compiled-table-v250.py'))
sha,load,require=V['sha'],V['load'],V['require']
PARENT,ANCHOR,LIB=V['PARENT'],V['ANCHOR'],V['LIB']
CC=S['CC'];OLDMD='PDP6-GCC-MD-INVENTORY-20261207-V252.json'
MD='PDP6-GCC-MD-INVENTORY-20261207-V258.json'
WIDTH='PDP6-GCC-SCALAR-WIDTH-GUARDS-20261207-V258.json'
OLD='PDP6-GCC-SCALAR-PRECISION-OLD-20261207-V258.json'
NEW='PDP6-GCC-SCALAR-PRECISION-NEW-20261207-V258.json'
NARROW='PDP6-GCC-NARROW-ADDRESS-20261207-V258.json'
REBIND='PDP6-GCC-NARROW-REBIND-20261207-V258.json'
NAT='PDP6-GCC-SCALAR-PRECISION-NATURAL-20261207-V258.json'
REPORTS={
 MD:('md-v258.json','inventory-gcc-pdp6-md-v122.py','6c325f9644074af691aabfc2cf4918d4e6b691ff5941f74e802a4193d057ece8'),
 WIDTH:('width-guards-v258.json','test-gcc-pdp6-scalar-width-guards-v258.py','f26c6b7ddfe85cf98c46c8f3765f912a4edcdea3c10ac08007f3600ad60acfb5'),
 OLD:('precision-old-v258.json','test-gcc-pdp6-scalar-precision-v258.py','b453254c61cdc437cb787a0dfae208dda558543ee483b1ce960870148f7390cd'),
 NEW:('precision-new-v258.json','test-gcc-pdp6-scalar-precision-v258.py','cdc6275e0f17a579045084ab4ed48844c9e1dcd0274eca1c0131991cbba5b8a8'),
 NARROW:('narrow-v258.json','test-gcc-pdp6-narrow-address-v258.py','a4ad21a48af90ad6c037707bf1dea0f249841849a808b3ced481d306b415d471'),
 REBIND:('narrow-rebind-v258.json','audit-gcc-pdp6-narrow-rebind-v258.py','19de1c8882b88afd109cee4bfd0cea29cd844897c8b6288abe4b7a220b369519'),
 NAT:('natural-v258.json','audit-gcc-pdp6-precision-natural-v258.py','52299f0d6cfb1338317135ce5e12c9f38ce92af47246056a6ebc89f45905627f')}
CHANGED={
 'pdp10-gcc/gcc/config/pdp10/pdp10.c':('before-v258-pdp10.c','db0285988b8bf1338b7cc694ad7c7ed8fcfb55217a377a1b55c79d73c171ef3f'),
 'pdp10-gcc/gcc/config/pdp10/pdp10.md':('before-v258-pdp10.md','a1cffcde229cc853d97d1d920aeb13f3f9b2ea0db51b346a1b97245ffa157b34')}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();w=a.work
    require(sha(PARENT)==ANCHOR,'v257 anchor');p=load(PARENT)
    ancestry=dict(p['manifest_sha256'],**p['manifests'])
    for n,h in ancestry.items():require(sha(M/n)==h,'ancestry '+n)
    ancestry[PARENT.name]=ANCHOR
    require(p['static_candidate_coverage_complete'] and p['static_witnesses_rebound']==379
            and p['semantic_obligations_closed']==76,'parent domain')
    prefix=w/'prefix-v258';lib=prefix/LIB.parent;build=w/'build-v258/gcc'
    oldprefix=Path(p['private_prefix']);oldbuild=Path(p['compiler_build'])
    require(sha(lib/'cc1')==sha(build/'cc1')==CC and sha(oldprefix/LIB)==sha(oldbuild/'cc1')==p['cc1_sha256'],'compiler')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==sha(oldprefix/'bin'/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==sha(oldprefix/LIB.parent/n)==h,'retained archive '+n)
    generated={n:sha(build/n) for n in p['generated']}
    require({n for n,h in generated.items() if h!=p['generated'][n]}==
            {'insn-extract.c','insn-output.c','insn-recog.c'},'generated delta')
    for n,h in p['generated'].items():require(sha(oldbuild/n)==h,'old generated '+n)
    sources=dict(p['source_sha256']);drift={}
    for n,(old,new) in CHANGED.items():
        require(sha(w/old)==sources[n] and sha(ROOT.parent/n)==new,'repair source '+n);sources[n]=new
    for n,h in sources.items():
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
    reports={};scripts={};data={}
    for n,(f,s,h) in REPORTS.items():
        require(sha(w/f)==h,'report '+n);r=load(w/f)
        require(r['cc1_sha256']==(p['cc1_sha256'] if n in (OLD,NARROW) else CC)
                and not r['source_complete'] and not r['deployment_ready'],'report compiler '+n)
        script=sha(ROOT/'tools'/s)
        if n!=MD:require(r['parent_sha256']==ANCHOR and r['script_sha256']==script,'report identity '+n)
        reports[n]=h;scripts['tools/'+s]=script;data[n]=r
    omd=load(M/OLDMD);nmd=data[MD]
    defs=lambda m:{g['code']:(d,g) for d in m['definitions'] for g in d.get('generated',[])}
    om,nm=defs(omd),defs(nmd)
    require(len(om)==len(nm)==563 and set(om)==set(nm)
            and omd['actual_cc1_states']==nmd['actual_cc1_states']
            and len(nmd['actual_cc1_states'])==64,'MD domain')
    require({c for c in om if om[c][0]['sha256']!=nm[c][0]['sha256']}=={7,9},'definition delta')
    require(all(om[c][0]['profiles']==nm[c][0]['profiles'] for c in om),'profile delta')
    x,xops=E['decode'](oldbuild/'cc1');y,yops=E['decode'](build/'cc1')
    changed=[]
    for u,v in zip(x,y):
        c=u['code'];require(c==v['code'] and u['name']==om[c][1]['name'] and v['name']==nm[c][1]['name'],'compiled table identity')
        def sem(r):return {k:z for k,z in r.items() if k!='name'}
        if sem(u)!=sem(v):changed.append(c)
        if c in (7,9):
            require(all(u[k]==v[k] for k in u if k not in ('templates','name')),'other compiled field')
            require(v['templates']==['move %0,%W1\n\tlsh %0,%2\n\tash %0,%N2'] if c==7 else v['templates']==['move %0,%W1\n\tandi %0,%M2'],'fixed templates')
    require(changed==[7,9],'compiled change domain '+str(changed))
    print('PASS 563 compiled codes / 64 profile states; only codes 7 and 9 changed',flush=True)
    # Check all old/new C guest outcomes, sources, assembly and independent link.
    grid={(b,a,o) for b in (71,72) for a in ('base','pdp6') for o in ('O0','O1','O2','Os')}
    for n,tag,pr in ((OLD,'precision-old-v258',oldprefix),(NEW,'precision-new-v258',prefix)):
        r=data[n];require(r['fixture_sha256']==sha(P['FIXTURE']) and r['old']==(n==OLD),'fixture')
        require(len(r['rows'])==16 and {(z['bits'],z['arch'],z['opt']) for z in r['rows']}==grid,'C grid')
        for z in r['rows']:
            d=w/tag/z['cell'];bits,arch,opt=z['bits'],z['arch'],z['opt']
            A['checkfiles'](d,z,[('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),
                                 ('annotated.s','annotated_sha256'),('oracle.dobj','object_sha256'),
                                 ('guest.dxr','image_sha256'),('guest.map','map_sha256')])
            require(z['input_sha256']==r['fixture_sha256'],'fixture replay')
            raw='raw72/' if bits==72 else ''
            keys=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
            addr,expected=A['checked_guest'](d,z,[d/'crt.dobj',d/'oracle.dobj'],
                {k:V['O']['archive'](pr/LIB.parent/k) for k in keys})
            require(expected==((1,50) if n==OLD and opt!='O0' else (0,0)),'exact C failure cell')
        require(r['guest_runs']==32 and r['wrong_result_cells']==(12 if n==OLD else 0),'C result totals')
    print('PASS 24 old wrong-result model runs, 32 new successful C model runs',flush=True)
    # Exact current scalar guard/printer and execution replay.
    r=data[WIDTH];rows=S['cases']();require(r['rows']==rows and len(rows)==164,'width case set')
    tasks={};width_proofs=[]
    for n in range(27,36):
        width=36-n;mask=(1<<width)-1
        # The independent bit-position mapping of LSH/ASH and ANDI.
        # All input padding is discarded; ASH sign replicates bit width-1.
        oldbits=list(range(36));shifted=[None]*n+oldbits[:width]
        sign=shifted[-1];ash=shifted[n:]+[sign]*n
        andi=[i if mask&(1<<i) else None for i in range(36)]
        require(ash==list(range(width))+[width-1]*n
                and andi==list(range(width))+[None]*n,'width mapping')
        width_proofs.append(dict(count=n,width=width,sign_bit_sources=ash,zero_bit_sources=andi))
    require(len(r['profiles'])==4 and {z['profile'] for z in r['profiles']}==A['PROFILES'],'width profiles')
    for z in r['profiles']:
        name=z['profile'];arch,bits=name.split('-');d=w/'width-guards-r3-v258'/name
        A['checkfiles'](d,z,[('printer.s','printer_sha256'),('probe.dobj','object_sha256'),
                             ('probe.gdb','script_sha256'),('seed.s','seed_sha256'),('gdb.log','log_sha256')])
        require((d/'probe.gdb').read_text()==S['script'](arch,int(bits),rows),'width script')
        printed,words,prices=S['parse_print'](d,rows)
        require(A['canonical'](prices)==z['prices'] and len(printed)==z['positive']==144 and z['negative']==20,'width prices')
        obj=V['O']['object_data'](V['O']['words'](d/'probe.dobj'))
        require(list(obj['text'])==words and not obj['relocs'] and not obj['data'] and not obj['bss'],'width encoding')
        if arch!='pdp6':continue
        for code in (7,9):
            for n in range(27,36):
                group=[f for c,seq in printed if c['code']==code and c['n']==n and c['volatile']==1
                       and (c['x']==0 or c['a']==14 and c['x']==14) for f in S['vectors'](c,seq)]
                require(len(group)==4*(1<<(36-n)),'exhaustive retained domain')
                for i in range(0,len(group),100):tasks['%s-%d-%d-guest-%03d'%(name,code,n,i//100)]=(name,code,n,group[i:i+100],False)
                tasks['%s-%d-%d-neg-000'%(name,code,n)]=(name,code,n,group[:1],True)
    require(len(tasks)==len(r['guests'])==224 and {g['cell'] for g in r['guests']}==set(tasks),'width guest set')
    for g in r['guests']:
        d=w/'width-guards-r3-v258'/g['cell'];name,code,n,group,negative=tasks[g['cell']]
        require((g['profile'],g['code'],g['n'],g['checks'],g['negative'])==(name,code,n,len(group),negative),'width guest identity')
        require((d/'oracle.s').read_text()==V['V']['harness'](group,negative) and sha(d/'oracle.s')==g['source_sha256'],'width oracle')
        objs=[d/('%d.dobj'%i) for i in range(2)]
        require([sha(o) for o in objs]==g['objects'],'width objects')
        addr,expected=A['checked_guest'](d,g,objs,{})
        require(expected==((1,1) if negative else (0,0)),'width result')
    require(r['positive_controls']==576 and r['negative_controls']==80 and r['positive_checks']==32704
            and r['guest_runs']==448 and sum(g['negative'] for g in r['guests'])==36,'width totals')
    print('PASS 576 current widths, 80 rejects, 448 width guest outcomes',flush=True)
    # Fresh current narrow printer data link to the old guest evidence.
    old=data[NARROW];new=data[REBIND]
    require(new['old_report_sha256']==reports[NARROW] and new['inventory_sha256']==reports[MD]
            and new['proofs']==old['proofs'] and new['retained_guest_runs']==old['guest_runs']==200
            and new['retained_positive_checks']==old['positive_checks']==16800,'narrow rebind')
    require(len(new['proofs'])==8 and len(new['profiles'])==4 and new['strict_cases']==200,'narrow domain')
    for o,z in zip(old['profiles'],new['profiles']):
        d=w/'narrow-rebind-v258'/z['profile'];arch,bits=z['profile'].split('-')
        A['checkfiles'](d,z,[('printer.s','printer_sha256'),('probe.dobj','object_sha256'),
                             ('probe.gdb','script_sha256'),('seed.s','seed_sha256'),('gdb.log','log_sha256')])
        require(all(o[k]==z[k] for k in o if k!='log_sha256'),'retained exact printer')
        require((d/'probe.gdb').read_text()==V['script'](arch,int(bits),V['cases']()),'narrow script')
        actual=[tuple(map(int,l.split()[1:])) for l in (d/'gdb.log').read_text().splitlines() if l.startswith('CASE ')]
        require(actual==[(i,c['code'],c['alt'],1) for i,c in enumerate(old['rows'])],'current narrow strict')
    for proof in new['proofs']:
        d=nm[proof['code']][0];want=V['proof'](d,proof['code'],proof['alternative'])
        require(d['sha256']==proof['definition_sha256'] and want=={k:proof[k] for k in want},'narrow proof')
    for g in old['guests']:
        d=w/'narrow-r2-v258'/g['cell'];objs=[d/('%d.dobj'%i) for i in range(2)]
        require(sha(d/'oracle.s')==g['source_sha256'] and [sha(o) for o in objs]==g['objects'],'narrow guest')
        A['checked_guest'](d,g,objs,{})
    # Retained grid was actually recompiled, not merely compared reports.
    nat=data[NAT];ref=M/'PDP6-GCC-XORDISI-NATURAL-20261207-V252.json'
    require(nat['baseline_sha256']==sha(ref)==ancestry[ref.name] and nat['identical']==924 and nat['changed']==0,'natural counts')
    base={z['cell']:z for z in load(ref)['rows']}
    require(len(nat['rows'])==len(base)==924 and {z['cell'] for z in nat['rows']}==set(base),'natural domain')
    for z in nat['rows']:
        src=oldprefix.parent/'natural-v252'/z['cell'];d=w/'natural-v258'/z['cell'];o=base[z['cell']]
        A['checkfiles'](d,z,[('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('command.json','command_sha256')])
        A['checkfiles'](src,o,[('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('command.json','command_sha256')])
        cmd=load(src/'command.json');cmd[0]=str(prefix/LIB)
        require(load(d/'command.json')==cmd and z['identical'] and z['source_sha256']==o['source_sha256']
                and z['old_assembly_sha256']==z['assembly_sha256']==o['assembly_sha256'],'natural identity')
    print('PASS eight narrow rebinds and 924 identical natural outputs',flush=True)
    # Keep the exact original grouping and map the two anonymous
    # changed definitions by code and alternative, not by old hashes.
    current={(r['code'],r['alternative']) for r in new['proofs']}|{(7,0),(9,0)}
    require(len(current)==10,'current closure domain')
    static=copy.deepcopy(p['static_witness_ledger']);mapped={};retained=0;states=Counter()
    for q in static:
        k=(q['code'],q['alternative']);d=nm[q['code']][0]
        if q['code'] in (7,9):
            oldid=q['id'];alt=d['alternatives'][q['alternative']]
            q.update(id=alt['id'],definition=d['id'],definition_sha256=d['sha256'],
                     constraints=alt['constraints'],guard=d['guard'],profiles=d['profiles'])
            mapped[oldid]=q['id']
        q['previous_evidence_report']=q['evidence_report'];q['previous_evidence_sha256']=q['evidence_sha256']
        q['current_compiler_rebound']=k in current
        if k in current:
            report=WIDTH if q['code'] in (7,9) else REBIND
            status='repaired-scalar-width-context' if q['code'] in (7,9) else 'narrow-address-rebound-context'
            q.update(status=status,evidence_checkpoint=258,evidence_report=report,
                     evidence_sha256=reports[report],current_compiler_sha256=CC)
        elif q['status'] not in ('split-only','zero-output'):
            # No stale witness may be presented as current.
            q['current_compiler_sha256']=None
            retained+=1
        states[q['status']]+=1
    require(len(mapped)==2 and len(static)==384 and len({q['id'] for q in static})==384,'static mapping')
    require(sum(q['current_compiler_rebound'] for q in static)==10,'current static paths')
    # The five non-candidate paths are dispositions, not witnesses.
    require(sum(1 for q in static if q['status'] not in ('split-only','zero-output','zero-output-template'))>=379,'static domain')
    ledger=copy.deepcopy(p['semantic_ledger']);seen=set()
    by_id={q['id']:q for q in static}
    for g in ledger:
        for q in g['paths']:
            k=(q['code'],q['alternative']);was=q['semantic_state']!='open'
            q['previous_compiler_sha256']=p['cc1_sha256']
            q['current_compiler_semantic_complete']=False
            if was:q['semantic_rebind_pending']=True
            if k not in current:continue
            require(not was,'new closure was already reviewed')
            oldid=q['id'];q['id']=mapped.get(oldid,oldid);s=by_id[q['id']]
            q['definition_sha256']=s['definition_sha256'];q['candidate_witness']=s['evidence_report']
            q['candidate_witness_sha256']=s['evidence_sha256']
            report=WIDTH if q['code'] in (7,9) else REBIND
            q.update(semantic_state='reviewed-repaired-scalar-width' if q['code'] in (7,9) else 'reviewed-bounded-narrow-address',
                     semantic_report=report,semantic_report_sha256=reports[report],
                     constraints_report=report,constraints_report_sha256=reports[report],
                     current_compiler_semantic_complete=True,semantic_rebind_pending=False,
                     current_compiler_sha256=CC)
            if q['code'] in (7,9):
                q.update(supplementary_producer_report=NEW,supplementary_producer_report_sha256=reports[NEW],
                         previous_definition_id=oldid)
            seen.add(k)
        g['semantic_complete']=all(q['semantic_state']!='open' for q in g['paths'])
        g['current_compiler_semantic_complete']=all(q['current_compiler_semantic_complete'] for q in g['paths'])
    require(seen==current and len(ledger)==283 and sum(len(g['paths']) for g in ledger)==285,'ledger domain')
    require(sum(g['semantic_complete'] for g in ledger)==86
            and sum(g['current_compiler_semantic_complete'] for g in ledger)==10
            and sum(q.get('semantic_rebind_pending',False) for g in ledger for q in g['paths'])==76,'ledger closure')
    result=dict(p,checkpoint='v258',compiler_version='v258',schema='gcc-pdp6-scalar-precision-repair-final-v258',
                parent_sha256=ANCHOR,private_work=str(w),private_prefix=str(prefix),compiler_build=str(build),
                cc1_sha256=CC,old_cc1_sha256=p['cc1_sha256'],driver_selection=dict(p['driver_selection'],cc1=CC),
                source_sha256=sources,generated=generated,retained_source_drift=drift,
                compiled_table_changed_codes=changed,manifest_sha256=ancestry,manifests=reports,
                report_files={n:f for n,(f,s,h) in REPORTS.items()},scripts_sha256=scripts,script_sha256=sha(__file__),
                static_witness_ledger=static,static_path_states=dict(states),static_witnesses_rebound=10,
                static_retained_witnesses_pending=369,static_candidate_coverage_complete=False,
                static_context_evidence_rebind_complete=False,static_candidate_discovery_complete=True,
                semantic_ledger=ledger,semantic_obligations_closed=86,semantic_current_obligations_closed=10,
                semantic_current_paths_closed=10,semantic_current_paths_pending=275,
                semantic_unreviewed_current_paths=199,semantic_rebind_pending=76,
                static_context_review_required=197,boolean_obligation_domain_complete=False,
                historical_boolean_obligation_domain_complete=True,
                changed_definition_ids=mapped,scalar_width_proofs=width_proofs,
                old_wrong_result_cells=12,new_wrong_result_cells=0,
                new_static_printer_cases=776,new_static_positive_checks=32704,
                new_guest_runs=712,new_negative_guest_runs=72+32,retained_new_narrow_guest_runs=200,
                strict_semantic_positive_controls=576,strict_semantic_negative_controls=80,
                natural_assemblies_identical=924,natural_assemblies_changed=0,
                previous_runtime_rebind_complete=False,archive_rebuild_complete=False,
                producer_provenance_rebind_complete=False,full_current_form_ledger_rebound=False,
                synthetic_rebind_complete=False,transaction_observer_rebind_complete=False,
                natural_image_replay_complete=False,
                source_complete=False,deployment_ready=False)
    # The old and current paths cannot be silently merged or marked
    # all current merely because the MD code numbers are unchanged.
    require(len({g['original_id'] for g in ledger})==283 and
            {q['id'] for g in ledger for q in g['paths']}<=set(by_id),'exact ledger mapping')
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 86 historical/current reviews; ten current, 76 rebind pending, 197 original groups unreviewed')


if __name__=='__main__':main()
