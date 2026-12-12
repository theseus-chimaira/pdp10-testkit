#!/usr/bin/env python3
"""Consolidate V564-V566 under the existing finite V54 gate.

Bind the original 508 obligations, all static dispositions, the four
separate V225 floating conversions and the current source inventory.
Keep final semantic/cost admission separate from inventory completeness.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-dynamic-encoded-policy-v565.py'))
sha,read,require,classify=(V[k] for k in ('sha','read','require','classify'))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','prior','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p,b,w=arg.prefix.resolve(),arg.prior.resolve(),arg.work.resolve()
    dep=read(M/'PDP6-GCC-PHASE-G-STATIC-FIELD-POLICY-20261209-V561.json','ff788ec534a0828c946b467117858161fc01c009afc18af756c2ffbf0f28fc44')
    sys=read(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    orig=read(M/'PDP6-GCC-PHASE-G-DEPLOYMENT-20261208-V333.json','334b2edfee1483eac858ab8a68c75eed9af8fc0001b4be2eaed1c4eb5f9b5f03')
    static=read(M/'PDP6-GCC-PHASE-G-STATIC-20261208-V334.json','49d7eaa72011fd8f1144a2745a8f5f06b8eeded7e60ebaf1231bc82b0cd020a5')
    ledger=read(M/'PDP6-GCC-PRICE-LEDGER-20261206-V217.json','c40d261ba15f60e59b0498cb540236ffaa689d6468358e41e6617382e75e66e3')
    a=read(b/'index-v566.json','a894d7485abebe593e890b105b4bc9a89b976ad68e65f83e47636fe04e6a729a')
    fp=read(w/'float-v568.json','cb7d933233b89c4c209ade7f1f38b6aa2fd49da273d6d7015db589bedb435ca4')
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';ccsha=dep['compiler_sha256'];src=ROOT.parent/'pdp10-gcc'
    require(a['candidate_cc1_sha256']==fp['compiler_sha256']==ccsha and a['static_template_contracts_complete'] and a['dynamic_encoded_policy_complete'],'prior policy extent')
    def bind():
        require(sha(cc)==ccsha,'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
        for k,h in dep['source_sha256'].items():require(sha(src/k)==h,'source '+k)
        for k,h in a['price_policy_source_sha256'].items():require(sha(src/k)==h,'cost source '+k)
        require(subprocess.check_output(['git','-C',str(src),'rev-parse','HEAD'],text=True).strip()==dep['source_commit'],'source commit')
    bind()
    q=a['v531_reports']['inventory-v547'];inv=read(Path(q['path']),q['sha256'])
    require(inv['cc1_sha256']==ccsha and len(inv['definitions'])==630 and len(inv['profiles'])==64,'inventory')
    for k,h in inv['source_sha256'].items():require(sha(src/k)==h,'inventory source '+k)
    defs={r['id']:r for r in inv['definitions']}
    original={r['id'] for r in orig['source_rebind']['obligations']}
    original_static={r['id'] for r in static['static_joins']['static_paths']}
    fixed=[]
    for r in a['rows']:
        if r['group']!='semantic' or r['v531_static_family_references']:continue
        alt=r['shared_bounded_family_reference']['original_id'].rsplit('/',1)[1]
        hits=[q for q in a['static_paths'] if q['definition']==r['current_id'] and q['current_id']==r['current_id']+'/'+alt and q['code'] in r['current_codes'] and q['definition_sha256']==r['definition_sha256']]
        require(len(hits)==1,'scalar current path')
        q=hits[0];r['v531_static_family_references']=[dict(original_id=q['original_id'],kind=q['v531_static_binding']['kind'],historical_scalar_id=r['shared_bounded_family_reference']['original_id'])]
        fixed.append(r['id'])
    require(len(fixed)==2,'scalar mapping extent')
    # Validate both the current MD definition and the actual evidence
    # references, rather than preserve a stale historical gap label.
    reconciled=[]
    for r in a['rows']:
        if r['remaining']==['Exact source ID reconciliation']:
            d=defs[r['current_id']]
            require(d['sha256']==r['definition_sha256'] and {g['code'] for g in d['generated']}==set(r['current_codes']),'reconciled source')
            require(r.get('v531_static_family_references') or r.get('v531_bounded_family_evidence'),'reconciled evidence')
            r['source_id_reconciliation']=dict(previous_id=r['id'],current_id=r['current_id'],current_sha256=d['sha256'])
            r['remaining']=['final finite-domain semantic and cost applicability review']
            reconciled.append(r['id'])
    require(len(reconciled)==3,'old anonymous identity extent')
    seqs=a['dynamic_sequence_evidence'];eliminated=a['dynamic_ap_sequence_evidence']
    require(len(seqs)==1604 and len(eliminated)==36,'sequence extent')
    virtual={h for h,r in seqs.items() if r['status']=='FAIL'}
    require(len(virtual)==12,'virtual extent')
    for records,folder,prefix in ((seqs,b/'dynamic-v565',''),(eliminated,b/'ap-v566','encoded-')):
        for h,r in records.items():
            require(sha(r['source'])==h==r['sequence_sha256'],'sequence identity')
            if h in virtual and records is seqs:
                require('<ap>' in Path(r['source']).read_text(),'virtual AP identity');continue
            d=folder/(prefix+h)
            require(r['status']=='PASS_POLICY' and sha(d/'ordinary.dobj')==sha(d/'trace.dobj')==r['object_sha256'] and sha(d/'trace.log')==r['trace_sha256'],'encoded object')
            for z in r['instructions']:
                require(set(z['policy_ids']) and set(z['policy_ids'])<=set(ledger['policies']),'encoded policy')
    expected_contexts=set()
    for r in a['context_rows']:
        if r['status']=='PRINTER_OBSERVED':expected_contexts.add((r['code'],'direct',r['family'],r['profile'],r['index'],r['sequence_sha256']))
    for r in a['rows']:
        if r['group']=='dynamic' and r['v531_bounded_family_evidence']['kind']=='exact-current-printer-and-image-rebind':
            for q in r['v531_bounded_family_evidence']['profiles']:
                expected_contexts.add((r['current_codes'][0],'family',q['family'],q['profile'],q['index'],q['sequence_sha256']))
    require(len(expected_contexts)==8910,'original context extent')
    allowed={'exact-template-and-constraint-rebind','exact-template-current-narrowed-constraint','register-field-shared-policy','static-tail-shared-policy'}
    require(fp['counts']=={'PASS':16} and fp['model_runs']==32 and fp['checks']==10112 and all(v['exact'] for v in fp['price_sources'].values()),'floating evidence')
    fpdefs={}
    for c,n in ((343,'floatunsqisf2'),(344,'floatunshisf2'),(347,'floatunsqidf2'),(348,'floatunshidf2')):
        d=defs['define_insn:'+n]
        require([g['code'] for g in d['generated']]==[c] and d['classification']=='candidate','floating definition')
        require('TARGET_166' in d['action'] and 'fadr %0,' in d['action'] and 'fadri' in d['action'],'floating branch')
        fpdefs[d['id']]=dict(code=c,definition_sha256=d['sha256'],guard=d['guard'],constraints=d['alternatives'][0]['constraints'],kind='V225 narrow integer-to-floating family',result_report='float-v568',timing_manifest='PDP6-GCC-NARROW-FLOAT-PRICE-20261206-V225.json',cost_policy='Retain V225 measured successful sequence domain (SF 3 words, DF 4 words); later-CPU branch excluded from PDP6; no general FP timing extrapolation')
    def validate(rows,sp,fpmap,records):
        ids=[r['id'] for r in rows]
        require(len(ids)==len(set(ids))==508 and set(ids)==original,'missing or duplicate obligation')
        ids=[r['original_id'] for r in sp]
        require(len(ids)==len(set(ids))==450 and set(ids)==original_static,'missing or duplicate static path')
        bypath={r['original_id']:r for r in sp};states=Counter()
        for r in sp:
            d=defs[r['definition']]
            require(r['definition_sha256']==d['sha256'],'stale static definition')
            require(r.get('v531_static_binding'),'missing static binding')
            if r['current_static_disposition']=='bounded_current_observation':
                k=r.get('v531_static_cost_contract',{}).get('kind')
                require(k in allowed,'missing static template policy')
                if k in ('register-field-shared-policy','static-tail-shared-policy'):
                    require(set(r['v531_static_cost_contract']['policy_ids'])<=set(ledger['policies']),'unknown static policy')
                states['executable']+=1
            elif r['current_static_disposition']=='source_disposition':states['zero-or-split']+=1
            elif r['current_static_disposition'] in ('retired_DIV_negative','retired_guard'):states['retired']+=1
            else:raise ValueError('unknown static disposition')
        require(states=={'executable':440,'zero-or-split':5,'retired':5},'static extent')
        seen=set();rootstates=Counter();apcontexts=0;apwitnesses=0;gen=set()
        for r in rows:
            d=defs[r['current_id']]
            require(r['definition_sha256']==d['sha256'],'stale definition')
            require(set(r['current_codes'])=={g['code'] for g in d['generated']},'code drift')
            require(not r['qualification_complete'],'premature acceptance')
            if r['group']=='semantic':
                refs=r['v531_static_family_references']
                require(refs and all(x['original_id'] in bypath for x in refs),'unbound semantic family')
                rootstates['semantic']+=1
            elif r['group']=='lowering':
                require(r.get('current_generator_evidence') and r['generator_code'] not in gen,'unbound lowering')
                gen.add(r['generator_code']);rootstates['lowering']+=1
            else:
                e=r['v531_encoded_policy'];require(not e.get('unresolved_sequences'),'unresolved dynamic sequence')
                if e['kind']=='elision-and-natural':require(e['contexts']==96,'elision policy')
                else:
                    require(e['kind'] in ('reviewed-encoded-contexts','reviewed-encoded-contexts-and-actual-elimination'),'dynamic policy')
                    for x in e['contexts']:
                        h=x['sequence_sha256'];key=(r['current_codes'][0],x['kind'],x['family'],x['profile'],x['index'],h)
                        require(key not in seen and h in records,'duplicate or unknown dynamic context');seen.add(key)
                        if h in virtual:
                            q=x.get('elimination_witnesses',[])
                            require(len(q)==3 and {v['displacement'] for v in q}=={-3,-1,3} and all(v['sequence_sha256'] in eliminated for v in q),'missing elimination witness')
                            apcontexts+=1;apwitnesses+=len(q)
                        else:require(records[h]['status']=='PASS_POLICY','missing encoded policy')
                rootstates['dynamic']+=1
        require(seen==expected_contexts,'missing dynamic context')
        require(rootstates=={'semantic':283,'dynamic':121,'lowering':104} and len(gen)==104 and apcontexts==48 and apwitnesses==144,'root extent')
        mapped={r['current_id'] for r in rows}|{r['definition'] for r in sp}|set(fpmap)
        require({d['id'] for d in defs.values() if d['classification']=='candidate'}<=mapped,'missing candidate definition')
        require(all(defs[k]['sha256']==v['definition_sha256'] for k,v in fpmap.items()),'stale floating definition')
        return dict(static=states,roots=rootstates,dynamic_contexts=len(seen),ap_contexts=apcontexts,ap_witnesses=apwitnesses)
    result=validate(a['rows'],a['static_paths'],fpdefs,seqs)
    def change(items,index,**kw):
        return items[:index]+[dict(items[index],**kw)]+items[index+1:]
    j=next(i for i,r in enumerate(a['static_paths']) if r['current_static_disposition']=='bounded_current_observation')
    k=next(i for i,r in enumerate(a['rows']) if r['group']=='dynamic' and isinstance(r['v531_encoded_policy'].get('contexts'),list))
    e=a['rows'][k]['v531_encoded_policy']
    ordinary_hash=next(h for h in seqs if h not in virtual)
    tests=[
        ('missing-obligation',a['rows'][1:],a['static_paths'],fpdefs,seqs),
        ('duplicate-obligation',a['rows'][:-1]+a['rows'][:1],a['static_paths'],fpdefs,seqs),
        ('stale-definition',change(a['rows'],0,definition_sha256='0'*64),a['static_paths'],fpdefs,seqs),
        ('missing-static-path',a['rows'],a['static_paths'][1:],fpdefs,seqs),
        ('missing-template-policy',a['rows'],change(a['static_paths'],j,v531_static_cost_contract={}),fpdefs,seqs),
        ('missing-dynamic-context',change(a['rows'],k,v531_encoded_policy=dict(e,contexts=e['contexts'][1:])),a['static_paths'],fpdefs,seqs),
        ('missing-encoded-form',a['rows'],a['static_paths'],fpdefs,{h:r for h,r in seqs.items() if h!=ordinary_hash}),
        ('missing-floating-family',a['rows'],a['static_paths'],{k:v for k,v in fpdefs.items() if v['code']!=343},seqs)]
    neg={}
    for n,rows,sp,fpmap,records in tests:
        try:validate(rows,sp,fpmap,records)
        except ValueError as ex:neg[n]=str(ex)
        else:raise ValueError('accepted omission/staleness '+n)
    T=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-natural-form-delta-v508.py'))
    try:classify(0,None,None,None,T['F']['V']['P'])
    except ValueError as ex:neg['unsupported-opcode']=str(ex)
    else:raise ValueError('unsupported opcode accepted')
    require(len(neg)==9,'negative controls')
    rootrefs=defaultdict(list);pathrefs=defaultdict(list)
    for r in a['rows']:rootrefs[r['current_id']].append(r['id'])
    for r in a['static_paths']:pathrefs[r['definition']].append(r['original_id'])
    complete=[]
    for d in inv['definitions']:
        k=d['id'];c=d['classification'];z=dict(id=k,definition_sha256=d['sha256'],classification=c,guard=d.get('guard'),root_refs=rootrefs[k],static_refs=pathrefs[k])
        if c=='candidate':
            require(rootrefs[k] or pathrefs[k] or k in fpdefs,'unmapped candidate')
            if k in fpdefs:z['floating_reference']=fpdefs[k]
        elif c=='excluded':
            require(d.get('exclusion_reason'),'missing exclusion reason');z['reason']=d['exclusion_reason']
        elif c=='metadata':z['reason']='machine description attribute or constants, not an instruction root'
        else:raise ValueError('unknown definition classification')
        complete.append(z)
    require(Counter(r['classification'] for r in complete)=={'candidate':533,'excluded':91,'metadata':6},'definition extent')
    a.update(schema='gcc-pdp6-policy-consolidate-v567',policy_index_validation=result,policy_index_negative_controls=neg,semantic_scalar_id_rebinds=fixed,stale_anonymous_id_rebinds=reconciled,static_contracts_bound=440,dynamic_policy_roots_bound=121,pre_elimination_only_sequences=12,actual_encoded_dynamic_witness_instances=a['dynamic_encoded_instruction_instances']+a['dynamic_ap_instruction_instances'],all_definition_references=complete,floating_definition_references=fpdefs,definition_reference_complete=True,qualification_complete=False,release_ready=False,full_context_complete=False,script_sha256=sha(__file__))
    bind()
    with arg.output.open('x') as out:json.dump(a,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',result,'630 definition references, floating roots',len(fpdefs),'negative controls',neg,'scalar IDs',len(fixed),'old reconciliation',len(reconciled),flush=True)
if __name__=='__main__':main()
