#!/usr/bin/env python3
"""Bind the V489 source, printer, semantic and request observations.

Retain earlier guest evidence only through exact printer and tool
identity. Do not equate final object identity with generator reach or
intermediate producer identity. Cost and lowering gaps remain open.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-context-joins-v463.py'))
sha,require=V['sha'],V['require']
def read(p,h=None):
    if h is not None:require(sha(p)==h,'anchor '+str(p))
    return json.loads(Path(p).read_text())
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p=arg.prefix.resolve();w=arg.work.resolve()
    dep=read(M/'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json','fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f')
    sys=read(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    old=read(M/'PDP6-GCC-PHASE-G-SEMANTIC-CONTEXT-20261209-V469.json','9eb85428e82835ce1fb77e9f2705a275073b09bc5639fc4ac853de4406875b1d')
    ctx=read(M/'PDP6-GCC-PHASE-G-CONTEXT-20261209-V464.json','3cd5a60aebd7d71a271100bbd7c9651a490882ed87e726ccc14bdfc931d6e8c2')
    cand=read(M/'PDP6-GCC-PHASE-G-WIDE-COEFFICIENT-20261209-V443.json','c6b4ee3fd0fb001e1344bbbe8a2f0b4d68ccdd6e086e02d5d5506b5c3b362bd7')
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';ccsha=dep['compiler_sha256']
    def bind():
        require(sha(cc)==ccsha,'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'installed '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
    bind()
    inv=read(Path(cand['reports']['inventory']['path']),cand['reports']['inventory']['sha256'])
    for f,h in inv['source_sha256'].items():
        require(sha(Path(dep['work'])/'source-v489'/f)==sha(ROOT.parent/'pdp10-gcc'/f)==h,'source '+f)
    for f,h in dep['source_sha256'].items():require(sha(ROOT.parent/'pdp10-gcc'/f)==h,'repair source '+f)
    for f,h in dep['generated_sha256'].items():require(sha(Path(dep['work'])/'build-v489/gcc'/f)==h==cand['generated_sha256'][f],'generated '+f)
    require(subprocess.check_output(['git','-C',str(ROOT.parent/'pdp10-gcc'),'rev-parse','HEAD'],text=True).strip()==dep['source_commit'],'source commit')
    defs={r['id']:r for r in inv['definitions']};names=defaultdict(list)
    for r in defs.values():
        for g in r.get('generated',[]):
            if g['role']=='insn':names[g['name']].append(g)
    a=read(Path(old['reports']['acceptance-v469']['path']),old['reports']['acceptance-v469']['sha256'])
    for m in (old,ctx):
        for r in m['reports'].values():require(sha(Path(r['path']))==r['sha256'],'historical report')
    scripts={
      'static-v498':'audit-gcc-pdp6-static-replay-v498.py',
      'integer-v499':'audit-gcc-pdp6-integer-rebind-v499.py',
      'dynamic-v500':'audit-gcc-pdp6-dynamic-replay-v500.py',
      'length-v501':'audit-gcc-pdp6-length-replay-v501.py',
      'producer-v502':'audit-gcc-pdp6-producer-delta-v502.py',
      'guests-v503':'audit-gcc-pdp6-dynamic-guests-v503.py',
      'loadhi-v504':'test-gcc-pdp6-loadhi-context-v504.py',
      'loadhi-v505':'test-gcc-pdp6-loadhi-context-v505.py',
      'annotation-v506':'audit-gcc-pdp6-current-annotations-v506.py',
      'loadhi-v507':'test-gcc-pdp6-loadhi-context-v507.py',
      'forms-v508':'audit-gcc-pdp6-natural-form-delta-v508.py',
      'residual-printers-v496':'audit-gcc-pdp6-residual-printers-v496.py',
    }
    hashes={};reports={}
    for n,s in scripts.items():
        f=w/(n+'.json');r=read(f);require(r['script_sha256']==sha(ROOT/'tools'/s),'script '+n)
        require(r.get('compiler_sha256',r.get('cc1_sha256',r.get('candidate_cc1_sha256')))==ccsha,'compiler '+n)
        hashes[n]=sha(f);reports[n]=r
    st,it,dy,l,prod,gu,bad,first,ann,second,cost,res=[reports[n] for n in scripts]
    require(st['counts']=={'PASS_EXACT':82,'FAIL':4} and it['accepted']==540 and it['rejected']==24,'static')
    require(dy['counts']=={'PASS':48} and dy['cases']==5104 and dy['rejects']==80,'dynamic')
    require(l['counts']=={'PASS_OBSERVED':56} and l['calls']==119955 and not l['under'] and not l['over'],'length')
    require(prod['summary']['cells']==16 and prod['summary']['changed_roots']==16,'producer')
    require(gu['replay_sha256']==hashes['dynamic-v500'] and gu['retained_model_runs']==136,'dynamic guests')
    require(ann['counts']=={'PASS':924} and ann['producer_sha256']==hashes['producer-v502'] and ann['annotations']==703420,'annotation')
    require(res['counts']=={'PASS_EXACT':6},'residual printers')
    require(first['counts']=={'PASS':132,'FAIL':48} and second['counts']=={'PASS':96} and second['prior_report_sha256']==hashes['loadhi-v505'],'halfword reports')
    require(all(r['error']=='image extent' for r in first['rows'] if r['status']=='FAIL'),'halfword split scope')
    for n,r in (('static-v458',st),('integer-v460',it),('dynamic-v459',dy)):
        prior=read(Path(ctx['reports'][n]['path']),ctx['reports'][n]['sha256'])
        keys=('domain','family','profile') if n=='static-v458' else ('family','profile') if n=='dynamic-v459' else ('profile',)
        q={tuple(x[k] for k in keys):x for x in prior['rows']}
        require(len(q)==len(r['rows']),'profile extent '+n)
        for x in r['rows']:
            y=q[tuple(x[k] for k in keys)]
            # Paths and raw GDB logs necessarily differ; the observations
            # and exact emitted/assembled identities must not.
            fields=('status','script_sha256','seed_sha256','printer_sha256','object_sha256','sequence_sha256','accepted','rejected','cases','markers_identical','marker_deltas','sequence_deltas')
            for k in fields:
                if k in y:require(x.get(k)==y[k],n+' '+str(tuple(x[z] for z in keys))+' '+k)
            if x['status']=='FAIL':
                require(x['family']=='semantic-integer' and '187, -1)' in (w/'static-v498'/x['domain']/x['family']/x['profile']/'gdb.log').read_text(),'expected retired DIV')
    # Rebind prior byte and dynamic guest contexts to exact V500 sequences.
    profiles={(r['family'],r['profile']):r for r in dy['rows']}
    contexts={(r['family'],r['profile'],r['index']):r for r in a['context_rows'] if 'index' in r}
    for key,r in contexts.items():
        if r['status']!='PRINTER_OBSERVED':continue
        family,profile,i=key;f=w/'dynamic-v500'/family/profile/('seq-%03d.s'%i)
        require(sha(f)==r['sequence_sha256']==profiles[family,profile]['sequence_sha256'][f.name],'current context sequence')
        r['current_sequence_report']='dynamic-v500'
        if r.get('guests'):r['guest_identity_rebind']='V500 exact sequence and unchanged model/tool identities'
        if r.get('current_ordered_request_evidence'):r['current_ordered_request_evidence']['rebind_report']='dynamic-v500'
    joined=set();excluded={(r['family'],r['profile'],r['index']) for r in first['excluded']}
    require(len(excluded)==48 and excluded=={(r['family'],r['profile'],r['index']) for r in second['excluded']},'stack gap')
    intervals=requests=checks=0
    for tag,rep in (('loadhi-v505',first),('loadhi-v507',second)):
        require(rep['replay_sha256']==hashes['dynamic-v500'],'halfword current printer')
        for r in rep['rows']:
            if r['status']!='PASS':continue
            d=w/tag/r['cell']
            for f,k in [('oracle.s','source_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')]:require(sha(d/f)==r[k],'guest artifact '+f)
            for i,h in enumerate(r['objects']):require(sha(d/('%d.dobj'%i))==h,'guest object')
            if not r['negative']:
                require(sha(d/'watch.log')==r['watch_sha256'],'watched request trace')
                require(len(r['vector_indices'])==len(r['groups'])==r['intervals'],'interval extent')
                require(sum(map(len,r['groups']))==r['requests'],'request extent')
                intervals+=r['intervals'];requests+=r['requests'];checks+=2*r['checks']
            for i in r['indices']:
                key=(r['family'],r['profile'],i);x=contexts[key]
                require(key not in excluded and x['status']=='PRINTER_OBSERVED','halfword context')
                x['guests'].append(dict(report=tag,cell=r['cell'],negative=r['negative']))
                if not r['negative']:
                    require(key not in joined,'duplicate context');joined.add(key)
                    indices=[j for j,k in enumerate(r['vector_indices']) if k==i]
                    require(indices,'interval join')
                    x['current_ordered_request_evidence']=dict(report=tag,cell=r['cell'],interval_indices=indices,requests_scope='watched data and bytepointer core words only',timing_qualified=False)
    require(len(joined)==624 and (intervals,requests,checks)==(10944,62208,21888),'halfword total')
    require(joined|excluded=={k for k in contexts if k[0] in ('loadhi-length-v274-v297','loadhi-native-address-v274-v297')},'halfword extent')
    for key in excluded:contexts[key]['execution_gap']='forced unresolved AP; requires actual final stack witness'
    # Final annotations and length samples are current, not inferred
    # from identical object bytes. Count lowering annotations separately.
    counts=Counter();cells=defaultdict(set);length=Counter();lcells=defaultdict(set)
    for r in ann['rows']:
        require(sha(w/'annotation-v506'/r['cell']/'annotated.s')==r['annotation_sha256'],'annotation')
        for k,n in r['annotation_counts']:
            key=tuple(k[:2]);counts[key]+=n;cells[key].add(r['cell'])
    for r in l['rows']:
        d=w/'length-v501'/r['kind']/r['cell'];require(sha(d/'boundaries.json')==r['boundaries_sha256'],'length')
        for k,n in r['lengths']:
            key=tuple(k[:2]);length[key]+=n;lcells[key].add(r['cell'])
    cp=Path(dep['corpus']['path']);require(sha(cp)==dep['corpus']['sha256'],'corpus')
    lower=Counter()
    for r in map(json.loads,cp.read_text().splitlines()):
        if r['domain']!='lowering':continue
        f=Path(r['assembly']);require(sha(f)==r['new_sha256'],'lowering assembly')
        obs,unknown=V['N']['observations'](f,names);require(not unknown,'lowering annotation');lower.update(obs)
    def observation(c,alt):
        k=(c,alt)
        return dict(code=c,alternative=alt,annotations=counts[k],length_samples=length[k],natural_cells=len(cells[k]),length_cells=len(lcells[k]),ordered_request_cells=None)
    states=Counter()
    for r in a['static_paths']:
        require(r['definition_sha256']==defs[r['definition']]['sha256'],'static source')
        k=(r['code'],r['current_alternative'] or 0)
        obs=r['current_static_observations']
        obs['natural']=counts[k] if r['current_static_disposition']=='bounded_current_observation' else 0
        obs['lowering']=lower[k] if r['current_static_disposition']=='bounded_current_observation' else 0
        if r['current_static_disposition']=='bounded_current_observation':require(sum(obs.values())>0,'unobserved static path')
        states[r['current_static_disposition']]+=1
        r['current_observation']=observation(*k) if r['current_id'] and r['current_alternative'] is not None else None
    require(states=={'bounded_current_observation':440,'retired_guard':4,'source_disposition':5,'retired_DIV_negative':1},'static dispositions')
    summary={};guest_counts=Counter();request_counts=Counter()
    for r in contexts.values():
        if r['status']!='PRINTER_OBSERVED':continue
        if any(not x['negative'] for x in r.get('guests',[])):guest_counts[r['code']]+=1
        if r.get('current_ordered_request_evidence'):request_counts[r['code']]+=1
    for r in a['rows']:
        require(not r['qualification_complete'] and r['definition_sha256']==defs[r['current_id']]['sha256'],'obligation')
        r['historical_v429_evidence']=r.pop('current_evidence',[])
        keys=set()
        if r['group']=='semantic':
            keys={(x['code'],x['alternative']) for x in r['current_observed_alternatives']}
        elif r['group']=='dynamic':
            keys={k for k in counts.keys()|length.keys() if k[0] in r['current_codes']}
            r['current_guest_contexts']=sum(guest_counts[c] for c in r['current_codes'])
            r['current_ordered_request_contexts']=sum(request_counts[c] for c in r['current_codes'])
        else:r['current_generator_reach']='pending current emitter observer; V429 evidence historical'
        obs=[observation(*k) for k in sorted(keys)]
        r['current_observed_alternatives']=obs
        r['current_final_annotation_observations']=sum(x['annotations'] for x in obs)
        r['current_final_length_observations']=sum(x['length_samples'] for x in obs)
        r['current_cost_domain']='natural-cell-only; incomplete exact word join' if any(x['natural_cells'] for x in obs) else 'not-joined'
        q=summary.setdefault(r['group'],Counter())
        q['obligations']+=1;q['annotation']+=bool(r['current_final_annotation_observations']);q['length']+=bool(r['current_final_length_observations']);q['both']+=any(x['annotations'] and x['length_samples'] for x in obs);q['qualification_open']+=1
    require(len(a['rows'])==508,'obligation extent')
    narrow=read(w/'status.json');require(narrow['state']=='COMPLETE','narrow')
    for n,h in narrow['reports'].items():require(sha(w/(n+'.json'))==h,'narrow '+n)
    final=read(w/'final.json');require(final['script_sha256']==sha(ROOT/'tools/run-gcc-pdp6-narrow-v495.py') and final['installed_sha256']==dep['installed_files'],'narrow source')
    residual=read(w/'residual-v497/result.json');require(residual['compiler_sha256']==ccsha and residual['retained_model_runs']==100 and len(residual['covered_paths'])==9 and not residual['errors'],'residual')
    require(residual['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-semantic-residual-v497.py') and residual['printer_report_sha256']==hashes['residual-printers-v496'],'residual binding')
    a['historical_v429_current_reports']=a.pop('current_reports')
    a['historical_v429_context_reports']=a.pop('current_context_reports')
    a['historical_v429_semantic_reports']=a.pop('semantic_context_reports')
    a['historical_v429_lowering_reached']=a.pop('lowering_reached')
    a['historical_v429_pdp6_lowering_reached']=a.pop('pdp6_lowering_reached')
    a.update(schema='gcc-pdp6-current-context-v509',candidate_cc1_sha256=ccsha,source_commit=dep['source_commit'],current_reports=hashes,current_summary=summary,static_context_dispositions=dict(states),current_lowering_annotations=sum(lower.values()),dynamic_guest_contexts=sum(guest_counts.values()),ordered_request_contexts=sum(request_counts.values()),loadhi_contexts=624,loadhi_intervals=intervals,loadhi_requests=requests,loadhi_stack_gap=48,narrow_retained_model_runs=648,narrow_fresh_model_runs=32,residual_retained_model_runs=100,residual_report_sha256=sha(w/'residual-v497/result.json'),narrow_report_sha256=sha(w/'final.json'),prior_acceptance_sha256=old['reports']['acceptance-v469']['sha256'],natural_root_cost_instances=cost['merged_instructions'],natural_root_cost_forms=len(cost['merged_forms']),natural_root_unjoined_words=len(cost['merged_missing']),natural_root_unjoined_instances=sum(x[2] for x in cost['merged_missing']),resident_words=cost['resident_words'],aap_steps=cost['aap_steps'],current_scope='exact static/dynamic printer and bounded guest/request rebind; final annotations current, changed producer observations current; full producer and generator reach, exact cost and context acceptance open',qualification_complete=False,full_context_complete=False,release_ready=False,script_sha256=sha(__file__))
    bind()
    with arg.output.open('x') as out:json.dump(a,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',len(a['rows']),'obligations',dict(states),'guest contexts',a['dynamic_guest_contexts'],'request contexts',a['ordered_request_contexts'],'unjoined words',a['natural_root_unjoined_words'],flush=True)
if __name__=='__main__':main()
