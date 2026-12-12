#!/usr/bin/env python3
"""Bind every dynamic root to a current bounded evidence family.

Use existing V217 timing policies and V54 finite acceptance scope.
Policy routing is not a claim that every dynamic EA or branch path
has an exact price. Preserve the remaining applicability obligation.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-dynamic-family-v551.py'))
sha,read,require=(V[k] for k in ('sha','read','require'))

# Source-reviewed family routing. Fixed and alias classes still require
# the actual decoded operand; ADDRESS and RELOCATION are conditional.
POLICY_FAMILIES={
 'addition-v313':('fixed','alias','ADDRESS'),
 'bitfield-v316':('fixed','alias','ADDRESS','BYTE','SHIFT','RELOCATION'),
 'control-roots-v320':('fixed','alias','ADDRESS','CONTROL','STACK','RELOCATION'),
 'halfword-stores-v314':('fixed','alias','ADDRESS','RELOCATION'),
 'memory-roots-v319':('fixed','alias','ADDRESS','BYTE','SHIFT','RELOCATION'),
 'pointers-r2-v321':('fixed','alias','ADDRESS','BYTE','SHIFT','STACK','CONTROL','RELOCATION'),
 'scalar-v315':('fixed','alias','ADDRESS','SHIFT','STACK','RELOCATION'),
 'wide-arith-v318':('fixed','alias','ADDRESS','CONTROL','SHIFT','MULDIV','RELOCATION'),
 'words-r2-v317':('fixed','alias','ADDRESS','RELOCATION'),
 'range':('fixed','alias','ADDRESS','CONTROL','RELOCATION'),
 'TLZN':('fixed','CONTROL','RELOCATION'),
 'stack':('fixed','ADDRESS','STACK'),
 'loadhi-length-v274-v297':('fixed','alias','BYTE','ADDRESS','SHIFT','RELOCATION'),
 'loadhi-native-address-v274-v297':('fixed','alias','BYTE','ADDRESS','SHIFT','RELOCATION'),
 'signed-storehi-length-v275-v297':('fixed','alias','BYTE','ADDRESS','SHIFT','STACK','RELOCATION'),
 'native-reg-length-v276-v297':('fixed','alias'),
 'byte-memory-length-v277-v297':('fixed','alias','BYTE','ADDRESS','SHIFT','RELOCATION'),
 'blt':('fixed','alias','ADDRESS','BLT','RELOCATION'),
 'extv':('fixed','alias','ADDRESS','BYTE','SHIFT','RELOCATION'),
 'extract':('fixed','alias','ADDRESS','BYTE','SHIFT','RELOCATION'),
 'movdi':('fixed','alias','ADDRESS','RELOCATION'),
 'extension':('fixed','alias','ADDRESS','BYTE','SHIFT','RELOCATION'),
}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p,w=arg.prefix.resolve(),arg.work.resolve()
    dep=read(M/'PDP6-GCC-PHASE-G-CURRENT-FAMILY-PRODUCER-20261209-V550.json','e0b6b32ccc10973ec564efc75164ac4586d7b1596b2efa6168944df37c27d837')
    sys=read(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    ledger=read(M/'PDP6-GCC-PRICE-LEDGER-20261206-V217.json','c40d261ba15f60e59b0498cb540236ffaa689d6468358e41e6617382e75e66e3')
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';ccsha=dep['compiler_sha256'];src=ROOT.parent/'pdp10-gcc'
    def bind():
        require(sha(cc)==ccsha,'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
        for k,h in dep['source_sha256'].items():require(sha(src/k)==h,'source '+k)
        require(subprocess.check_output(['git','-C',str(src),'rev-parse','HEAD'],text=True).strip()==dep['source_commit'],'source commit')
    bind()
    q=dep['reports']['index-v549'];a=read(Path(q['path']),q['sha256'])
    require(len(a['rows'])==508 and a['candidate_cc1_sha256']==ccsha and not a['qualification_complete'],'prior index')
    reports={}
    for n,digest,s in (
        ('family-v551','77148f850d75edd2745e86978d113ebfba3e22ff4e08579027fed21c447387fa','audit-gcc-pdp6-dynamic-family-v551.py'),
        ('range-v553','7b75d66d28eb866e69c4111076b9eb6f7eef204543f20099aec0d5a67c156b1b','audit-gcc-pdp6-range-tlzn-rebind-v553.py'),
        ('images-v555','825cb86f595a9cb996b82cd738a0a37a85a4e48982d55fe35bd9d523de8779a1','audit-gcc-pdp6-family-images-v555.py')):
        f=w/(n+'.json');r=read(f,digest)
        require(r['compiler_sha256']==ccsha and r['script_sha256']==sha(ROOT/'tools'/s),'report '+n)
        reports[n]=r
    fam,ran,img=[reports[k] for k in ('family-v551','range-v553','images-v555')]
    require(fam['counts']=={'PASS_EXACT':36} and fam['contexts']=={'EXACT':4408} and ran['counts']=={'PASS_EXACT':26} and ran['cases']==220,'printer results')
    require(img['counts']=={'PASS_RETAINED':2328} and img['retained_model_runs']==4656 and img['negative_model_runs']==314 and img['positive_checks']==44600,'image results')
    require(img['replay_sha256']==sha(w/'family-v551.json') and img['range_sha256']==sha(w/'range-v553.json'),'image binding')
    probes=defaultdict(list);rejects=Counter()
    for r in fam['rows']:
        d=w/'family-v551'/r['family']/r['profile']
        require(sha(d/'gdb.log')==r['log_sha256'] and sha(d/'probe.gdb')==r['script_sha256'],'probe')
        for x in r['rows']:
            require(x['status']=='EXACT','printer drift')
            if x['sequence_sha256'] is None:
                require(x['current'].startswith('REJECT '),'missing sequence')
                rejects[x['code']]+=1;continue
            f=d/('seq-%03d.s'%x['index']);require(sha(f)==x['sequence_sha256']==x['old_sequence_sha256'],'sequence')
            probes[x['code']].append(dict(family=r['family'],profile=r['profile'],index=x['index'],operand=x['operand'],sequence_sha256=sha(f),printer_marker=x['current']))
    for r in ran['rows']:
        d=w/'range-v553'/r['family']/r['cell']
        require(sha(d/'gdb.log')==r['log_sha256'] and sha(d/'probe.gdb')==r['script_sha256'],'range probe')
        for case in r['cases']:
            require(len(case)==(5 if r['family']=='TLZN' else 4),'case marker shape')
            i,c,alt,n=case[:4]
            f=d/('seq-%03d.s'%i);require(sha(f)==r['sequences'][f.name],'range sequence')
            probes[c].append(dict(family=r['family'],profile=r['cell'],index=i,sequence_sha256=sha(f),alternative=alt,length=n))
    require(sum(map(len,probes.values()))==4478 and sum(rejects.values())==150 and len(probes)==93,'probe extent')
    guest=defaultdict(list)
    for r in img['rows']:
        d=w/'images-v555'/r['family']/r['cell']
        require(r['status']=='PASS_RETAINED' and sha(d/'guest.dxr')==r['image_sha256'] and sha(d/'guest.map')==r['map_sha256'],'image artifact')
        if not r['negative']:guest[r['code']].append(dict(family=r['family'],cell=r['cell'],image_sha256=r['image_sha256'],map_sha256=r['map_sha256'],checks=r['checks'],contexts=r['contexts']))
    require(set(guest)==set(probes) and len(guest)==93,'result roots')
    direct=defaultdict(list);elision=defaultdict(list)
    for r in a['context_rows']:
        if r['status']=='PRINTER_OBSERVED':direct[r['code']].append(r)
        elif r['status']=='ELISION_OBSERVED':elision[r['code']].append(r)
    require(len(direct)==21 and sum(map(len,direct.values()))==4432 and len(elision)==7 and sum(map(len,elision.values()))==672,'prior contexts')
    require(not set(direct)&set(probes) and not set(elision)&(set(probes)|set(direct)),'overlapping families')
    rootset=set(probes)|set(direct)|set(elision)
    require(len(rootset)==121,'root extent')
    # Existing cost-selection source and header are unchanged since V322.
    # This proves policy source identity, not that every call selects it.
    policy_sources={}
    for n in ('gcc/config/pdp10/pdp10.h','gcc/config/pdp10/pdp6-cost-model-v7.h'):
        old=subprocess.check_output(['git','-C',str(src),'show','e18fc827:'+n])
        import hashlib
        require(hashlib.sha256(old).hexdigest()==sha(src/n),'policy source drift '+n)
        policy_sources[n]=sha(src/n)
    # The backend policy functions remain byte-identical as a contiguous
    # source interval from the historical compiler.
    n='gcc/config/pdp10/pdp10.c'
    before=subprocess.check_output(['git','-C',str(src),'show','e18fc827:'+n],text=True)
    after=(src/n).read_text()
    def interval(t):
        start=t.index('\npdp10_memory_move_cost_v6 (')
        end=t.index('\nstatic const char *\n',t.index('\npdp10_address_cost (',start))
        return t[start:end]
    require(interval(before)==interval(after),'cost source interval')
    policy_sources[n]=sha(src/n)
    seen=set();counts=Counter()
    for r in a['rows']:
        if r['group']!='dynamic':continue
        require(len(r['current_codes'])==1,'dynamic generated code')
        c=r['current_codes'][0];require(c in rootset and c not in seen,'missing or duplicate dynamic root');seen.add(c)
        if c in probes:
            families=sorted({x['family'] for x in probes[c]})
            r['v531_bounded_family_evidence']=dict(kind='exact-current-printer-and-image-rebind',profiles=probes[c],rejected=rejects[c],positive_guest_groups=guest[c],retained_model_runs=2*len(guest[c]),ordered_requests_scope='no new watched trace in this rebind')
            counts['current-family-image']+=1
        elif c in direct:
            families=sorted({x['family'] for x in direct[c]})
            r['v531_bounded_family_evidence']=dict(kind='current-direct-context',contexts=len(direct[c]),watched=sum(bool(x.get('current_ordered_request_evidence')) for x in direct[c]),no_data_policy=sum(bool(x.get('data_request_policy')) for x in direct[c]))
            counts['current-direct']+=1
        else:
            families=['extension'];rows=elision[c]
            deleted=sum(x['elided']==1 for x in rows)
            require(len(rows)==96 and deleted==16 and r['current_final_annotation_observations']>0,'extension domain')
            r['v531_bounded_family_evidence']=dict(kind='current-elision-decision-and-natural-output',decisions=96,deleted=deleted,retained=96-deleted,policy='Only a proved redundant same-hard-AC physical extension is removed before branch shortening; retained instructions follow ordinary printer and cost policy.',natural_annotations=r['current_final_annotation_observations'])
            counts['current-elision-and-natural']+=1
        policies=sorted({k for f in families for k in POLICY_FAMILIES[f]})
        require(set(policies)<=set(ledger['policies']),'unknown policy')
        r['v531_cost_policy_routing']=dict(families=families,policy_ids=policies,ledger='PDP6-GCC-PRICE-LEDGER-20261206-V217.json',scope='Reviewed family routing only; individual decoded EA and operand admission and literal/branch costs remain separate. Existing hook and heuristic fallback retained; unknown exact timing is not zero.',qualification_complete=False)
    require(seen==rootset and counts=={'current-family-image':93,'current-direct':21,'current-elision-and-natural':7},'root totals')
    a.update(schema='gcc-pdp6-dynamic-family-index-v556',dynamic_family_states_v556=dict(counts),current_bounded_dynamic_roots=121,historical_only_dynamic_roots=0,extension_decisions=672,extension_deleted=112,extension_retained=560,additional_retained_model_runs=4656,additional_expected_negative_model_runs=314,additional_positive_checks=44600,price_policy_source_sha256=policy_sources,price_policy_source_checkpoint='e18fc827',price_policy_ledger_sha256=sha(M/'PDP6-GCC-PRICE-LEDGER-20261206-V217.json'),dynamic_policy_routing_complete=True,dynamic_per_context_cost_complete=False,qualification_complete=False,release_ready=False,full_context_complete=False,script_sha256=sha(__file__))
    bind()
    with arg.output.open('x') as out:json.dump(a,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 121 bounded dynamic roots',dict(counts),'4478 printer observations, 150 rejects, 4656 retained outcomes',flush=True)
if __name__=='__main__':main()
