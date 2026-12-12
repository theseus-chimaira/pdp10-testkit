#!/usr/bin/env python3
"""Bind V489 producer observations and signed-HI/store contexts.

Keep the existing finite V54 acceptance domain. A shared family
reference is not an assertion that all of its operand contexts were
executed. In particular, raw HI and typed exact16 are distinct.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def require(ok,msg):
    if not ok:raise ValueError(msg)

def read(p,h):
    require(sha(p)==h,'anchor '+str(p))
    return json.loads(Path(p).read_text())

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p=arg.prefix.resolve();w=arg.work.resolve()
    dep=read(M/'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json','fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f')
    sys=read(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    old=read(M/'PDP6-GCC-PHASE-G-CONTEXT-GAP-CLOSURE-20261209-V520.json','15b33df55c31d03ed13bb5a78ef221a40db9dfd3e80545dc9081a727ba920b0f')
    v510=read(M/'PDP6-GCC-PHASE-G-CURRENT-CONTEXT-20261209-V510.json','b143c075c1b94ff254ac1d1b9aedd95b5d5cf40372abd2d72920662108e6343d')
    narrow=read(M/'PDP6-GCC-PHASE-G-NARROW-20261208-V341.json','cd04e2d190f152d16f73d4084e9c1fee919971f683f2a17f4cef22bd83a5a2fe')
    semantic=read(M/'PDP6-GCC-PHASE-G-RESIDUAL-20261208-V343.json','44b94dc96b2002282117d8022ab6677fdd3b8b8dfc323a6533c70508490b0548')
    v340=read(M/'PDP6-GCC-PHASE-G-SEMANTIC-20261208-V340.json','8442058e6e6b4eb4a41fa0491d07ec7666b411c3db700ea46396fdd780513d51')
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
    def report(parent,n):
        r=parent['reports'][n]
        return read(Path(r['path']),r['sha256'])
    for parent in (old,v510):
        for r in parent['reports'].values():require(sha(Path(r['path']))==r['sha256'],'prior report '+r['path'])
    a=report(old,'acceptance-v519')
    require(len(a['rows'])==508 and a['candidate_cc1_sha256']==ccsha and not a['qualification_complete'],'prior obligations')
    prod=read(w/'producer-v521.json','7c337a329e46f4c771b61f4a68d86f49e37611697093d727ac329631ebdac102')
    sg=read(w/'signed-store-v522.json','d061f404800f4c44419a83f8f86160de0a48bb7b46c141f428587ed07e69c740')
    require(prod['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-producer-replay-v521.py') and prod['candidate_cc1_sha256']==ccsha,'producer')
    require(sg['script_sha256']==sha(ROOT/'tools/test-gcc-pdp6-signed-storehi-context-v522.py') and sg['compiler_sha256']==ccsha,'signed/store')
    require(prod['summary']['cells']==908 and not any(v for k,v in prod['summary'].items() if k.endswith('_delta_cells')),'unchanged producer')
    changed=report(v510,'producer-v502')
    ann=report(v510,'annotation-v506')
    expected={r['cell']:r for r in ann['rows']}
    cp=Path(dep['corpus']['path']);require(sha(cp)==dep['corpus']['sha256'],'corpus')
    cells={r['cell']:r for r in map(json.loads,cp.read_text().splitlines()) if r['domain']=='natural'}
    require(len(expected)==len(cells)==924,'natural extent')
    require({r['cell'] for r in changed['rows']}=={n for n,r in cells.items() if r['status']=='OBJECT_CHANGED'},'changed producer extent')
    prodrows={};sites=defaultdict(Counter);sitecells=defaultdict(set);late=Counter();annotations=Counter();split=0;scalars=0
    maps=dict((tuple(k),tuple(v)) for k,v in prod['site_maps'])
    require(maps==dict((tuple(k),tuple(v)) for k,v in changed['site_maps']),'site maps')
    for tag,rep,base in (('producer-v521',prod,w/'producer-v521'),('producer-v502',changed,Path(v510['work'])/'producer-v502')):
        for r in rep['rows']:
            n=r['cell'];d=base/n;q=expected[n];c=cells[n]
            require(n not in prodrows and r['status']=='PASS_OBSERVED','unique producer')
            require(r['object_sha256']==q['object_sha256'] and r['assembly_sha256']==c['new_sha256'] and r['source_sha256']==c['source_sha256'],'object/assembly/source identity')
            require(r['annotation_counts']==q['annotation_counts'] and r['annotation_records']==q['annotation_records'],'annotation counts')
            for f,k in [('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('annotated.s','annotation_sha256'),('annotated.dobj','object_sha256'),('command.json','command_sha256'),('trace.log','trace_log_sha256')]:
                require(sha(d/f)==r[k],'producer artifact '+n+' '+f)
            prodrows[n]=dict(report=tag,cell=n,trace_sha256=r['trace_log_sha256'],object_sha256=r['object_sha256'],annotation_records=r['annotation_records'])
            annotations.update({tuple(k):v for k,v in r['annotation_counts']})
            for f in ('trace_rows','scalar_rows'):
                for x in r[f] or []:
                    k=(x['caller'],x['site'])
                    require(k in maps.values(),'unbound producer site')
                    sites[k][f]+=x['count'];sitecells[k].add(n)
            late.update(dict(r['late_rows']));split+=len(r['split_rows']);scalars+=r['scalar_rows'] is not None
    require(set(prodrows)==set(cells) and sum(annotations.values())==703420,'producer coverage')
    require(len(sites)==23 and sum(x['trace_rows'] for x in sites.values())==13568 and sum(x['scalar_rows'] for x in sites.values())==1404 and sum(late.values())==297224 and split==0 and scalars==376,'producer counts')
    site_rows=[]
    for (caller,site),c in sorted(sites.items()):
        f,n=site.split(':');src=Path(dep['work'])/('source-v489/gcc/config/pdp10/pdp10.c' if f=='pdp10.c' else 'build-v489/gcc/'+f)
        text=src.read_text().splitlines();i=int(n)
        require(0<i<=len(text),'source line')
        site_rows.append(dict(caller=caller,site=site,source_sha256=sha(src),source_line=text[i-1].strip(),cells=sorted(sitecells[caller,site]),counts=dict(c)))
    require(sg['counts']=={'PASS':328} and sg['contexts']==600 and sg['intervals']==6016 and sg['requests']==29344 and sg['model_runs']==656 and sg['negative_model_runs']==56,'signed/store extent')
    require(sg['replay_sha256']==v510['reports']['dynamic-v500']['sha256'],'printer replay')
    contexts={(r['family'],r['profile'],r['index']):r for r in a['context_rows'] if 'index' in r}
    joined=set();excluded={(r['family'],r['profile'],r['index']) for r in sg['excluded']}
    require(len(excluded)==120,'typed context gap')
    intervals=requests=checks=0
    for r in sg['rows']:
        require(r['status']=='PASS','guest')
        d=w/'signed-store-v522'/r['cell']
        for f,k in [('oracle.s','source_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')]:require(sha(d/f)==r[k],'guest artifact '+f)
        for i,h in enumerate(r['objects']):require(sha(d/('%d.dobj'%i))==h,'guest root')
        if not r['negative']:
            require(sha(d/'watch.log')==r['watch_sha256'],'watch')
            require(len(r['vector_indices'])==len(r['groups'])==r['intervals'] and sum(map(len,r['groups']))==r['requests'],'request extent')
            intervals+=r['intervals'];requests+=r['requests'];checks+=2*r['checks']
        for i in r['indices']:
            key=(r['family'],r['profile'],i);x=contexts[key]
            require(key not in excluded and x['status']=='PRINTER_OBSERVED','signed/store context')
            f=Path(v510['work'])/'dynamic-v500'/r['family']/r['profile']/('seq-%03d.s'%i)
            require(sha(f)==x['sequence_sha256'],'current sequence')
            x['guests'].append(dict(report='signed-store-v522',cell=r['cell'],negative=r['negative']))
            if not r['negative']:
                require(key not in joined,'duplicate');joined.add(key)
                ix=[j for j,k in enumerate(r['vector_indices']) if k==i];require(ix,'interval join')
                x['current_ordered_request_evidence']=dict(report='signed-store-v522',cell=r['cell'],interval_indices=ix,requests_scope='ordered data and pointer-slot core requests, excluding scratch-stack requests',timing_qualified=False)
    require(len(joined)==600 and (intervals,requests,checks)==(6016,29344,12032),'signed/store totals')
    require(joined|excluded=={k for k in contexts if k[0]=='signed-storehi-length-v275-v297'},'signed/store domain')
    for key in excluded:
        require(contexts[key]['operand']['code'] in (78,79) and contexts[key]['operand']['size'] in (1,16),'typed domain')
        contexts[key]['execution_gap']='raw signed HI versus typed exact16/bitstream producer contract; not executed by V522'
    # Shared family membership: preserve historical path identities and
    # their bounded result references. V509 verified current exact static
    # observations, V495/V497 verified their new narrow/residual bindings.
    g={r['original_id']:r for r in semantic['groups']}
    nset=set(narrow['bounded_original_groups']);sset=set(v340['bounded_original_groups'])
    require(len(g)==197 and len(nset)==86 and sset<nset and len(sset)==76,'semantic group extent')
    nf=report(v510,'final');require(set(nf['groups'])==nset-sset,'narrow subset')
    residual=report(v510,'residual-v497/result');require(len(residual['covered_paths'])==9,'residual')
    seen=set();changed_groups=0
    for r in a['rows']:
        require(not r['qualification_complete'],'premature acceptance')
        if r['group']!='semantic':continue
        k=r['id'].split(':',1)[1];require(k not in seen,'duplicate semantic group');seen.add(k)
        if k in g:
            q=g[k];require(r['current_codes']==q['current_codes'],'semantic code')
            if r['definition_sha256']!=q['current_sha256']:
                require(r['current_codes']==[187] and k.endswith(('/alt0','/alt2')),'semantic changed definition')
                changed_groups+=1
                r['shared_bounded_family_reference']=dict(original_manifest='V343',original_id=k,current_reports=['integer-v499','divmod-v518'],scope='current constrained positive DIV and retirement guard; original register/memory alternative retired')
            else:
                r['shared_bounded_family_reference']=dict(original_manifest='V343',original_id=k,paths=q['paths'],current_reports=['static-v498','residual-v497/result'],scope='source-bound family reference and exact current printer replay; operand and cost acceptance remains separate')
        else:
            require(k in nset,'missing semantic family')
            r['shared_bounded_family_reference']=dict(original_manifest='V340' if k in sset else 'V341',original_id=k,current_reports=['static-v498','final'] if k in sset else ['final'],scope='bounded family membership; exact current printer and narrow/width evidence, not all per-context joins')
    require(seen==set(g)|nset and changed_groups==2,'semantic extent')
    gc=sum(any(not g['negative'] for g in c.get('guests',[])) for c in a['context_rows'])
    rc=sum(bool(c.get('current_ordered_request_evidence')) for c in a['context_rows'])
    for r in a['rows']:
        if r['group']=='dynamic':
            codes=set(r['current_codes'])
            members=[c for c in a['context_rows'] if c.get('code') in codes and c.get('status')=='PRINTER_OBSERVED']
            r['current_guest_contexts']=sum(any(not g['negative'] for g in c.get('guests',[])) for c in members)
            r['current_ordered_request_contexts']=sum(bool(c.get('current_ordered_request_evidence')) for c in members)
    require((gc,rc)==(2094,1968),'current context totals')
    a.update(schema='gcc-pdp6-current-context-v523',prior_acceptance_sha256=old['reports']['acceptance-v519']['sha256'],producer_reports={'producer-v521':sha(w/'producer-v521.json'),'producer-v502':v510['reports']['producer-v502']['sha256']},producer_profiles=924,producer_current_rows=prodrows,producer_sites=site_rows,producer_derived_events=13568,producer_scalar_events=1404,producer_late_events=297224,producer_split_events=0,producer_scalar_profiles=376,remaining_historical_intermediate_producer_profiles=0,semantic_shared_family_references=283,signed_store_contexts=600,signed_store_intervals=intervals,signed_store_requests=requests,signed_store_positive_checks=checks,signed_store_typed_context_gap=len(excluded),signed_store_report_sha256=sha(w/'signed-store-v522.json'),dynamic_guest_contexts=gc,ordered_request_contexts=rc,current_scope='current bounded producer evidence and signed/store context joins; typed exact16, remaining dynamic context families and per-context cost/policy acceptance open',qualification_complete=False,full_context_complete=False,release_ready=False,script_sha256=sha(__file__))
    bind()
    with arg.output.open('x') as out:json.dump(a,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',len(a['rows']),'obligations',len(prodrows),'producer profiles',gc,'guest contexts',rc,'request contexts',flush=True)
if __name__=='__main__':main()
