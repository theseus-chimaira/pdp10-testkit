#!/usr/bin/env python3
"""Bind narrow conversion repairs and retain, but invalidate, old reviews."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-narrow-address-v258.py'))
A=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-semantic-ledger-v256.py'))
sha,load,require=V['sha'],V['load'],V['require']
LIB=V['LIB']
PARENT=M/'PDP6-GCC-REBIND-FINAL-20261207-V259.json'
ANCHOR='5bf62ffa4e28faa1a547c7a424350f92b35b972d166c77d684e18da90ea6df7d'
CC='05c90a3705e0bdbd63c1807b64fb9b0f06f4f0a4e0733fd4345a03333b971009'
BUILDS={
 'v260':'75bd7a41e6cc41648f560da7fbdc9e47deb2f9b73f080428102af7ed38bf4a18',
 'r2-v260':'6f651b3d2e50f1f8c9aa1cae626febae3baff6d8c2e51502a4041e79d132fd3d',
 'r3-v260':'d5190e23906f443fe2cd0475b629660ebe40b147925e43d6e2b93b5a18389523',
 'r4-v260':CC}
# Each diagnostic matrix is tied to the exact intermediate compiler.
MATRICES=[
 ('CONVERSION-OLD','conversion-r3','narrow-conversion-v260','v260','narrow-conversion-v260',450),
 ('CONVERSION-INTERMEDIATE','conversion-r4','narrow-conversion-r2-v260','r2-v260','narrow-conversion-v260',0),
 ('CONVERSION-NEW','conversion-r5','narrow-conversion-r3-v260','r4-v260','narrow-conversion-v260',0),
 ('POINTER-OLD','pointer','narrow-pointer-v260','r2-v260','narrow-pointer-v260',5),
 ('POINTER-INTERMEDIATE','pointer-r2','narrow-pointer-r2-v260','r3-v260','narrow-pointer-v260',5),
 ('POINTER-TRIAL','pointer-r3','narrow-pointer-r3-v260','r4-v260','narrow-pointer-v260',0),
 ('POINTER-NEW','pointer-r4','narrow-pointer-r3-v260','r4-v260','narrow-pointer-v260',0),
 ('PRECISION-RECHECK','precision-recheck','scalar-precision-recheck-v260','r4-v260','scalar-precision-v258',0)]
CHANGED={
 'emit-rtl.c':('2bd9ca8660720c5c4397d68f2bea7112bb577f722173180ca1350f16d6e5736a','ca5121d8fe07f8a99e203c4db660f0ca5377515df0eddf50d94779b65d88fd48'),
 'expr.c':('00d75a52425eb0efa89fce1cc2ff94553db45e702686a26b3d348bd5ce66bd67','5965326f502789f32577c0e782f859476027d3017600a041310d298d56df7d6c'),
 'combine.c':('e2f0699ae39284574bd8117e690e0cfed6311a6f17b0466b11acb8201dabe020','34dd8f783549558f13de64c324962dcbf9fc9bb3e79683c61ac34dc196815a3e'),
 'simplify-rtx.c':('fd65bf9b3700152da881526af669f7170d7ab1f890f444e8e05de40906d837e7','854874adfabfab34443de72c95c46e2e8bd9f1bda04359fcc8980c0510077386')}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();w=a.work
    require(sha(PARENT)==ANCHOR,'v259 anchor');p=load(PARENT)
    ancestry=dict(p['manifest_sha256'],**p['manifests'])
    for n,h in ancestry.items():require(sha(M/n)==h,'ancestry '+n)
    ancestry[PARENT.name]=ANCHOR
    require(p['static_witnesses_rebound']==379 and p['semantic_current_obligations_closed']==86,'parent closure')
    prefix=w/'prefix-r4-v260';lib=prefix/LIB.parent;build=w/'build-r4-v260/gcc'
    oldprefix=Path(p['private_prefix']);oldbuild=Path(p['compiler_build'])
    require(sha(oldprefix/LIB)==sha(oldbuild/'cc1')==p['cc1_sha256'],'old compiler')
    for tag,h in BUILDS.items():
        require(sha(w/('prefix-'+tag)/LIB)==sha(w/('build-'+tag)/'gcc/cc1')==h,'build '+tag)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==sha(oldprefix/'bin'/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==sha(oldprefix/LIB.parent/n)==h,'retained archive '+n)
    for n,h in p['generated'].items():require(sha(build/n)==sha(oldbuild/n)==h,'generated '+n)
    sources=dict(p['source_sha256']);drift={}
    for n,(old,new) in CHANGED.items():
        k='pdp10-gcc/gcc/'+n
        require(sha(w/('before-v260-'+n))==old and sha(ROOT.parent/k)==new,'repair source '+n)
        if k in sources:require(sources[k]==old,'old source '+n)
        else:
            raw=subprocess.check_output(['git','-C',ROOT.parent/'pdp10-gcc','show','HEAD:gcc/'+n])
            require(hashlib.sha256(raw).hexdigest()==old,'old git source '+n)
        sources[k]=new
    for n,h in sources.items():
        current=sha(ROOT.parent/n)
        if current==h:continue
        d=p['retained_source_drift'][n]
        require(d['retained_sha256']==h,'retained source '+n)
        if 'snapshot' in d:require(sha(d['snapshot'])==h,'retained snapshot '+n)
        else:
            repo,rel=n.split('/',1)
            raw=subprocess.check_output(['git','-C',ROOT.parent/repo,'show',d['commit']+':'+rel])
            require(hashlib.sha256(raw).hexdigest()==h,'retained commit '+n)
        drift[n]=dict(d,current_sha256=current)
    reports={};files={};scripts={}
    def report(tag,base,script,cc=CC,md=False):
        name='PDP6-GCC-'+tag+'-20261207-V260.json';f=base+'-v260.json'
        s=ROOT/'tools'/script;r=load(w/f)
        require(r['cc1_sha256']==cc,'report compiler '+tag)
        if not md:
            require(r['parent_sha256']==ANCHOR and r['script_sha256']==sha(s),'report identity '+tag)
            require(not r['source_complete'] and not r['deployment_ready'],'report scope '+tag)
        reports[name]=sha(w/f);files[name]=f;scripts['tools/'+script]=sha(s)
        return r
    md=report('MD-INVENTORY','md','inventory-gcc-pdp6-md-v122.py',md=True)
    omd=load(M/'PDP6-GCC-MD-INVENTORY-20261207-V258.json')
    require(dict(md,cc1_sha256=p['cc1_sha256'])==omd,'unchanged MD/profile inventory')
    grid={(b,arch,o) for b in (71,72) for arch in ('base','pdp6') for o in ('O0','O1','O2','Os')}
    def archives(bits,arch):
        raw='raw72/' if bits==72 else ''
        names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
        return {n:V['O']['archive'](lib/n) for n in names}
    for tag,base,script,compiler,fixture,fail in MATRICES:
        r=report('NARROW-'+tag,base,'test-gcc-pdp6-'+script+'.py',BUILDS[compiler])
        require(r['fixture_sha256']==sha(ROOT/'tests/semantic/regression'/('gcc-pdp6-'+fixture+'.c')),'fixture '+tag)
        require(len(r['rows'])==16 and {(x['bits'],x['arch'],x['opt']) for x in r['rows']}==grid and r['guest_runs']==32,'grid '+tag)
        require(r['old']==(tag not in ('CONVERSION-NEW','POINTER-NEW','PRECISION-RECHECK')),'diagnostic mode '+tag)
        wrong=0
        for x in r['rows']:
            d=w/(base+'-v260')/x['cell']
            expected=[1,fail] if fail and (fail==450 or x['opt']!='O0') else [0,0]
            require(x['expected']==expected,'expected '+tag+' '+x['cell']);wrong+=expected[0]
            for f,k in (('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),('annotated.s','annotated_sha256'),('oracle.dobj','object_sha256')):
                require(sha(d/f)==x[k],'artifact '+str(d/f))
            require(x['input_sha256']==r['fixture_sha256'],'input fixture')
            A['checked_guest'](d,x,[d/'crt.dobj',d/'oracle.dobj'],archives(x['bits'],x['arch']))
        require(r['wrong_result_cells']==wrong,'wrong count '+tag)
        print('PASS',tag,wrong,'wrong-result cells',flush=True)
    ice=report('NARROW-ICE','ice','test-gcc-pdp6-narrow-ice-v260.py')
    require(ice['fixture_sha256']==sha(ROOT/'tests/semantic/regression/gcc-pdp6-narrow-ice-v260.c'),'ICE source')
    require({x['cell'] for x in ice['rows']}=={'%s-%d-%s'%(tag,b,arch) for tag in ('old','new') for b in (71,72) for arch in ('base','pdp6')} and len(ice['rows'])==8,'ICE grid')
    for x in ice['rows']:
        d=w/'ice-v260'/x['cell'];old=x['cell'].startswith('old')
        require(sha(d/'oracle.c')==ice['fixture_sha256'] and sha(d/'compile.log')==x['log_sha256'],'ICE artifacts')
        require(x['compiler']==(p['cc1_sha256'] if old else CC) and sha(x['command'][0])==x['compiler'],'ICE compiler')
        if old:require(x['returncode']!=0 and 'Internal compiler error in extract_insn' in (d/'compile.log').read_text() and 'zero_extract:SI (mem/f:HI' in (d/'compile.log').read_text(),'ICE diagnostic')
        else:require(x['returncode']==0 and sha(d/'oracle.s')==x['assembly_sha256'],'ICE repair')
    nat=report('NARROW-NATURAL','natural','audit-gcc-pdp6-narrow-natural-v260.py')
    ref=M/'PDP6-GCC-SCALAR-PRECISION-NATURAL-20261207-V258.json'
    require(nat['baseline_sha256']==ancestry[ref.name] and nat['old_cc1_sha256']==p['cc1_sha256'],'natural anchor')
    prev={x['cell']:x for x in load(ref)['rows']};now={x['cell']:x for x in nat['rows']}
    require(len(prev)==len(now)==len(nat['rows'])==924 and set(prev)==set(now),'natural grid')
    changed=set()
    for n,x in now.items():
        old=oldprefix.parent/'natural-v258'/n;d=w/'natural-v260'/n
        for f,k in (('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('command.json','command_sha256')):
            require(sha(old/f)==prev[n][k] and sha(d/f)==x[k],'natural artifact '+n+' '+f)
        require(x['source_sha256']==prev[n]['source_sha256'] and x['old_assembly_sha256']==prev[n]['assembly_sha256'],'natural source')
        cmd=load(old/'command.json');cmd[0]=str(prefix/LIB)
        require(load(d/'command.json')==cmd,'natural command')
        require(x['identical']==(x['assembly_sha256']==x['old_assembly_sha256']),'natural identity')
        if not x['identical']:changed.add(n)
    require(nat['identical']==912 and nat['changed']==12 and changed=={'main-candidate-%d-%s-%s-gcc-packed-record-byte-position-v48d'%(b,arch,o) for b,arch,o in grid if o!='O1'},'natural delta')
    r=report('NARROW-NATURAL-REPLAY','natural-replay','test-gcc-pdp6-narrow-natural-replay-v260.py')
    require(r['scan_sha256']==sha(w/'natural-v260.json') and len(r['rows'])==12 and {x['cell'] for x in r['rows']}==changed and r['guest_runs']==24,'replay grid')
    base=w/'natural-replay-v260'
    for n,h in r['startup_sha256'].items():require(sha(base/(n+'.dobj'))==h,'startup')
    for x in r['rows']:
        d=base/x['cell'];_,_,bits,arch,opt,_=x['cell'].split('-',5)
        require(all(x[k]==v for k,v in now[x['cell']].items()),'replay identity')
        for f,k,size in (('old.dobj','old_object_sha256','old_size'),('oracle.dobj','object_sha256','new_size')):
            require(sha(d/f)==x[k],'replay object')
            z=V['O']['object_data'](V['O']['words'](d/f))
            require([len(z['text']),len(z['data']),z['bss']]==x[size],'object size')
        expected={'O0':(629,630),'O2':(371,369),'Os':(371,372)}[opt]
        require(x['old_size']==[expected[0],0,9] and x['new_size']==[expected[1],0,9],'size delta')
        A['checked_guest'](d,x,[base/'crt.dobj',d/'oracle.dobj',base/'abort.dobj'],archives(int(bits),arch))
    static=copy.deepcopy(p['static_witness_ledger'])
    ledger=copy.deepcopy(p['semantic_ledger'])
    require(len(static)==384 and sum(q.get('current_compiler_rebound',False) for q in static)==379,'static domain')
    for q in static:
        if q.get('current_compiler_rebound'):
            q['previous_compiler_sha256']=q['current_compiler_sha256']
        q['current_compiler_rebound']=False;q['current_compiler_sha256']=None
    require(len(ledger)==283 and sum(g['semantic_complete'] for g in ledger)==86,'semantic domain')
    count=0
    for g in ledger:
        g['current_compiler_semantic_complete']=False
        for q in g['paths']:
            pending=q.get('current_compiler_semantic_complete',False);count+=pending
            if pending:q['previous_compiler_sha256']=q['current_compiler_sha256']
            q['current_compiler_semantic_complete']=False;q['semantic_rebind_pending']=pending;q['current_compiler_sha256']=None
    require(count==86 and sum(len(g['paths']) for g in ledger)==285,'semantic paths')
    # Preserve historical counts in the parent and mark all compiler-dependent
    # claims pending. This is a repair checkpoint, not a full rebind.
    result=dict(p,checkpoint='v260',compiler_version='v260',schema='gcc-pdp6-narrow-repair-final-v260',
        parent_sha256=ANCHOR,private_work=str(w),private_prefix=str(prefix),compiler_build=str(build),
        cc1_sha256=CC,old_cc1_sha256=p['cc1_sha256'],driver_selection=dict(p['driver_selection'],cc1=CC),
        source_sha256=sources,retained_source_drift=drift,changed_sources=CHANGED,compiled_table_changed_codes=[],
        manifest_sha256=ancestry,manifests=reports,report_files=files,scripts_sha256=scripts,script_sha256=sha(__file__),
        static_witness_ledger=static,semantic_ledger=ledger,static_witnesses_rebound=0,static_retained_witnesses_pending=379,
        semantic_obligations_closed=86,semantic_current_obligations_closed=0,semantic_current_paths_closed=0,
        semantic_current_paths_pending=285,semantic_rebind_pending=86,semantic_unreviewed_current_paths=199,
        static_candidate_coverage_complete=False,static_context_evidence_rebind_complete=False,
        boolean_obligation_domain_complete=False,archive_rebuild_complete=False,previous_runtime_rebind_complete=False,
        producer_provenance_rebind_complete=False,full_current_form_ledger_rebound=False,synthetic_rebind_complete=False,
        transaction_observer_rebind_complete=False,natural_image_replay_complete=False,
        natural_assemblies_identical=912,natural_assemblies_changed=12,natural_assembly_identical=912,
        new_guest_runs=120,new_negative_guest_runs=0,diagnostic_guest_runs=160,diagnostic_wrong_result_runs=80,
        compile_ice_controls=4,compile_repaired_controls=4,new_wrong_result_cells=0,
        new_static_printer_cases=0,new_static_positive_checks=0,new_pair_positive_checks=0,
        new_request_positive_checks=0,new_marked_intervals=0,new_observer_runs=0,request_negative_controls=0,
        main_producer_cells=0,main_producer_cells_pending=844,supplementary_producer_cells=0,producer_cells=0,
        scalar_observer_cells=0,qualified_observed_forms=0,retained_guest_outcomes_verified=0,
        new_static_paths=[],source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 120 final guest outcomes; 80 diagnostic wrong results; 4 ICE controls; 379 static / 86 semantic rebind pending')
if __name__=='__main__':main()
