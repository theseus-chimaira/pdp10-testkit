#!/usr/bin/env python3
"""Preserve original G obligations while rebinding current source and roots.

Historical final annotation counts remain historical. This is not a
claim that every ordered request or cost context has been qualified.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
ANCHORS={
 'PDP6-GCC-PHASE-G-DEPLOYMENT-20261208-V333.json':'334b2edfee1483eac858ab8a68c75eed9af8fc0001b4be2eaed1c4eb5f9b5f03',
 'PDP6-GCC-PHASE-G-STATIC-20261208-V334.json':'49d7eaa72011fd8f1144a2745a8f5f06b8eeded7e60ebaf1231bc82b0cd020a5',
 'PDP6-GCC-PHASE-G-ACCEPTANCE-INDEX-20261208-V369.json':'6619e9e2310ccd4574f358f9495b5bef1b65d1d6815268bf4571d503d3d10dbf',
 'PDP6-GCC-PHASE-G-DIRECTED-GUEST-20261209-V425.json':'97dd910b057a365fb7540a6ee6191b85b0567a3ffbd99c928ea755ba6a88e86a',
}
CC='a29a058cd279d1f4922ec9b9fb6bfb11fcd248238c0552dcaebc0ed65bf6656f'
def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p,h=None):
    if h is not None:assert sha(p)==h,p
    return json.loads(Path(p).read_text())
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--candidate',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();d=a.candidate.resolve()
    dep,static,prior,previous=[load(M/n,h) for n,h in ANCHORS.items()]
    old=load(Path(dep['work'])/'inventory-v333.json',dep['reports']['inventory-v333.json'])
    prior_idx=load(Path(prior['work'])/'acceptance-index-v369.json',prior['report_sha256'])
    inv=load(d/'inventory-v439.json')
    assert inv['cc1_sha256']==sha(d/'build-v429/gcc/cc1')==CC
    assert inv['generated_codes_sha256']==sha(d/'build-v429/gcc/insn-codes.h')==old['generated_codes_sha256']
    assert len(inv['profiles'])==len(inv['actual_cc1_states'])==64
    assert not inv['unresolved_profile_atoms'] and len(inv['negative_controls'])==3
    for name,h in inv['source_sha256'].items():assert sha(d/'source-v429'/name)==h
    mapping={};changes=[];codes=set()
    assert len(old['definitions'])==len(inv['definitions'])==630
    for x,y in zip(old['definitions'],inv['definitions']):
        a_codes=[g['code'] for g in x.get('generated',[])]
        b_codes=[g['code'] for g in y.get('generated',[])]
        assert x['kind']==y['kind'] and a_codes==b_codes and not codes&set(b_codes)
        codes.update(b_codes)
        mapping[x['id']]=y
        if x['sha256']!=y['sha256']:
            changes.append(dict(old_id=x['id'],current_id=y['id'],old_sha256=x['sha256'],current_sha256=y['sha256'],codes=b_codes))
        else:
            # Anonymous printer names contain moving source line numbers.
            strip=lambda rows:[{k:v for k,v in g.items() if k!='name'} for g in rows]
            assert x['id']==y['id'] and strip(x.get('generated',[]))==strip(y.get('generated',[]))
    assert len(codes)==625 and len(mapping)==630
    assert len(changes)==8 and {c for x in changes for c in x['codes']}=={98,503,187,534,535,536,597,619,620}
    names={'corpus':'corpus-v432.json','host':'probe-v436.json','guest':'guest-v437.json','divmod':'divmod-v435.json','abi':'abi-v438.json','abi_original':'abi-original-v438.json','positive_divisor':'divisor-v441.json'}
    reports={k:load(d/v) for k,v in names.items()}
    for k,r in reports.items():
        assert r.get('compiler_sha256',r.get('candidate_cc1_sha256',r.get('cc1_sha256')))==CC,k
    corpus=reports['corpus'];assert corpus['counts']=={'PASS':1386}
    assert corpus['historical_counts']=={'EXACT':1374,'OBJECT_IDENTICAL':12}
    counts=Counter()
    for r in corpus['rows']:
        for c,nonnull,n in r['counts']:
            if nonnull:counts[c]+=n
    assert set(counts)==set(corpus['observed_nonnull']) and len(counts)==88
    host=reports['host'];guest=reports['guest'];divmod=reports['divmod'];pos=reports['positive_divisor']
    assert guest['probe_sha256']==sha(d/names['host'])
    assert all(v['status']=='PASS' for r in guest['rows'] for v in r['models'].values())
    assert sum(len(r['cases']) for r in guest['rows'])==648
    guest_codes={t['code'] for r in guest['rows'] for t in r['cases']}
    assert len(guest_codes)==14
    assert all(r['status']=='PASS' and r['nonnull_534']==8 for r in divmod['rows'])
    assert all(r['status']=='PASS' and (r['kind']=='stack-save' or r['nonnull_577']>0) for k in ('abi','abi_original') for r in reports[k]['rows'])
    assert all(t['returncode']==0 and t['reached'] if t['cpu']=='ki10' else t['returncode']!=0 and t['rejected'] and not t['reached'] for t in host['dfsc'])
    union=set(counts)|guest_codes|{534,577,560}
    assert len(union)==104
    assert pos['paths']==[[187,0],[187,1]] and pos['positive_checks']==2160
    assert len(pos['profiles'])==4 and pos['new_guest_runs']==32
    paths=[]
    for x in static['static_joins']['static_paths']:
        n=mapping[x['definition']]
        alt=x['alternative'];retired=x['code']==187 and alt==0
        new_alt=None if retired else alt-1 if x['code']==187 else alt
        if retired:
            disposition='retired_unproven_positive_reg_mem'
            current=None
        else:
            altdata=next(y for y in n['alternatives'] if y['index']==new_alt)
            current=altdata['id']
            disposition='current_bounded_opcode_length_guest' if x['code']==187 else 'historical_context_rebind_pending'
        paths.append(dict(original_id=x['id'],current_id=current,code=x['code'],original_alternative=alt,current_alternative=new_alt,definition=n['id'],definition_sha256=n['sha256'],source_bound=True,disposition=disposition,historical_disposition=x['observation_disposition'],qualification_complete=False))
    assert len(paths)==450 and len({p['original_id'] for p in paths})==450
    assert len({p['current_id'] for p in paths if p['current_id']})==449
    assert sum(p['current_id'] is None for p in paths)==1
    rows=[]
    for x in prior_idx['rows']:
        n=mapping[x['current_id']]
        cs=[g['code'] for g in n.get('generated',[])]
        assert sorted(cs)==x['current_codes']
        y=dict(id=x['id'],group=x['group'],previous_definition=x['current_id'],current_id=n['id'],definition_sha256=n['sha256'],current_codes=sorted(cs),source_bound=True,qualification_complete=False,remaining=x['remaining'],historical_bounded_evidence=x['bounded_evidence'],historical_final_annotation_observations=x['final_annotation_observations'],historical_final_length_observations=x['final_length_observations'],historical_observed_alternatives=x['observed_alternatives'],current_evidence=[])
        if x['group']=='lowering':
            gen=next(g['code'] for g in n['generated'] if g['role'] in ('define_expand','define_peephole2','split'))
            assert gen in union
            y['generator_code']=gen
            if gen in counts:y['current_evidence'].append(dict(kind='natural_corpus',nonnull=counts[gen],report=names['corpus']))
            if gen in guest_codes:y['current_evidence'].append(dict(kind='bounded_directed_guest',report=names['guest']))
            if gen==534:y['current_evidence'].append(dict(kind='forced_registered_optab_guest',report=names['divmod']))
            if gen==577:y['current_evidence'].append(dict(kind='untyped_abi_guest',reports=[names['abi'],names['abi_original']]))
            if gen==560:y['current_evidence'].append(dict(kind='ki10_only_compile_guard',report=names['host'],pdp6_applicable=False))
        if x['group']=='semantic' and cs==[187]:
            old_alt=int(x['id'].rsplit('/alt',1)[1])
            y['original_alternative']=old_alt
            y['current_alternative']=None if old_alt==0 else old_alt-1
            y['current_evidence'].append(dict(kind='source_retirement' if old_alt==0 else 'bounded_directed_opcode_length_guest',report=names['divmod'] if old_alt==0 else names['positive_divisor']))
        rows.append(y)
    assert len(rows)==len({r['id'] for r in rows})==508
    assert Counter(r['group'] for r in rows)=={'semantic':283,'dynamic':121,'lowering':104}
    assert {r['generator_code'] for r in rows if r['group']=='lowering'}==union
    # Coverage identity negative controls: omitted, duplicate and stale
    # definition hash must not pass the queue identity check.
    expected={r['id']:(r['current_id'],r['definition_sha256'],tuple(r['current_codes'])) for r in rows}
    def check(test):
        return len(test)==508 and len({r['id'] for r in test})==508 and {r['id']:(r['current_id'],r['definition_sha256'],tuple(r['current_codes'])) for r in test}==expected
    assert check(rows)
    assert not check(rows[:-1]) and not check(rows+[rows[0]])
    assert not check([dict(rows[0],definition_sha256='0'*64)]+rows[1:])
    result=dict(schema='gcc-pdp6-acceptance-rebind-v442',candidate_cc1_sha256=CC,parents=ANCHORS,script_sha256=sha(__file__),inventory_sha256=sha(d/'inventory-v439.json'),reports={k:sha(d/v) for k,v in names.items()},definitions=630,generated_codes=625,profiles=64,changed_definitions=changes,rows=rows,static_paths=paths,static_current_paths=449,static_retired_paths=1,lowering_reached=104,pdp6_lowering_reached=103,negative_controls=3,qualification_complete=False,release_ready=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 508 source obligations, 450 historical paths (449 current, 1 retired), 104 generator roots; acceptance still open')
if __name__=='__main__':main()
