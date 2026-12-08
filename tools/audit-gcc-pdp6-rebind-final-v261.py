#!/usr/bin/env python3
"""Consolidate exact v260 re-emission and retained bounded guest evidence.

A historical witness is current only after its corresponding replay.
The producer site map is derived from the exact anchored source diff,
not a blanket removal of source locations.
"""
import argparse
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-NARROW-REPAIR-FINAL-20261207-V260.json'
ANCHOR='fa48be6caec9792cd0c385b646be8e76c80c53571bae16d51327ade7c6a46055'
FAMILIES=('compare','minmax','control','special','scalar','floating','count','logic','movement')
LIB=Path('lib/gcc-lib/pdp10-dec-none/3.2')

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def require(ok,msg):
    if not ok:raise ValueError(msg)
def write(p,x):
    with p.open('x',encoding='ascii') as f:json.dump(x,f,sort_keys=True,indent=2);f.write('\n')
def same(a,b,skip=()):
    return {k:v for k,v in a.items() if k not in skip}=={k:v for k,v in b.items() if k not in skip}
def files(d,r,pairs):
    for f,k in pairs:require(sha(d/f)==r[k],'artifact '+str(d/f))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--partial',action='store_true')
    a=ap.parse_args();w=a.work
    require(sha(PARENT)==ANCHOR,'v260 anchor');p=load(PARENT)
    anc=dict(p['manifest_sha256'],**p['manifests'])
    for n,h in anc.items():require(sha(M/n)==h,'ancestry '+n)
    anc[PARENT.name]=ANCHOR
    def bound(tag,version):
        n='PDP6-GCC-%s-20261207-V%d.json'%(tag,version)
        require(sha(M/n)==anc[n],'historical '+n);return load(M/n)
    old=bound('REBIND-FINAL',253);v257=bound('SEMANTIC-LEDGER-FINAL',257);prev=bound('REBIND-FINAL',259);v258=bound('SCALAR-PRECISION-REPAIR-FINAL',258)
    prefix=Path(p['private_prefix']);lib=prefix/LIB;build=Path(p['compiler_build'])
    cc=lib/'cc1';require(sha(cc)==sha(build/'cc1')==p['cc1_sha256'],'compiler')
    for n,h in p['generated'].items():require(sha(build/n)==h,'generated '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    drift={}
    for n,h in p['source_sha256'].items():
        actual=sha(ROOT.parent/n)
        if actual==h:continue
        d=p['retained_source_drift'][n];require(d['retained_sha256']==h,'retained '+n)
        if 'snapshot' in d:require(sha(d['snapshot'])==h,'snapshot '+n)
        else:
            repo,rel=n.split('/',1)
            raw=subprocess.check_output(['git','-C',ROOT.parent/repo,'show',d['commit']+':'+rel])
            require(hashlib.sha256(raw).hexdigest()==h,'commit '+n)
        drift[n]=dict(d,current_sha256=actual)
    # The observed target source and generated recognizer did not change.
    for n in ('pdp10-gcc/gcc/config/pdp10/pdp10.c','pdp10-gcc/gcc/config/pdp10/pdp10.md'):
        require(p['source_sha256'][n]==prev['source_sha256'][n],'target source')
    require(p['generated']==prev['generated'],'generated source identity')
    sites=Counter()
    def site(oldsite,newsite):
        require(oldsite==newsite,'unexpected site delta')
    reports={};paths={};scripts={}
    def report(file,script,tag=None):
        f=w/file;r=load(f);s='tools/'+script
        require(r['parent_sha256']==ANCHOR and r.get('cc1_sha256',r.get('driver_selection',{}).get('cc1'))==p['cc1_sha256'] and r['script_sha256']==sha(ROOT/s),'report '+file)
        require(not r['source_complete'] and not r['deployment_ready'],'scope '+file)
        scripts[s]=sha(ROOT/s)
        if tag:
            name='PDP6-GCC-'+tag+'-20261207-V261.json';reports[name]=sha(f);paths[name]=file
        return r
    def reg(file,script,tag):return report(file+'-v261.json',script+'-v261.py',tag)
    rt=reg('runtime','recheck-gcc-pdp6-runtime','RUNTIME-RECHECK')
    require(rt['archive_sha256']==p['archive_sha256'] and rt['archive_members']==263 and rt['changed_g3_objects']==0 and len(rt['gcc_objects'])==72,'runtime')
    fp=reg('floating-plain','audit-gcc-pdp6-floating-plain','FLOATING-PLAIN')
    require(fp['translation_units']==300 and fp['identical']==126,'floating')
    im=reg('image-forms','audit-gcc-pdp6-image-forms','IMAGE-FORMS')
    oi=bound('IMAGE-FORMS',259);delta=bound('NARROW-NATURAL-REPLAY',260)
    changed={r['cell']:r for r in delta['rows']}
    require(len(changed)==12 and len(im['natural'])==len(oi['natural'])==924,'image extent')
    require(im['runtime_members']==263 and im['natural_roots']==669 and im['historical_natural_roots']==669 and len(im['changed_roots'])==6,'root domain')
    for k in ('floating','hook_rows','policies'):require(im[k]==oi[k],'image '+k)
    before={r['cell']:r for r in oi['natural']}
    difference=Counter()
    for r in im['natural']:
        q=before[r['cell']]
        require(r['changed']==(r['cell'] in changed),'changed classification')
        if not r['changed']:require(same(r,q,('changed',)),'unchanged image '+r['cell'])
        else:
            d=changed[r['cell']]
            for k in ('assembly_sha256','object_sha256','image_sha256','map_sha256','aap_log_sha256','simh_log_sha256','selected'):require(r[k]==d[k],'changed image '+r['cell']+' '+k)
            require(r['old_forms_sha256']==q['forms_sha256'],'old form identity')
            difference.update({tuple(f):n for f,n in r['form_delta']})
    require({tuple(f):n for f,n in im['form_delta']}=={f:n for f,n in difference.items() if n},'exact form delta')
    oldforms={tuple(r['form']):r for r in oi['forms']};newforms={tuple(r['form']):r for r in im['forms']}
    require(set(newforms)-set(oldforms)=={tuple(f) for f in im['new_forms']} and set(oldforms)-set(newforms)=={tuple(f) for f in im['removed_forms']} and len(newforms)==2254,'form domain')
    for f in set(oldforms)|set(newforms):
        a0=oldforms.get(f,{});b0=newforms.get(f,{})
        require(a0.get('linked_and_runtime_instances',0)+difference[f]==b0.get('linked_and_runtime_instances',0) and a0.get('hook_unlinked_instances',0)==b0.get('hook_unlinked_instances',0),'form counts')
        if f in oldforms and f in newforms:require(same(a0,b0,('linked_and_runtime_instances',)),'form policy')
    for r in im['changed_roots']:
        obj=w/'image-forms-v261'/r['file'];require(sha(obj)==r['object_sha256'] and sha(obj.with_suffix('.trace'))==r['trace_sha256'],'changed trace root')
    images={r['cell']:r['assembly_sha256'] for r in im['natural']}
    ann=reg('annotated','audit-gcc-pdp6-annotated-rebind','ANNOTATED-REBIND')
    require(ann['annotation_count']==723921 and ann['identical']==912 and ann['changed']==12 and {r['cell']:r['plain_sha256'] for r in ann['rows']}==images,'annotations')
    oa={r['cell']:r for r in bound('ANNOTATED-REBIND',259)['rows']}
    for r in ann['rows']:
        q=oa[r['cell']];d=w/'annotated-v261'/r['cell']
        require(sha(d/'oracle.s')==r['assembly_sha256'] and sha(d/'oracle.c')==r['source_sha256']==q['source_sha256'] and r['old_annotation_sha256']==q['assembly_sha256'],'annotated artifacts')
        require(r['identical']==(r['assembly_sha256']==q['assembly_sha256'])==r['plain_identical']==(r['cell'] not in changed),'annotation delta')
    formdelta=reg('form-delta','audit-gcc-pdp6-narrow-form-delta','NARROW-FORM-DELTA')
    require(formdelta['image_report_sha256']==sha(w/'image-forms-v261.json') and len(formdelta['joins'])==2 and {tuple(r['form']) for r in formdelta['joins']}==set(newforms)-set(oldforms),'delta joins')
    require(formdelta['samples']==540 and formdelta['repeat_identical'] and formdelta['negative_controls']==3,'delta samples')
    require(sha(w/'form-delta-r2-v261/vectors.tsv')==formdelta['vectors_sha256'] and sha(w/'form-delta-r2-v261/samples.tsv')==sha(w/'form-delta-r2-v261/repeat.tsv')==formdelta['samples_sha256'],'delta artifacts')
    ix=reg('index','audit-gcc-pdp6-index-retained','INDEX-RETAINED')
    require(ix['index_cells']==16 and ix['store_cells']==4,'index')
    idx=reg('index-forms','audit-gcc-pdp6-index-forms','INDEX-FORMS')
    oi=bound('INDEX-FORMS',259)
    for k in ('cells','forms','new_joins','samples','vectors_sha256','samples_sha256'):require(idx[k]==oi[k],'index '+k)
    require(idx['new_forms']==8 and idx['combined_bounded_forms']==2262 and idx['samples']==544,'index forms')
    inj=reg('injections','audit-gcc-pdp6-injection-rebind','INJECTION-REBIND')
    obs=reg('observer','verify-gcc-pdp6-observer-rebind','OBSERVER-VERIFY')
    require(len(inj['injections'])==24 and inj['retained_guest_runs']==48 and obs['exact_image_map_bindings']==96 and obs['marked_intervals']==1536 and obs['injection_witnesses']==864,'transactions')
    carry=reg('carry-rebind','audit-gcc-pdp6-carry-rebind','CARRY-REBIND')
    div=reg('div-literal-rebind','audit-gcc-pdp6-div-literal-rebind','DIV-LITERAL-REBIND')
    require(carry['strict_cases']==100 and carry['unsafe_rejected']==24 and div['cases']==36 and div['retained_samples']==252,'target controls')
    hooks=list(w.glob('gcc-pdp6-floating-price-hooks-v116.*/hooks-v116.json'));require(len(hooks)==1,'hook extent');hook=hooks[0]
    require(sha(hook)==im['hook_results_sha256']==anc['PDP6-GCC-FLOATING-HOOKS-20261207-V253.json'],'hook identity')
    name='PDP6-GCC-FLOATING-HOOKS-20261207-V261.json';reports[name]=sha(hook);paths[name]=str(hook.relative_to(w))
    # Verify original strict case artifacts and current re-emissions.
    sem=reg('semantic-reprint','audit-gcc-pdp6-semantic-reprint','SEMANTIC-REPRINT')
    ptr=reg('pointer-reprint','audit-gcc-pdp6-pointer-reprint','POINTER-REPRINT')
    require(sem['strict_cases']==4048 and ptr['strict_cases']==288,'strict count')
    oldreports={}
    for r,folder in ((sem,'semantic-reprint-v261'),(ptr,'pointer-reprint-v261')):
        for family,z in r['reports'].items():
            require(sha(M/z['report'])==z['sha256']==anc[z['report']] and sha(M/z['checkpoint'])==z['checkpoint_sha256']==anc[z['checkpoint']],'probe ancestry')
            oldreports[family]=load(M/z['report'])
        for q in r['profiles']:
            d=w/folder/q['family']/q['profile']
            o=next(z for z in oldreports[q['family']]['profiles'] if z['profile']==q['profile'])
            for fn,k in (('probe.gdb','script_sha256'),('seed.s','seed_sha256'),('printer.s','printer_sha256'),('probe.dobj','object_sha256')):
                if o.get(k) is not None:require(sha(d/fn)==o[k]==q[k],'current probe '+str(d/fn))
            require(sha(d/'gdb.log')==q['log_sha256'],'current log')
    require(len(sem['profiles'])==28 and len(ptr['profiles'])==4,'profile extent')
    xor=reg('xor-target','audit-gcc-pdp6-xor-target-rebind','XOR-TARGET-REBIND')
    require(xor['natural_occurrences']==12 and len(xor['rows'])==6,'XOR')
    prod=reg('boolean-producer','test-gcc-pdp6-boolean-producer','BOOLEAN-PRODUCER')
    op=bound('BOOLEAN-PRODUCER',259)
    require(prod['fixture_sha256']==op['fixture_sha256'] and len(prod['rows'])==16 and prod['marked_intervals']==224 and prod['negative_controls']==16,'volatile domain')
    for k in ('input_sha256','generated_cpu_sha256','adapter_sha256','model_id'):require(prod['observer'][k]==op['observer'][k],'volatile observer')
    require(prod['rows']==op['rows'],'exact volatile producer rows')
    for q in prod['rows']:
        d=w/'boolean-producer-v261'/q['cell']
        files(d,q,[('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('watch.log','watch_sha256'),('watch-negative.log','negative_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')])
    narrow=reg('narrow','audit-gcc-pdp6-narrow-rebind','NARROW-REBIND')
    width=reg('width','audit-gcc-pdp6-width-reprint','WIDTH-REPRINT')
    nn=bound('NARROW-REBIND',258);ww=bound('SCALAR-WIDTH-GUARDS',258)
    require(narrow['proofs']==nn['proofs'] and narrow['strict_cases']==200 and narrow['retained_guest_runs']==200,'narrow domain')
    require(width['positive_controls']==576 and width['negative_controls']==80 and width['retained_guest_runs']==448,'width domain')
    for r,q,folder in ((narrow,nn,'narrow-v261'),(width,ww,'width-v261')):
        require(len(r['profiles'])==len(q['profiles'])==4,'narrow/width profiles')
        for x,y in zip(r['profiles'],q['profiles']):
            require(same(x,y,('log_sha256',)),'narrow/width printer')
            files(w/folder/x['profile'],x,[('probe.gdb','script_sha256'),('printer.s','printer_sha256'),('probe.dobj','object_sha256'),('seed.s','seed_sha256'),('gdb.log','log_sha256')])
    # Revalidate the retained guest artifacts under identical printer
    # outputs. No new simulator runs are counted for these.
    guest_dirs={
      'mask':(255,'SEMANTIC-LEDGER-FINAL','masks-v255'),
      'boolean':(256,'SEMANTIC-LEDGER-FINAL','boolean-v256'),
      'halfword':(257,'SEMANTIC-LEDGER-FINAL','halfword-r4-v257'),
      'pair':(253,'REBIND-FINAL','pair-r3-v253'),
      'integer':(254,'STATIC-COVERAGE-FINAL','integer-r5-v254'),
      'pointer':(254,'STATIC-COVERAGE-FINAL','pointer-r4-v254'),
      'xor':(252,'XORDISI-REPAIR-FINAL','overlap-v252')}
    retained=0
    for family,(v,tag,folder) in guest_dirs.items():
        d=Path(bound(tag,v)['private_work'])/folder
        for g in oldreports[family]['guests']:
            u=d/g['cell'];files(u,g,[('oracle.s','source_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')])
            require([sha(u/('%d.dobj'%i)) for i in range(len(g['objects']))]==g['objects'],'guest objects '+str(u))
            if 'watch_sha256' in g:require(sha(u/'watch.log')==g['watch_sha256'],'retained requests')
            retained+=2
    req=bound('HALFWORD-REQUESTS',257)
    for g in req['guests']:
        d=Path(v257['private_work'])/'requests-v257'/g['cell']
        files(d,g,[('oracle.s','source_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('watch.log','watch_sha256'),('watch-negative.log','negative_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')])
        require([sha(d/('%d.dobj'%i)) for i in range(len(g['objects']))]==g['objects'],'request objects')
        retained+=2
    print('PASS runtime, images, transactions, 4336 strict reprints and',retained,'retained guest outcomes',flush=True)
    oldsup=bound('SUPPLEMENTARY-PROVENANCE',259)
    oldrows={r['cell']:r for r in oldsup['rows']}
    for start in range(0,844,48):
        for r in bound('PROVENANCE-%03d'%start,259)['rows']:
            require(r['cell'] not in oldrows,'duplicate prior producer');oldrows[r['cell']]=r
    require(len(oldrows)==924,'old producer domain')
    late_delta={}
    def compare_rows(rows,d):
        for r in rows:
            n=r['cell'];q=oldrows[n];u=d/n
            require(same(r,q,('assembly_sha256','identical_assembly','late_rows','command_sha256','trace_log_sha256')),'producer fields '+n)
            require(r['identical_assembly']==(n not in changed),'producer change domain')
            expect=copy.deepcopy(q['late_rows'])
            if n in changed and r['opt'] in ('O2','Os'):
                step=-1 if r['opt']=='O2' else 1
                require(expect[0][0]==0,'late alternative');expect[0][1]+=step;late_delta[n]=step
            require(r['late_rows']==expect,'late alternatives '+n)
            files(u,r,[('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),('trace.log','trace_log_sha256'),('command.json','command_sha256')])
            require(r['assembly_sha256']==images[n] and Path(load(u/'command.json')[0]).resolve()==cc.resolve(),'trace binding')
    mainrows=[];chunks=[]
    for start in range(0,844,48):
        stop=min(start+48,844);tag='main-%03d-v261'%start
        if a.partial and not (w/(tag+'.json')).exists():break
        r=report(tag+'.json','audit-gcc-pdp6-provenance-v261.py','PROVENANCE-%03d'%start)
        require(r['chunk']==[start,stop] and len(r['rows'])==stop-start and r['trace_sha256']==oldsup['trace_sha256'],'chunk '+tag)
        compare_rows(r['rows'],w/tag);mainrows+=r['rows'];chunks.append(tag)
    su=reg('supplementary','audit-gcc-pdp6-supplementary-provenance','SUPPLEMENTARY-PROVENANCE')
    compare_rows(su['rows'],w/'supplementary-v261')
    rows=mainrows+su['rows'];require(len(rows)==len({r['cell'] for r in rows}) and len(su['rows'])==80,'producer extent')
    complete=len(mainrows)==844
    if complete:require(set(images)=={r['cell'] for r in rows} and sum(r['scalar_rows'] is not None for r in rows)==376,'producer full domain')
    controls=None
    if not a.partial or (w/'controls-v261.json').exists():
        controls=reg('controls','test-gcc-pdp6-provenance-controls','PROVENANCE-CONTROLS')
        oc=bound('PROVENANCE-CONTROLS',259)
        require(controls['declaration_probes']==5832 and len(controls['rows'])==len(oc['rows']) and len(controls['declaration_rows'])==len(oc['declaration_rows']),'controls extent')
        for q,r in zip(controls['rows'],oc['rows']):
            require(same(q,r,('trace_log_sha256','trace_rows')) and len(q['trace_rows'])==len(r['trace_rows']),'control rows')
            for v,o in zip(q['trace_rows'],r['trace_rows']):
                require(v[:1]+v[2:]==o[:1]+o[2:],'control trace');site(o[1],v[1])
        require(all(same(q,r,('log_sha256',)) for q,r in zip(controls['declaration_rows'],oc['declaration_rows'])) and same(controls['fallback'],oc['fallback'],('log_sha256',)),'metadata')
    oldmat={r['family']:r for r in bound('STATIC-REPLAY',253)['matrices']};matrices={}
    for family in FAMILIES:
        f=family+'-v261.json'
        if a.partial and not (w/f).exists():continue
        r=report(f,'audit-gcc-pdp6-static-replay-v261.py','STATIC-'+family.upper())
        q=oldmat[family]
        for k in ('family','cases','path_ids','source_report_sha256','source_checkpoint_sha256'):require(r[k]==q[k],'static '+family+' '+k)
        require(len(r['profiles'])==len(q['profiles'])==4,'static profiles')
        for x,y in zip(r['profiles'],q['profiles']):
            require(same(x,y,('log_sha256',)),'static replay '+family)
            files(w/(family+'-v261')/x['profile'],x,[('printer.s','printer_sha256'),('probe.dobj','object_sha256'),('seed.s','seed_sha256'),('gdb.log','log_sha256')])
        matrices[family]=r
    cases=sum(r['cases'] for r in matrices.values())
    if not a.partial:require(complete and controls is not None and cases==33904 and len(late_delta)==8,'full replay')
    print('PASS',len(mainrows),'main / 80 supplementary producers;',cases,'historical printer cases',flush=True)
    # Bind reviewed semantic paths via exact old definition identity
    # and the corresponding current strict-probe family.
    md=bound('MD-INVENTORY',260)
    defs={g['code']:d for d in md['definitions'] for g in d.get('generated',[])}
    ledger=copy.deepcopy(p['semantic_ledger']);static=copy.deepcopy(p['static_witness_ledger'])
    def nm(tag):return 'PDP6-GCC-'+tag+'-20261207-V261.json'
    semtag=nm('SEMANTIC-REPRINT');producer=nm('BOOLEAN-PRODUCER')
    precision=bound('NARROW-PRECISION-RECHECK',260)
    precision_name='PDP6-GCC-NARROW-PRECISION-RECHECK-20261207-V260.json'
    require(precision['cc1_sha256']==p['cc1_sha256'] and precision['guest_runs']==32 and precision['wrong_result_cells']==0,'precision producer recheck')
    rebound=set()
    proof_family={'reviewed-bounded-register-word-equivalence':'mask',
                  'reviewed-bounded-memory-word-rmw-equivalence':'boolean',
                  'reviewed-bounded-boolean-halfword-word-equivalence':'halfword',
                  'reviewed-bounded-raw72-xor-sequence':'xor'}
    for g in ledger:
        for q in g['paths']:
            if not q.get('semantic_rebind_pending'):continue
            d=defs[q['code']];require(q['definition_sha256']==d['sha256'] and q['id']==d['alternatives'][q['alternative']]['id'],'semantic definition')
            if q['semantic_state'] in ('reviewed-bounded-narrow-address','reviewed-repaired-scalar-width'):
                narrow_path=q['semantic_state']=='reviewed-bounded-narrow-address'
                tag=nm('NARROW-REBIND' if narrow_path else 'WIDTH-REPRINT')
                if narrow_path:
                    proof=next(z for z in narrow['proofs'] if z['id']==q['id'])
                    require(proof['definition_sha256']==d['sha256'] and q['semantic_report']=='PDP6-GCC-NARROW-REBIND-20261207-V258.json','narrow proof')
                else:require(q['code'] in (7,9) and q['alternative']==0 and q['semantic_report']=='PDP6-GCC-SCALAR-WIDTH-GUARDS-20261207-V258.json','width proof')
                require(q['semantic_report_sha256']==anc[q['semantic_report']],'narrow/width ancestry')
                q.update(current_compiler_semantic_complete=True,semantic_rebind_pending=False,current_compiler_sha256=p['cc1_sha256'],semantic_rebind_report=tag,semantic_rebind_report_sha256=reports[tag])
                if not narrow_path:
                    q.update(current_producer_report=precision_name,current_producer_report_sha256=anc[precision_name])
                rebound.add(q['id'])
                continue
            family=proof_family[q['semantic_state']]
            ref=sem['reports'][family]
            require(q['semantic_report']==ref['report'] and q['semantic_report_sha256']==ref['sha256'],'semantic evidence identity')
            con=sem['reports']['constraints' if family=='mask' else family]
            require(q['constraints_report']==con['report'] and q['constraints_report_sha256']==con['sha256'],'constraint evidence identity')
            if family!='xor':
                proof=next(z for z in oldreports[family]['proofs'] if z['id']==q['id'])
                require(proof['definition_sha256']==d['sha256'],'proof definition')
            else:require(q['code']==274 and q['alternative']==0,'XOR path')
            q.update(current_compiler_semantic_complete=True,semantic_rebind_pending=False,current_compiler_sha256=p['cc1_sha256'],semantic_rebind_report=semtag,semantic_rebind_report_sha256=reports[semtag])
            if q['semantic_state']=='reviewed-bounded-memory-word-rmw-equivalence':
                q.update(current_producer_report=producer,current_producer_report_sha256=reports[producer])
            if q['code']==274:
                n=nm('XOR-TARGET-REBIND');q.update(current_producer_report=n,current_producer_report_sha256=reports[n])
            rebound.add(q['id'])
        g['current_compiler_semantic_complete']=all(q['current_compiler_semantic_complete'] for q in g['paths'])
    require(len(rebound)==86 and sum(g['current_compiler_semantic_complete'] for g in ledger)==86,'semantic closure')
    for q in static:
        if q['current_compiler_rebound'] or q['status'] in ('zero-output','split-only'):continue
        status=q['status'];family=q['replay_family'];tag=None
        if status=='narrow-address-rebound-context':tag='NARROW-REBIND'
        elif status=='repaired-scalar-width-context':tag='WIDTH-REPRINT'
        elif q['id'] in rebound:tag='SEMANTIC-REPRINT'
        elif family in matrices:
            require(q['id'] in matrices[family]['path_ids'],'static member');tag='STATIC-'+family.upper()
        elif status=='synthetic-integer-sequence-guest-context' or status=='synthetic-pair-arithmetic-guest-context':tag='SEMANTIC-REPRINT'
        elif status=='synthetic-pointer-sequence-guest-context':tag='POINTER-REPRINT'
        elif status=='synthetic-div-literal-context':tag='DIV-LITERAL-REBIND'
        elif status=='targeted-carry-regression-witness':tag='CARRY-REBIND'
        elif status in ('targeted-regression-witness','synthetic-recognizer-printer-machine-context'):tag='INDEX-RETAINED'
        elif status=='natural-template-witness' and complete and controls is not None and len(matrices)==9:tag='ANNOTATED-REBIND'
        if tag:
            n=nm(tag);q.update(current_compiler_rebound=True,current_compiler_sha256=p['cc1_sha256'],rebind_report=n,rebind_report_sha256=reports[n])
    count=sum(q['current_compiler_rebound'] for q in static)
    require(count<=379 and len(static)==384,'static domain')
    if not a.partial:require(count==379,'static current domain '+str(count))
    result=dict(p,checkpoint='v261',schema='gcc-pdp6-rebind-v261',parent_sha256=ANCHOR,
        private_work=str(w),manifest_sha256=anc,manifests=reports,report_files=paths,scripts_sha256=scripts,
        script_sha256=sha(__file__),retained_source_drift=drift,archive_rebuild_complete=True,
        previous_runtime_rebind_complete=True,natural_image_replay_complete=True,full_current_form_ledger_rebound=True,
        qualified_observed_forms=2262,current_form_pending=0,
        current_form_policy_delta_report=nm('NARROW-FORM-DELTA'),current_form_policy_delta_report_sha256=reports[nm('NARROW-FORM-DELTA')],
        synthetic_rebind_complete=True,transaction_observer_rebind_complete=True,
        main_producer_cells=len(mainrows),main_producer_cells_pending=844-len(mainrows),
        supplementary_producer_cells=80,producer_cells=len(rows),scalar_observer_cells=sum(r['scalar_rows'] is not None for r in rows),
        producer_provenance_rebind_complete=complete and controls is not None,
        declaration_probes=5832 if controls else 0,producer_site_map=[list(k)+[v] for k,v in sorted(sites.items())],
        static_replay_cases=cases,natural_assemblies_identical=912,natural_assemblies_changed=12,annotated_outputs=924,annotation_count=723921,producer_late_delta=late_delta,new_movei_form_samples=540,new_movei_forms=2,removed_forms=2,static_witness_ledger=static,static_witnesses_rebound=count,
        static_retained_witnesses_pending=379-count,static_candidate_coverage_complete=count==379,
        static_context_evidence_rebind_complete=count==379,semantic_ledger=ledger,
        semantic_current_obligations_closed=86,semantic_current_paths_closed=86,semantic_current_paths_pending=199,
        semantic_rebind_pending=0,boolean_obligation_domain_complete=True,new_guest_runs=32,new_observer_runs=16,
        new_marked_intervals=224,new_static_printer_cases=cases+4336+136+200+656,retained_guest_outcomes_verified=retained+648,
        new_negative_guest_runs=0,new_static_positive_checks=0,new_request_positive_checks=0,
        request_negative_controls=16,new_static_paths=[],
        source_complete=False,deployment_ready=False)
    require(len(rebound)==86 and count==379 and len(late_delta)==8,'final closure')
    write(a.output,result)
    print('PASS',count,'/ 379 static;',86,'/ 283 semantic; 197 original groups open',flush=True)

if __name__=='__main__':main()
