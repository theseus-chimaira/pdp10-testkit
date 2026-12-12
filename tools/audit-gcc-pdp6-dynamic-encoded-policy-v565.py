#!/usr/bin/env python3
"""Apply existing V217 operand/EA policies to current dynamic sequences.

Use the V537/V551/V553 exact printer identities, current DAS and the
qualified V345 observer. Deduplicate identical sequences, retaining all
context references. Resolve local pool pointers, preserve external
relocation and runtime state conditions. No guessed pulse timing.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy
import subprocess
import os

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-register-field-policy-v560.py'))
sha,read,require=V['sha'],V['read'],V['require']
HALF=(1<<18)-1
BYTE=set(range(0o133,0o140))
SHIFT={0o240,0o241,0o242,0o244,0o245,0o246,0o132}
STACK=set(range(0o260,0o264))
MULDIV=set(range(0o220,0o240))
# These are the existing V217 domains, not new timing equations.
def classify(word,rel,pool,rel_inner,model):
    op,ac,ind,x,y=word>>27,(word>>23)&15,(word>>22)&1,(word>>18)&15,word&HALF
    z=dict(word='%012o'%word,opcode='%03o'%op,ac=ac,indirect=ind,index=x,y=y,relocation=rel)
    policies=set();conditions=[]
    ordinary=model['ordinary_operands']('%03o'%op)
    # Control address and shift count are not operand-memory reads.
    branch=op in (0o254,0o255,0o260,0o263) or 0o320<=op<=0o367 and not op&8
    control=branch or 0o300<=op<=0o377 or 0o600<=op<=0o677
    if op in BYTE:
        require(op in (0o133,0o134,0o135,0o136,0o137),'byte opcode')
        role='byte-pointer'
        policies.add('BYTE')
        if pool is not None:
            pos,size,inner_i,inner_x,inner_y=(pool>>30)&63,(pool>>24)&63,(pool>>22)&1,(pool>>18)&15,pool&HALF
            z['pointer_literal']=dict(word='%012o'%pool,position=pos,size=size,indirect=inner_i,index=inner_x,y=inner_y,relocation=rel_inner)
            conditions.append('valid byte position/width and resolved inner address')
            if inner_x or inner_i:conditions.append('actual inner index and indirect path admitted by byte policy')
            elif rel_inner:conditions.append('inner symbol resolved in installed bank')
            else:z['inner_class']='fast-ac' if inner_y<16 else 'core'
        else:conditions.append('runtime pointer P/S/I/X/Y and valid inner address; no arbitrary inner-index or chain timing inferred')
        if op in (0o133,0o134,0o136):conditions.append('increment carry/wrap uses admitted case only; otherwise heuristic')
    elif op in SHIFT:
        role='effective-count';policies.add('SHIFT')
        if not (x or ind or rel):
            count=y&511;z['signed_count']=count-512 if count&256 else count
        else:conditions.append('actual resolved signed nine-bit count')
        conditions.append('paired AC and flag class where relevant; no arbitrary indirect timing')
    elif op in STACK:
        role='stack-return' if op==0o263 else 'branch-target' if op==0o260 else 'word-operand'
        policies.add('STACK')
        conditions.append('AC17 nonwrapping stack, admitted LH carry/PDL and aliases; outside exact domain retain heuristic')
    elif op in MULDIV:
        role='immediate' if op&3==1 else 'word-operand';policies.add('MULDIV')
        conditions.append('successful arithmetic, canonical paired operands and admitted values; overflow/exception timing not inferred')
    elif op==0o251:
        role='block-address';policies.add('BLT')
        conditions.append('nonwrapping forward block, selected length <=100 and disjoint control AC; outside exact domain heuristic')
    elif branch:
        role='branch-target'
    elif ordinary:
        role='immediate' if ordinary==('immediate',) else 'word-operand'
    elif op==0o250:
        role='word-operand'
    else:raise ValueError('unsupported encoded opcode %03o'%op)
    if control:
        policies.add('CONTROL')
        conditions.append('actual condition/flags and taken/fallthrough/skip outcomes; no fixed path probability')
    if rel:
        policies.add('RELOCATION');conditions.append('resolve relocation before final EA class')
    if x or ind:
        policies.add('ADDRESS')
        conditions.append('actual full-width index and zero/one disjoint indirect hop; otherwise no exact price')
        z['outer_class']='indirect' if ind else 'indexed'
    elif rel:
        z['outer_class']='literal-pool' if pool is not None else 'relocation-conditional'
    elif role in ('immediate','effective-count','branch-target','stack-return','block-address'):
        z['outer_class']=role
    else:z['outer_class']='fast-ac' if y<16 else 'core'
    if role=='word-operand' and not (x or ind or rel):
        z['operand_alias']=y==ac
        policies.add('alias' if y==ac else 'fixed')
    elif role=='immediate' and not (x or ind or rel):policies.add('fixed')
    z['index_alias']=bool(x and x==ac)
    z['operand_role']=role
    z['policy_ids']=sorted(policies)
    require(policies,'unclassified policy')
    z['conditions']=conditions
    # V217 explicitly retains admitted hook or heuristic outside
    # isolated sample classes. The instruction sequence remains valid
    # even where no pre-link or state-independent exact price exists.
    z['cost_disposition']='conditional-model-or-existing-heuristic' if conditions else 'fixed-or-alias-sample-class'
    return z

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','prior','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p,w,b=arg.prefix.resolve(),arg.work.resolve(),arg.prior.resolve();w.mkdir()
    dep=read(M/'PDP6-GCC-PHASE-G-STATIC-FIELD-POLICY-20261209-V561.json','ff788ec534a0828c946b467117858161fc01c009afc18af756c2ffbf0f28fc44')
    sys=read(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    ledger=read(M/'PDP6-GCC-PRICE-LEDGER-20261206-V217.json','c40d261ba15f60e59b0498cb540236ffaa689d6468358e41e6617382e75e66e3')
    a=read(b/'index-v564.json','006218adf6c227c8186c8f4f78122527ed6c84887fb5d8590f58bdeeb9697226')
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';ccsha=dep['compiler_sha256'];src=ROOT.parent/'pdp10-gcc'
    require(a['candidate_cc1_sha256']==ccsha and a['static_template_contracts_complete'],'static anchor')
    def bind():
        require(sha(cc)==ccsha,'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
        for k,h in a['price_policy_source_sha256'].items():require(sha(src/k)==h,'cost source '+k)
    bind()
    T=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-natural-form-delta-v508.py'));O,F,A=T['O'],T['F'],T['T']
    model=F['V']['P']
    rt=read(M/'PDP6-GCC-PHASE-G-RUNTIME-FORMS-20261208-V345.json','24cb346b968a3acdadb681fda9da79891c56e62c8803f292f778a9291301a085')
    trace=Path(rt['work'])/'audit/das-trace-v345';require(sha(trace)==rt['trace_binary_sha256'],'trace binary')
    old=read(M/'PDP6-GCC-PHASE-G-CURRENT-FAMILY-PRODUCER-20261209-V550.json','e0b6b32ccc10973ec564efc75164ac4586d7b1596b2efa6168944df37c27d837')
    fam=read(M/'PDP6-GCC-PHASE-G-DYNAMIC-FAMILY-REBIND-20261209-V557.json','3c24793519f54c7f63650ceedea9506a318c70160f45d0e81372a8a780a27c0f')
    base=Path(old['work']);family=Path(fam['work'])
    jobs={};refs=defaultdict(list)
    def add(c,kind,r,path):
        h=r['sequence_sha256'];require(sha(path)==h,'sequence '+str(path))
        jobs.setdefault(h,path);refs[c].append(dict(kind=kind,family=r['family'],profile=r['profile'],index=r['index'],sequence_sha256=h,operand=r.get('operand'),alternative=r.get('alternative'),printer_marker=r.get('printer_marker')))
    for r in a['context_rows']:
        if r['status']=='PRINTER_OBSERVED':
            add(r['code'],'direct',r,base/'dynamic-v537'/r['family']/r['profile']/('seq-%03d.s'%r['index']))
    for r in a['rows']:
        if r['group']!='dynamic' or r['v531_bounded_family_evidence']['kind']!='exact-current-printer-and-image-rebind':continue
        for z in r['v531_bounded_family_evidence']['profiles']:
            d=family/('range-v553' if z['family'] in ('range','TLZN') else 'family-v551')
            add(r['current_codes'][0],'family',z,d/z['family']/z['profile']/('seq-%03d.s'%z['index']))
    require(len(jobs)==1604 and len(refs)==114 and sum(map(len,refs.values()))==8910,'context extent')
    known={tuple(x['form']):x for x in ledger['forms']}
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    def task(j):
        h,path=j;d=w/h;d.mkdir()
        r=dict(sequence_sha256=h,source=str(path),status='FAIL')
        try:
            seq=path.read_text();f=d/'seq.s';f.write_text('.text\n'+seq)
            for exe,n in ((p/'bin/das','ordinary'),(trace,'trace')):
                with (d/(n+'.log')).open('xb') as log:
                    subprocess.run([exe,'-c','-o',d/(n+'.dobj'),f],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=30)
            require(sha(d/'ordinary.dobj')==sha(d/'trace.dobj'),'trace object')
            obj=O['object_data'](O['words'](d/'ordinary.dobj'))
            kinds,rewrites=A['trace'](d/'trace.log',obj['text']+obj['data'])
            require('I' not in kinds[len(obj['text']):],'instruction outside text')
            rel={off:(typ,target,sym,add) for sec,typ,target,off,sym,add in obj['relocs'] if sec==1}
            instructions=[]
            for i,(x,k) in enumerate(zip(obj['text'],kinds)):
                if k!='I':continue
                rr=rel.get(i);pool=None;ri=None
                if rr and tuple(rr[:3])==(1,1,0) and 0<=rr[3]<len(obj['text']) and kinds[rr[3]]=='L':
                    pool=obj['text'][rr[3]];ri=rel.get(rr[3])
                z=classify(x,rr,pool,ri,model);z['offset']=i
                require(set(z['policy_ids'])<=set(ledger['policies']),'policy key')
                ff=F['form'](x,bool(rr),False);z['form']=list(ff)
                if ff in known:z['ledger_policy']=known[ff]['policy']
                instructions.append(z)
            require(len(instructions)==sum(l.strip() and not l.strip().endswith(':') for l in seq.splitlines()),'printer instruction count')
            r.update(status='PASS_POLICY',object_sha256=sha(d/'ordinary.dobj'),trace_sha256=sha(d/'trace.log'),instructions=instructions,literal_words=kinds.count('L'),data_words=len(kinds)-len(instructions),rewrites=rewrites)
        except Exception as e:r['error']=str(e)
        return r
    rows={}
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(task,sorted(jobs.items())):
            rows[r['sequence_sha256']]=r;out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if len(rows)%200==0 or r['status']!='PASS_POLICY':print(len(rows),r['status'],r.get('error',''),flush=True)
    counts=Counter(r['status'] for r in rows.values());policies=Counter();classes=Counter();forms=Counter();unmatched=Counter();states=Counter()
    for r in a['rows']:
        if r['group']!='dynamic':continue
        c=r['current_codes'][0]
        if c not in refs:
            require(r['v531_bounded_family_evidence']['kind']=='current-elision-decision-and-natural-output','missing dynamic root')
            r['v531_encoded_policy']=dict(kind='elision-and-natural',policy='zero inline words only for proved redundant instruction; otherwise retained natural cost ledger',contexts=96)
            states['elision-and-natural']+=1;continue
        contexts=refs[c];missing=[x for x in contexts if rows[x['sequence_sha256']]['status']!='PASS_POLICY']
        ids=set()
        for x in contexts:
            q=rows[x['sequence_sha256']]
            for z in q.get('instructions',[]):
                ids.update(z['policy_ids']);policies.update(z['policy_ids']);classes[z['outer_class']]+=1
                f=tuple(z['form']);forms[f]+=1
                if 'ledger_policy' not in z:unmatched[f]+=1
        r['v531_encoded_policy']=dict(kind='reviewed-encoded-contexts' if not missing else 'review-required',policy_ids=sorted(ids),contexts=contexts,unresolved_sequences=[x['sequence_sha256'] for x in missing],scope='Actual encoded AC/I/X/Y and literal relocation; existing model admission conditions retained, existing compiler heuristic outside exact domain. No unconditional pulse price or new ordered request trace.')
        states[r['v531_encoded_policy']['kind']]+=1
    a.update(schema='gcc-pdp6-dynamic-encoded-policy-v565',dynamic_encoded_sequences=len(rows),dynamic_encoded_sequence_counts=dict(counts),dynamic_encoded_root_states=dict(states),dynamic_encoded_contexts=8910,dynamic_encoded_instruction_instances=sum(forms.values()),dynamic_encoded_policy_counts=dict(policies),dynamic_encoded_ea_classes=dict(classes),dynamic_encoded_form_counts=[[list(f),n] for f,n in sorted(forms.items())],dynamic_encoded_shared_domain_forms=[[list(f),n] for f,n in sorted(unmatched.items())],dynamic_sequence_evidence=rows,dynamic_encoded_policy_complete=counts=={'PASS_POLICY':1604},dynamic_per_context_cost_complete=False,full_context_complete=False,qualification_complete=False,release_ready=False,script_sha256=sha(__file__))
    bind()
    with arg.output.open('x') as out:json.dump(a,out,sort_keys=True,indent=2);out.write('\n')
    print('RESULT',dict(counts),dict(states),sum(forms.values()),'instructions',len(forms),'forms',len(unmatched),'shared-domain shapes',flush=True)
if __name__=='__main__':main()
