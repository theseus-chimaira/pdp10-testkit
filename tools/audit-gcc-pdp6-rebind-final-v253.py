#!/usr/bin/env python3
"""Bind retained v248 evidence and five new paths to compiler v252.

The exact generated recognizer insertion explains four moved scalar
observer sites. Never ignore arbitrary source-location changes. All
other scalar fields and counts, derived, split and late rows must match.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-XORDISI-REPAIR-FINAL-20261207-V252.json'
ANCHOR='41c53558a5fe206967a60616c4f925878e9a3c6c61523656adfde468da8f172d'
FAMILIES=('compare','minmax','control','special','scalar','floating','count','logic','movement')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:raise ValueError(msg)


def write(p,x):
    with p.open('x',encoding='ascii') as f:
        json.dump(x,f,sort_keys=True,indent=2);f.write('\n')


def equal_except(a,b,skip):
    return {k:v for k,v in a.items() if k not in skip}=={
            k:v for k,v in b.items() if k not in skip}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();w=a.work
    require(sha(PARENT)==ANCHOR,'v252 anchor');p=load(PARENT)
    ancestry=dict(p['manifest_sha256'],**p['manifests'])
    for n,h in ancestry.items():require(sha(M/n)==h,'ancestry '+n)
    def bound(n):
        require(sha(M/n)==ancestry[n],'historical '+n);return load(M/n)
    old=bound('PDP6-GCC-STATIC-REBIND-FINAL-20261207-V251.json')
    require(sha(M/'PDP6-GCC-STATIC-REBIND-FINAL-20261207-V251.json')==
            p['parent_sha256'] and old['static_witnesses_rebound']==352,
            'historical static coverage')
    prefix=Path(p['private_prefix']);lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    build=Path(p['compiler_build']);cc=lib/'cc1'
    require(sha(cc)==sha(build/'cc1')==p['cc1_sha256'],'compiler')
    for n,h in p['generated'].items():require(sha(build/n)==h,'generated '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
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
    # Exact line map, constrained to the audited single inserted guard.
    old_recog=Path(old['compiler_build'])/'insn-recog.c'
    new_recog=build/'insn-recog.c'
    require(sha(old_recog)==old['generated']['insn-recog.c'],'old recognizer')
    before='  if (rtx_equal_p (x4, operands[2]))\n    {\n      return 274;'
    after='  if (rtx_equal_p (x4, operands[2])\n      && (!TARGET_71BIT))\n    {\n      return 274;'
    text=old_recog.read_text();actual=new_recog.read_text()
    require(text.count(before)==1 and text.replace(before,after)==actual,
            'recognizer insertion')
    line=text.split(before)[0].count('\n')+1
    oldlines=text.splitlines();newlines=actual.splitlines()
    sites=set();moved=0;cells_moved=0
    scripts={};reports={};artifacts={}
    def report(filename,script,tag=None):
        f=w/filename;r=load(f);s='tools/'+script
        require(r['parent_sha256']==ANCHOR and
                r.get('cc1_sha256',r.get('driver_selection',{}).get('cc1'))==p['cc1_sha256']
                and r['script_sha256']==sha(ROOT/s),'report identity '+filename)
        require(not r['source_complete'] and not r['deployment_ready'],
                'scope '+filename)
        scripts[s]=sha(ROOT/s)
        if tag:
            name='PDP6-GCC-'+tag+'-20261207-V253.json'
            reports[name]=sha(f);artifacts[name]=filename
        return r
    oldmain=bound('PDP6-GCC-PROVENANCE-REBIND-20261207-V250.json')
    oldsup=bound('PDP6-GCC-SUPPLEMENTARY-PROVENANCE-20261207-V249.json')
    oldrows={r['cell']:r for r in oldmain['rows']+oldsup['rows']}
    require(len(oldrows)==924,'historical producer domain')
    im=report('image-forms-v253.json','audit-gcc-pdp6-image-forms-v253.py','IMAGE-FORMS')
    images={r['cell']:r['assembly_sha256'] for r in im['natural']}
    oldim=bound('PDP6-GCC-IMAGE-FORMS-20261207-V249.json')
    for k in ('natural','floating','hook_rows','forms','policies','counts'):
        require(im[k]==oldim[k],'image/form replay '+k)
    require(im['runtime_members']==263 and im['natural_roots']==669,'root domain')
    def compare_rows(rows,folder):
        nonlocal moved,cells_moved
        for r in rows:
            n=r['cell'];q=oldrows[n];d=folder/n
            for k in ('input_sha256','assembly_sha256','trace_rows','split_rows','late_rows'):
                require(r[k]==q[k],'producer '+n+' '+k)
            require(sha(d/'oracle.c')==r['input_sha256'] and
                    sha(d/'oracle.s')==r['assembly_sha256']==images[n] and
                    sha(d/'trace.log')==r['trace_log_sha256'] and
                    sha(d/'command.json')==r['command_sha256'] and
                    Path(load(d/'command.json')[0]).resolve()==cc.resolve(),
                    'fresh artifacts '+n)
            x,y=r['scalar_rows'],q['scalar_rows']
            require((x is None)==(y is None),'scalar domain '+n)
            if x is None:continue
            require(len(x)==len(y),'scalar row count '+n)
            changed=False
            for u,v in zip(x,y):
                if u==v:continue
                match=re.fullmatch(r'insn-recog.c:(\d+)',v['site'])
                require(match is not None,'unexpected moved site')
                k=int(match[1])
                require(k>line and u['site']=='insn-recog.c:'+str(k+1)
                        and oldlines[k-1]==newlines[k] and
                        u==dict(v,site=u['site']),'scalar delta '+n)
                sites.add((k,k+1,oldlines[k-1]));moved+=1;changed=True
            cells_moved+=int(changed)
    mainrows=[];chunks=[]
    for start in range(0,844,48):
        stop=min(start+48,844);tag='main-%03d-v253'%start
        r=report(tag+'.json','audit-gcc-pdp6-provenance-v253.py')
        require(r['chunk']==[start,stop] and len(r['rows'])==stop-start,
                'chunk '+tag)
        require(r['trace_sha256']==oldsup['trace_sha256'],'observer identity')
        compare_rows(r['rows'],w/tag);mainrows+=r['rows']
        chunks.append(dict(file=tag+'.json',sha256=sha(w/(tag+'.json')),chunk=[start,stop]))
    su=report('supplementary-v253.json','audit-gcc-pdp6-supplementary-provenance-v253.py',
              'SUPPLEMENTARY-PROVENANCE')
    compare_rows(su['rows'],w/'supplementary-v253')
    rows=mainrows+su['rows']
    require(len(mainrows)==844 and len(su['rows'])==80 and
            len(rows)==len({r['cell'] for r in rows})==924 and
            set(images)==set(oldrows)=={r['cell'] for r in rows} and
            sum(r['scalar_rows'] is not None for r in rows)==376,'producer domain')
    require(moved==128 and cells_moved==32 and
            {(x,y) for x,y,_ in sites}=={(7112,7113),(7583,7584),(17109,17110),(17167,17168)},
            'bounded site delta')
    controls=report('controls-v253.json','test-gcc-pdp6-provenance-controls-v253.py','PROVENANCE-CONTROLS')
    oc=bound('PDP6-GCC-PROVENANCE-CONTROLS-20261207-V250.json')
    require(controls['declaration_probes']==5832,'declarations')
    for key,skip in (('rows',{'trace_log_sha256'}),('declaration_rows',{'log_sha256'})):
        require(len(controls[key])==len(oc[key]) and
                all(equal_except(x,y,skip) for x,y in zip(controls[key],oc[key])),
                'controls '+key)
    require(equal_except(controls['fallback'],oc['fallback'],{'log_sha256'}),'fallback')
    ann=report('annotated-v253.json','audit-gcc-pdp6-annotated-rebind-v253.py','ANNOTATED-REBIND')
    require(ann['annotation_count']==723913 and ann['identical_after_label_normalization']==924
            and ann['repaired_xor_observed']==0 and
            {r['cell']:r['plain_sha256'] for r in ann['rows']}==images,'annotations')
    rt=report('runtime-v253.json','recheck-gcc-pdp6-runtime-v253.py','RUNTIME-RECHECK')
    require(rt['archive_sha256']==p['archive_sha256'] and rt['archive_members']==263
            and rt['changed_g3_objects']==0 and len(rt['gcc_objects'])==72,'runtime')
    fp=report('floating-v253.json','audit-gcc-pdp6-floating-plain-v253.py','FLOATING-PLAIN')
    require(fp['translation_units']==300 and fp['identical']==126,'floating')
    ix=report('index-v253.json','audit-gcc-pdp6-index-retained-v253.py','INDEX-RETAINED')
    require(ix['index_cells']==16 and ix['store_cells']==4,'index')
    inj=report('injections-v253.json','audit-gcc-pdp6-injection-rebind-v253.py','INJECTION-REBIND')
    require(len(inj['injections'])==24 and inj['retained_guest_runs']==48,'injection')
    obs=report('observer-v253.json','verify-gcc-pdp6-observer-rebind-v253.py','OBSERVER-VERIFY')
    require(obs['exact_image_map_bindings']==96 and obs['marked_intervals']==1536
            and obs['injection_witnesses']==864 and obs['injection_configurations']==24,
            'observer')
    idx=report('index-forms-v253.json','audit-gcc-pdp6-index-forms-v253.py','INDEX-FORMS')
    oi=bound('PDP6-GCC-INDEX-FORMS-20261207-V250.json')
    for k in ('cells','forms','new_joins','samples','vectors_sha256','samples_sha256'):
        require(idx[k]==oi[k],'index form '+k)
    require(idx['new_forms']==8 and idx['combined_bounded_forms']==2262
            and idx['samples']==544,'index form domain')
    carry=report('carry-v253.json','audit-gcc-pdp6-carry-rebind-v253.py','CARRY-REBIND')
    require(carry['strict_cases']==100 and carry['unsafe_rejected']==24,'carry')
    div=report('div-v253.json','audit-gcc-pdp6-div-literal-rebind-v253.py','DIV-LITERAL-REBIND')
    require(div['cases']==36 and div['retained_samples']==252,'DIV')
    oldmat=bound('PDP6-GCC-STATIC-REPLAY-20261207-V250.json')['matrices']+old['static_replay_matrices']
    prior={r['family']:r for r in oldmat};matrices=[]
    for family in FAMILIES:
        f='static-'+family+'-v253.json'
        r=report(f,'audit-gcc-pdp6-static-replay-v253.py');q=prior[family]
        for k in ('family','cases','path_ids','source_report_sha256','source_checkpoint_sha256'):
            require(r[k]==q[k],'static '+family+' '+k)
        require(len(r['profiles'])==len(q['profiles'])==4,'profiles '+family)
        for x,y in zip(r['profiles'],q['profiles']):
            require(equal_except(x,y,{'log_sha256'}),'static replay '+family)
            d=w/f'static-{family}-v253'/x['profile']
            for fn,k in (('printer.s','printer_sha256'),('probe.dobj','object_sha256'),('seed.s','seed_sha256'),('gdb.log','log_sha256')):
                require(sha(d/fn)==x[k],'static artifact '+family)
        matrices.append(dict(r,report_sha256=sha(w/f)))
    require(sum(r['cases'] for r in matrices)==33904,'static matrix total')
    pair=report('pair-v253.json','test-gcc-pdp6-pair-neg-bias-v253.py','PAIR-NEG-BIAS')
    require(pair['positive_checks']==816 and pair['new_guest_runs']==14
            and len(pair['guests'])==7 and sum(r['printer_cases'] for r in pair['profiles'])==60,
            'new pair domain')
    for g in pair['guests']:
        d=w/'pair-r3-v253'/g['cell']
        require(sha(d/'oracle.s')==g['source_sha256'] and
                [sha(d/('%d.dobj'%i)) for i in range(2)]==g['objects'],'pair guest inputs')
        for f,k in (('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):
            require(sha(d/f)==g[k],'pair guest identity')
    selected={(c,a) for c,a in pair['paths']}
    queue=[];newpaths=[]
    for q in p['static_work_queue']:
        k=q['code'],int(q['id'].rsplit('/alt',1)[1])
        (newpaths if k in selected else queue).append(q)
    require(len(newpaths)==5 and len(queue)==21,'new path domain')
    states=dict(p['static_path_states']);states['unobserved-template-context-review']-=5
    states['synthetic-pair-arithmetic-guest-context']=5
    require(sum(states.values())==384,'path domain')
    main=dict(schema='gcc-pdp6-provenance-rebind-v253',parent_sha256=ANCHOR,
              cc1_sha256=p['cc1_sha256'],script_sha256=sha(__file__),chunks=chunks,
              rows=mainrows,main_cells=844,scalar_cells=296,moved_scalar_rows=moved,
              moved_scalar_cells=cells_moved,recognizer_line_map=[list(x) for x in sorted(sites)],
              source_complete=False,deployment_ready=False)
    static=dict(schema='gcc-pdp6-static-rebind-v253',parent_sha256=ANCHOR,
                cc1_sha256=p['cc1_sha256'],script_sha256=sha(__file__),matrices=matrices,
                cases=33904,div_cases=36,carry_cases=100,new_paths=newpaths,
                source_complete=False,deployment_ready=False)
    for tag,fn,data in (('PROVENANCE-REBIND','main-consolidated-v253.json',main),
                        ('STATIC-REPLAY','static-consolidated-v253.json',static)):
        f=w/fn
        if f.exists():require(load(f)==data,'repeat '+fn)
        else:write(f,data)
        name='PDP6-GCC-'+tag+'-20261207-V253.json'
        reports[name]=sha(f);artifacts[name]=fn
    hook=Path((w/'hooks-v253.log').read_text().splitlines()[0].split('Evidence: ')[1])/'hooks-v116.json'
    require(sha(hook)==im['hook_results_sha256'],'hook evidence')
    name='PDP6-GCC-FLOATING-HOOKS-20261207-V253.json'
    reports[name]=sha(hook);artifacts[name]=str(hook.relative_to(w))
    result=dict(p,checkpoint='v253',schema='gcc-pdp6-rebind-final-v253',
                parent_sha256=ANCHOR,private_work=str(w),
                manifest_sha256=dict(ancestry,**{PARENT.name:ANCHOR}),
                manifests=reports,report_files=artifacts,scripts_sha256=scripts,
                script_sha256=sha(__file__),retained_source_drift=drift,
                archive_rebuild_complete=True,archive_members=263,g3_objects_identical=72,
                floating_configurations=126,floating_translation_units=300,
                natural_configurations=924,natural_image_replay_complete=True,
                annotated_outputs=924,annotation_count=723913,
                main_producer_cells=844,main_producer_cells_pending=0,
                supplementary_producer_cells=80,producer_cells=924,scalar_observer_cells=376,
                moved_scalar_rows=128,moved_scalar_cells=32,
                producer_provenance_rebind_complete=True,declaration_probes=5832,
                full_current_form_ledger_rebound=True,qualified_observed_forms=2262,
                index_model_intervals=544,index_cells=16,store_cells=4,
                hook_configurations=16,hook_synthetic_checks=384,hook_objects=14,
                synthetic_rebind_complete=True,injection_configurations=24,
                injection_witnesses=864,transaction_observer_rebind_complete=True,
                transaction_configurations=96,transaction_intervals=1536,
                static_context_evidence_rebind_complete=True,
                static_candidate_witnesses=358,static_witnesses_rebound=358,
                static_retained_witnesses_pending=0,static_path_states=states,
                static_work_queue=queue,static_unwitnessed_after_printer=21,
                static_replay_cases=33904,new_static_paths=newpaths,
                new_pair_positive_checks=816,new_guest_runs=14,
                source_complete=False,deployment_ready=False)
    write(a.output,result)
    print('PASS 924 producer cells; 2262 observed forms; 358 static witnesses; 21 pending; 14 guest runs')


if __name__=='__main__':main()
