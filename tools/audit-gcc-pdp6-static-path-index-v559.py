#!/usr/bin/env python3
"""Bind each historical static path to current exact printer evidence.

Use the original V334 path/profile joins and V541 corrected DIV
alternatives, not an assumed identity of the old alternative number.
Retain V233 operand/control contracts only for exact current templates
and constraints. Do not equate opcode samples with exact EA pricing.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def read(p,h):
    require(sha(p)==h,'anchor '+str(p));return json.loads(Path(p).read_text())
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p,w=arg.prefix.resolve(),arg.work.resolve()
    dep=read(M/'PDP6-GCC-PHASE-G-DYNAMIC-FAMILY-REBIND-20261209-V557.json','3c24793519f54c7f63650ceedea9506a318c70160f45d0e81372a8a780a27c0f')
    cur=read(M/'PDP6-GCC-PHASE-G-CURRENT-FAMILY-PRODUCER-20261209-V550.json','e0b6b32ccc10973ec564efc75164ac4586d7b1596b2efa6168944df37c27d837')
    sys=read(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    orig=read(M/'PDP6-GCC-PHASE-G-STATIC-20261208-V334.json','49d7eaa72011fd8f1144a2745a8f5f06b8eeded7e60ebaf1231bc82b0cd020a5')
    seq=read(M/'PDP6-GCC-STATIC-SEQUENCE-20261206-V233.json','4362a7f59c12a76d15c2faf457844167635c5975928210621bca34302f602dba')
    word=read(M/'PDP6-GCC-STATIC-WORD-20261206-V231.json','f523d4a452183368fb91ab4f5b3b54d7e7e9f7ba1a0664ce168495628f3f0395')
    special=read(M/'PDP6-GCC-STATIC-SPECIAL-20261206-V232.json','a9651e0c54f6042a7532c5f3d776aff85d18be69f0fe07c5c21517d746cae2c7')
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';ccsha=dep['compiler_sha256'];src=ROOT.parent/'pdp10-gcc'
    def bind():
        require(sha(cc)==ccsha,'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
        for k,h in dep['source_sha256'].items():require(sha(src/k)==h,'source '+k)
        require(subprocess.check_output(['git','-C',str(src),'rev-parse','HEAD'],text=True).strip()==dep['source_commit'],'source commit')
    bind()
    def report(parent,n):
        r=parent['reports'][n];return read(Path(r['path']),r['sha256'])
    a=report(dep,'index-v556');inv=report(cur,'inventory-v547');integer=report(cur,'integer-v541')
    replay=read(w/'static-v558.json','2e64405c1d713a016c8d4457fb0fd799b068f3d29ff018fa76b2b367b8398282')
    require(replay['compiler_sha256']==ccsha and replay['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-static-replay-v558.py') and replay['counts']=={'PASS_EXACT':82},'replay')
    require(integer['compiler_sha256']==ccsha and integer['accepted']==540 and integer['rejected']==24,'integer replay')
    require(a['candidate_cc1_sha256']==ccsha and len(a['static_paths'])==450 and len(a['rows'])==508,'index')
    defs={r['id']:r for r in inv['definitions']};old={r['id']:r for r in orig['static_joins']['static_paths']}
    require(len(old)==450,'historical paths')
    profiles={}
    for r in replay['rows']:
        key=':'.join((r['domain'],r['family'],r['profile']))
        d=w/'static-v558'/r['domain']/r['family']/r['profile']
        script=next(f for f in ('probe.gdb','printer.gdb') if (d/f).exists())
        require(sha(d/'gdb.log')==r['log_sha256'] and sha(d/script)==r['script_sha256'] and sha(d/'seed.s')==r['seed_sha256'],'replay artifact '+key)
        if 'printer_sha256' in r:require(sha(d/'printer.s')==r['printer_sha256'],'printer '+key)
        if 'object_sha256' in r:require(sha(d/'probe.dobj')==r['object_sha256'] and r['object_identical'],'object '+key)
        for n,h in r.get('sequence_sha256',{}).items():require(sha(d/n)==h,'sequence '+key)
        profiles[key]=dict(report='static-v558',profile=key,printer_sha256=r.get('printer_sha256'),object_sha256=r.get('object_sha256'),log_sha256=r['log_sha256'])
    int_counts={}
    for r in integer['rows']:
        key='strict:semantic-integer:'+r['profile']
        profiles[key]=dict(report='integer-v541',profile=key,printer_sha256=r['printer_sha256'],object_sha256=r['object_sha256'],log_sha256=r['log_sha256'])
        int_counts[key]=Counter((x['code'],x['alternative']) for x in r['accepted'])
    require(len(profiles)==86,'profile extent')
    hist={r['id']:r for r in seq['paths']}
    price={x['opcode']:(n,x) for n,r in (('PDP6-GCC-STATIC-WORD-20261206-V231.json',word),('PDP6-GCC-STATIC-SPECIAL-20261206-V232.json',special)) for x in r['joins']}
    for n,h in seq['manifest_sha256'].items():
        if 'V231' in n or 'V232' in n:require(sha(M/n)==h,'sample anchor '+n)
    stats=Counter();templates=Counter();semantic=defaultdict(list)
    for r in a['static_paths']:
        q=old[r['original_id']];d=defs[r['definition']]
        require(d['sha256']==r['definition_sha256'],'definition '+r['original_id'])
        require(r['code'] in {g['code'] for g in d['generated']},'code')
        c=r['code'];alt=r['current_alternative'];state=r['current_static_disposition']
        if state=='retired_DIV_negative':
            require(c==187 and alt is None and r['original_alternative']==0,'retired DIV')
            r['v531_static_binding']=dict(kind='retired-unproved-register-memory-divisor',report='integer-v541',rejections=24)
            stats['retired']+=1
        else:
            alts=d.get('alternatives',[])
            action=d['action']
            require(action.startswith('"') and action.endswith('"'),'nonstatic action '+r['original_id'])
            template=action[1:-1]
            if template.startswith('@'):template=template[1:].strip().splitlines()[alt or 0].strip()
            constraints=alts[alt or 0]['constraints'] if alts else {}
            r['current_static_contract']=dict(guard=d['guard'],constraints=constraints,operand_modes=d['operands'],template=template,profile_guards=d['profiles'])
            if state=='retired_guard':
                require(c in (168,169,170,171) and d['guard']=='0','retired guard')
                r['v531_static_binding']=dict(kind='false-guard',reason='MD guard is literal zero; forced historical output is not reachable')
                stats['retired']+=1
            elif state=='source_disposition':
                require(template in ('','%; nothing','#'),'unexpected disposition')
                r['v531_static_binding']=dict(kind='split-only' if template=='#' else 'zero-output',generator=503 if template=='#' else None,reason='No independent machine instruction at this root; child lowering or zero emission.')
                stats['source-disposition']+=1
            else:
                require(state=='bounded_current_observation','path state')
                evidence=[]
                for k,n in q['observations_v334'].items():
                    if k in profiles:
                        if k in int_counts:
                            require(int_counts[k][c,alt or 0]==n,'integer remap '+r['original_id']+' '+k)
                        evidence.append(dict(profiles[k],observations=n))
                natural=r['current_observation']
                require(evidence or natural['annotations']>0,'unbound static '+r['original_id'])
                r['v531_static_binding']=dict(kind='bounded-current-static-observation',profiles=evidence,natural_annotation=natural,source_contract=True)
                stats['executable']+=1;stats['with-replay' if evidence else 'natural-only']+=1
                # Preserve the reviewed V233 control graph and selected
                # constraint contract only when the exact template agrees.
                t=hist.get(r['original_id'])
                if t is None:templates['new-since-v233']+=1
                elif template!=t['template']:
                    templates['changed-template']+=1
                    r['v531_static_cost_contract']=dict(kind='changed-template-review',old_template=t['template'],current_template=template,scope='V531 bounded printer/result evidence; historical template graph not relabelled')
                else:
                    tc={str(x['number']):x['selected_constraint'] for x in t['constraints'] if 'selected_constraint' in x}
                    # Some match operators have no constraint string.
                    delta={k:[tc.get(k),v] for k,v in constraints.items() if tc.get(k)!=v}
                    # Explicitly retain the stricter current contract;
                    # do not import the old admission rules.
                    narrowed={
                        'define_insn:*MOVNI_const_plus_reg/alt0':{'1':['r','x']},
                        'define_insn:*MOVNI_reg/alt0':{'1':['r','x']},
                        'define_insn:*TLC_reg/alt0':{'1':['r','x']},
                        'define_insn:*XORI_const_plus_reg/alt0':{'1':['r','x']},
                        'define_insn:*XORI_reg/alt0':{'1':['r','x']},
                        'define_insn:*casesi_tablejump/alt0':{'0':['r','x']},
                        'define_insn:pdp10_udivmodsi4_positive/alt1':{'0':['&r','=&r']},
                        'define_insn:xordisi3/alt0':{'0':['=r','=&r'],'1':['%0','0']},
                    }
                    if delta:
                        require(delta==narrowed[r['original_id']],'unexpected constraint drift '+r['original_id'])
                        templates['narrowed-constraint']+=1
                    else:templates['exact-executable']+=1
                    references=[]
                    for x in t['opcode_evidence']:
                        add=x.get('additional_context')
                        if add:
                            name,z=price[x['opcode']]
                            require(name==add['manifest'] and z['first']==add['sample_first'] and z['last']==add['sample_last'],'sample range')
                        references.append(x)
                    r['v531_static_cost_contract']=dict(kind='exact-template-current-narrowed-constraint' if delta else 'exact-template-and-constraint-rebind',constraint_delta=delta,historical_manifest='PDP6-GCC-STATIC-SEQUENCE-20261206-V233.json',control_graph=t['control_graph'],has_local_loop=t['has_local_loop'],opcode_evidence=references,scope='Current source contract and bounded opcode evidence; conditional EA and operand admission, not a universal exact price.')
        semantic[r['original_id']].append(r['v531_static_binding']['kind'])
    require(stats['executable']==440 and stats['retired']==stats['source-disposition']==5,'path disposition')
    require(len(semantic)==450,'path identities')
    # Preserve the individual semantic groups, including the 86 shared
    # families that do not enumerate all static paths in their row.
    for r in a['rows']:
        if r['group']!='semantic':continue
        ref=r['shared_bounded_family_reference'];paths=ref.get('paths',[])
        keys=[x['id'] for x in paths if x['id'] in semantic]
        if not keys and ref['original_id'] in semantic:keys=[ref['original_id']]
        r['v531_static_family_references']=[dict(original_id=k,kind=semantic[k][0]) for k in keys]
    a.update(schema='gcc-pdp6-static-path-index-v559',static_replay_profiles=86,static_path_rebind_counts=dict(stats),static_template_cost_contracts=dict(templates),static_printer_rebind_complete=True,static_full_semantic_acceptance=False,dynamic_per_context_cost_complete=False,full_context_complete=False,qualification_complete=False,release_ready=False,script_sha256=sha(__file__))
    bind()
    with arg.output.open('x') as out:json.dump(a,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 450 static dispositions',dict(stats),'template cost contracts',dict(templates),flush=True)
if __name__=='__main__':main()
