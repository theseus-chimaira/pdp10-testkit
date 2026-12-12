#!/usr/bin/env python3
"""Join current V489 exact word, stack and generator evidence.

This closes the listed bounded V510 gaps, not all Phase G acceptance
obligations. Preserve historical producer observations as historical.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def require(ok,msg):
    if not ok:raise ValueError(msg)

def read(p,h=None):
    if h is not None:require(sha(p)==h,'anchor '+str(p))
    return json.loads(Path(p).read_text())

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p=arg.prefix.resolve();w=arg.work.resolve()
    dep=read(M/'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json','fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f')
    sys=read(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    old=read(M/'PDP6-GCC-PHASE-G-CURRENT-CONTEXT-20261209-V510.json','b143c075c1b94ff254ac1d1b9aedd95b5d5cf40372abd2d72920662108e6343d')
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';ccsha=dep['compiler_sha256']
    def bind():
        require(sha(cc)==ccsha==old['compiler_sha256'],'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'installed '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
        for f,h in dep['source_sha256'].items():require(sha(ROOT.parent/'pdp10-gcc'/f)==h,'source '+f)
        for f,h in dep['generated_sha256'].items():require(sha(Path(dep['work'])/'build-v489/gcc'/f)==h,'generated '+f)
        require(subprocess.check_output(['git','-C',str(ROOT.parent/'pdp10-gcc'),'rev-parse','HEAD'],text=True).strip()==dep['source_commit'],'source commit')
    bind()
    for r in old['reports'].values():require(sha(Path(r['path']))==r['sha256'],'historical report '+r['path'])
    anchor=old['reports']['acceptance-v509'];a=read(Path(anchor['path']),anchor['sha256'])
    require(len(a['rows'])==508 and a['candidate_cc1_sha256']==ccsha and not a['qualification_complete'],'prior obligations')
    scripts={
      'price-v511':'audit-gcc-pdp6-natural-word-gap-v511.py',
      'stack-v512':'test-gcc-pdp6-loadhi-stack-v512.py',
      'stack-v513':'test-gcc-pdp6-loadhi-stack-v513.py',
      'generators-v514':'audit-gcc-pdp6-current-generators-v514.py',
      'probe-v515':'audit-gcc-pdp6-residual-host-v436.py',
      'guest-v515':'test-gcc-pdp6-residual-guest-v515.py',
      'abi-v517':'test-gcc-pdp6-untyped-v395.py',
      'divmod-v518':'test-gcc-pdp6-udivmod-optab-v518.py',
    }
    hashes={};reports={}
    for n,s in scripts.items():
        f=w/(n+'.json');r=read(f)
        require(r['script_sha256']==sha(ROOT/'tools'/s),'script '+n)
        require(r.get('compiler_sha256',r.get('cc1_sha256'))==ccsha,'compiler '+n)
        hashes[n]=sha(f);reports[n]=r
    price,bad,stack,gen,host,guest,abi,div=[reports[n] for n in scripts]
    costref=old['reports']['forms-v508'];cost=read(Path(costref['path']),costref['sha256'])
    require(price['forms_report_sha256']==costref['sha256'] and len(price['joins'])==68,'price anchor')
    missing={(tuple(f),word):n for f,word,n in cost['merged_missing']}
    joined={(tuple(r['form']),r['word']):r['instances'] for r in price['joins']}
    require(joined==missing and sum(joined.values())==158,'exact cost domain')
    require(price['samples']==9792 and price['positive_guest_checks']==6528 and price['model_runs']==138 and price['repeat_identical'] and price['negative_controls']==5,'price result')
    for f,k in [('samples.tsv','samples_sha256'),('repeat.tsv','samples_sha256'),('vectors.tsv','vectors_sha256')]:
        require(sha(w/'price-v511'/f)==price[k],'price artifact '+f)
    for r in price['guests']:
        d=w/'price-v511'/r['cell']
        for f,k in [('oracle.s','source_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')]:require(sha(d/f)==r[k],'price guest '+f)
        for i,h in enumerate(r['objects']):require(sha(d/('%d.dobj'%i))==h,'price root')
    require(bad['errors'] and not bad['guests'] and stack['planned_guests']==stack['completed_guests']==160 and not stack['errors'],'stack result')
    require(len(stack['context_map'])==48 and len(stack['rows'])==36 and len(stack['profiles'])==4,'stack extent')
    contexts={(r['profile'],r['index']):r for r in a['context_rows'] if r.get('execution_gap')}
    require(len(contexts)==48,'prior stack gaps')
    for r in stack['profiles']:
        d=w/'stack-v513'/r['profile']
        require(r['accepted']==36 and not r['rejects'],'stack printer')
        require(sha(d/'gdb.log')==r['log_sha256'] and sha(d/'probe.gdb')==r['script_sha256'] and sha(d/'plain.s')==sha(d/'seed.s'),'stack printer artifact')
        log=(d/'gdb.log').read_text()
        for i,c in enumerate(stack['rows']):
            require('ELIM %d %d\n'%(i,c['disp']) in log,'elimination')
            require(sha(d/('seq-%03d.s'%i))==r['sequences'][str(i)],'stack sequence')
    refs=defaultdict(list);positive=0;negative=0;intervals=0;stack_requests=0
    for r in stack['guests']:
        require(r['status']=='pass' and not r['error'],'stack guest')
        d=w/'stack-v513'/r['cell']
        for f,k in [('oracle.s','source_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256'),('watch.log','watch_sha256')]:require(sha(d/f)==r[k],'stack guest '+f)
        for i,h in enumerate(r['objects']):require(sha(d/('%d.dobj'%i))==h,'stack root')
        c=stack['rows'][r['row']];key=(r['profile'],c['code'],c['vol'],c['a'])
        require(len(r['requests'])==r['checks'],'stack watch extent')
        if not r['negative']:
            positive+=r['checks'];intervals+=len(r['requests']);stack_requests+=sum(x['stack_requests'] for x in r['requests'])
            require(all(x['peak']==(2 if x['size']==1 else 1) and x['writes']==([1,16] if x['size']==1 else [1,0]) for x in r['requests']),'stack scratch oracle')
        else:negative+=1
        refs[key].append(dict(report='stack-v513',cell=r['cell'],negative=r['negative'],displacement=c['disp'],sequence_sha256=next(q['sequences'][str(r['row'])] for q in stack['profiles'] if q['profile']==r['profile']),checks=r['checks']))
    require(positive==4032 and negative==16 and len(refs)==48,'stack vectors')
    for r in stack['context_map']:
        key=(r['profile'],r['index']);c=contexts[key]
        require(c['operand']['code']==r['code'] and c['operand']['vol']==r['vol'] and c['operand']['a']==r['ac'],'stack source row')
        witnesses=refs[r['profile'],r['code'],r['vol'],r['ac']]
        require({x['displacement'] for x in witnesses if not x['negative']}=={-3,-1,3},'stack displacement extent')
        c['execution_gap_resolved']=c.pop('execution_gap')
        c['controlled_elimination_witnesses']=witnesses
        c['guests'].extend(witnesses)
        c['current_ordered_request_evidence']=dict(report='stack-v513',scope='ordered data and pointer-slot requests; scratch peak and write counts',timing_qualified=False,controlled_elimination=True)
    require(gen['counts']=={'PASS':1386} and gen['compiler_counts']=={'EXACT':1374,'DEBUG_ONLY':12} and gen['ordinary_corpus_sha256']==dep['corpus']['sha256'],'generator corpus')
    require(gen['unmodified_relink_sha256']==ccsha and sha(w/'generators-v514/observer/cc1')==gen['observer_sha256'],'observer identity')
    require(len(gen['observed_nonnull'])==88 and len(gen['remaining'])==16,'natural generator domain')
    # Independently validate the exact observed event counts from logs.
    totals=Counter()
    for r in gen['rows']:
        d=w/'generators-v514/audit'/r['domain']/r['cell'];require(sha(d/'observer.log')==r['trace_sha256'],'generator log')
        counts=Counter()
        for l in (d/'observer.log').read_text().splitlines():
            if l.startswith('LOWER370 '):
                _,c,v=l.split();counts[int(c),int(v)]+=1
        require(counts==Counter({(c,v):n for c,v,n in r['counts']}),'generator count')
        totals.update(counts)
    natural={c for (c,v),n in totals.items() if v and n}
    require(natural==set(gen['observed_nonnull']) and sum(totals.values())==gen['events'],'natural reach')
    directed={x['code'] for r in host['rows'] for x in r['windows'] if x['invoked'] and not x['negative']}
    require(not any(x['invoked'] for r in host['rows'] for x in r['windows'] if x['negative']) and all(r['split_correct'] for r in host['rows']),'directed controls')
    require(guest['probe_sha256']==hashes['probe-v515'] and len(guest['rows'])==8 and all(v['status']=='PASS' for r in guest['rows'] for v in r['models'].values()),'directed guest')
    guestcodes={x['code'] for r in guest['rows'] for x in r['cases']}
    require(guestcodes==directed-{534} and len(guestcodes)==14,'directed guest codes')
    require(len(div['rows'])==16 and all(r['status']=='PASS' and r['nonnull_534']>0 and all(v['status']=='PASS' for v in r['models'].values()) for r in div['rows']),'divmod')
    require(len(abi['rows'])==48 and all(r['status']=='PASS' and all(v['status']=='PASS' for v in r['models'].values()) for r in abi['rows']) and sum(r['nonnull_577'] for r in abi['rows'])>0,'untyped')
    require(len(host['dfsc'])==6 and all(r['reached'] and not r['rejected'] and r['returncode']==0 if r['cpu']=='ki10' else r['rejected'] and not r['reached'] and r['returncode']!=0 for r in host['dfsc']),'DFSC guard')
    reached=natural|guestcodes|{534,577,560}
    roots={r['generator_code'] for r in a['rows'] if r['group']=='lowering'}
    require(reached==roots and len(reached)==104,'lowering extent')
    for r in a['rows']:
        require(not r['qualification_complete'],'premature acceptance')
        if r['group']=='lowering':
            c=r['generator_code'];e=[]
            if c in natural:e.append(dict(report='generators-v514',kind='natural_nonnull',events=totals[c,1]))
            if c in guestcodes:e.append(dict(report='guest-v515',kind='directed_printer_guest'))
            if c==534:e.append(dict(report='divmod-v518',kind='actual_optab_pipeline_guest'))
            if c==577:e.append(dict(report='abi-v517',kind='actual_untyped_pipeline_guest'))
            if c==560:e.append(dict(report='probe-v515',kind='KI10_compile_positive_and_PDP6_reject'))
            require(e,'generator evidence')
            r['current_generator_reach']='bounded current observed' if c!=560 else 'KI10 only; rejected before KI10'
            r['current_evidence']=e
        if r['group']=='dynamic':
            codes=set(r['current_codes'])
            members=[c for c in a['context_rows'] if c.get('code') in codes and c.get('status')=='PRINTER_OBSERVED']
            r['current_guest_contexts']=sum(any(not g['negative'] for g in c.get('guests',[])) for c in members)
            r['current_ordered_request_contexts']=sum(bool(c.get('current_ordered_request_evidence')) for c in members)
    gc=sum(any(not g['negative'] for g in c.get('guests',[])) for c in a['context_rows'])
    rc=sum(bool(c.get('current_ordered_request_evidence')) for c in a['context_rows'])
    require((gc,rc)==(1516,1368),'context totals')
    a.update(schema='gcc-pdp6-current-context-v519',prior_acceptance_sha256=anchor['sha256'],additional_reports=hashes,natural_root_unjoined_words=0,natural_root_unjoined_instances=0,natural_root_exact_word_closure=price['joins'],natural_root_cost_scope='bounded encoded word and existing model/policy joins; not per-execution exact timing',loadhi_stack_gap=0,loadhi_stack_contexts=48,loadhi_stack_elimination_cases=144,loadhi_stack_positive_checks=2*positive,loadhi_stack_intervals=intervals,loadhi_stack_scratch_requests=stack_requests,dynamic_guest_contexts=gc,ordered_request_contexts=rc,lowering_reached=104,pdp6_lowering_reached=103,current_lowering_natural_reached=88,current_lowering_events=gen['events'],current_lowering_event_delta_cells=gen['event_delta_cells'],current_scope='V510 plus exact natural-word cost and controlled stack elimination witnesses and current generator reach; per-context acceptance and unchanged-object intermediate producer evidence open',qualification_complete=False,full_context_complete=False,release_ready=False,script_sha256=sha(__file__))
    bind()
    with arg.output.open('x') as out:json.dump(a,out,indent=2,sort_keys=True);out.write('\n')
    print('PASS',len(a['rows']),'obligations',gc,'guest contexts',rc,'request contexts',len(reached),'generators',len(joined),'cost words',flush=True)
if __name__=='__main__':main()
