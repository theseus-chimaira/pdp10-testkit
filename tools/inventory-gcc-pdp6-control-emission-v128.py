#!/usr/bin/env python3
"""Finish G2.2 conditional-control template families and rebase v128.

Bind the reviewed output functions to generated C and stable MD IDs.
The relation suffix domain, label transforms and recursive final scan
are explicit. Operand feasibility, lowering and costs remain separate.
"""
import argparse
import json
from pathlib import Path
import re
import runpy

HERE=Path(__file__).resolve().parent
R=runpy.run_path(str(HERE/'rebase-gcc-pdp6-md-v127.py'))
V=R['V']; E=V['V']; sha,require=V['sha'],V['require']

# Indexed literal templates in actual generated bodies. Each group
# states the controlling branch and the continuation helper if any.
J='pdp10_output_jrst'
C='pdp10_output_cbranch'
T='pdp10_output_test_and_skip'
U='pdp10_output_range_compare'
ROOTS={
    '*move_and_skipsi': [('alt0 tied AC',[0],None),('alt1 length1',[1],None),('alt2 length2 store',[2],None),('length2 destination AC0',[3],None),('length2 other destination; reverse condition',[4],J),('alt3 length3 explicit scratch',[5],None)],
    '*move_and_skipsf': [('alt0 tied AC',[0],None),('alt1 length1',[1],None),('length2 destination AC0',[2],None),('length2 other destination; reverse condition',[3],J),('alt2 length3 explicit scratch',[4],None)],
    'jump': [('label transfer',[],J)],
    'test_and_skip': [('label removal then bit test',[],T)],
    'test_extract_skip': [('construct mask=((1<<len)-1)<<(36-pos-len), remap label',[],T)],
    'TLZN': [('length1',[0],None),('length2 reverse skip then JRST',[1],None)],
    'cbranchsi': [('integer branch; float_p=0',[],C)],
    '*CAI_reg': [('exchange relation, length1',[0,1],None),('exchange then reverse relation, length2',[2],J)],
    '*CAI_const_plus_reg': [('exchange relation, length1',[0,1],None),('exchange then reverse relation, length2',[2],J)],
    '*cbranchsf': [('single float branch; float_p=1',[],C)],
    '*cbranchdf': [('alt0 high word versus zero',[0],None),('alt1 length1',[1],None),('alt1 length2 reverse skip',[2],J)],
    'decrement_and_branch_until_zero': [('alt0 AC',[0],None),('alt1 memory length1',[1],None),('alt1 length2 reverse skip',[2],J)],
    '*AOJ': [('alt0 AC',[0],None),('alt1 memory length1',[1],None),('alt1 length2 reverse skip',[2],J)],
    '*SOJA': [('target next nonnote or after barrier',[0],None),('other target',[1],None)],
    '*AOJA': [('target next nonnote or after barrier',[0],None),('other target',[1],None)],
    '*SOSx_and_move': [('length1',[0],None),('length2 reverse skip',[1],J)],
    '*AOSx_and_move': [('length1',[0],None),('length2 reverse skip',[1],J)],
}
for rel,trna in (('geu',0),('ltu',1)):
    for form in ('','_mem','_plus'):
        ROOTS['*cbranch'+rel+form]=[('adapt operands; trna=%d; %s'%(trna,form or 'register'),[],U)]


def branches(spec,ts,row,table):
    used={i for _,ids,_ in spec for i in ids};require(used==set(range(len(ts))),'unclassified output string '+row['id'])
    out=[]
    for i,(cond,ids,helper) in enumerate(spec):
        seq=[s for j in ids for s in E['describe'](ts[j],row,table)]
        out.append(dict(id=row['id']+'/branch%d'%i,condition=cond,template_indexes=ids,sequence=seq,continuation=helper))
    return out


def helper_specs():
    c=[]
    for f,base in ((0,0),(1,5)):
        for i in range(5):
            for length in ((1,) if i==0 else (1,2)):
                c.append(('float_p=%d, selected alternative=%d, length=%d%s'%(f,i,length,'; reverse condition' if length==2 else ''),[base+i],J if length==2 else None))
    # Selected alternative2 can also follow SI alt3 when a local
    # symbolic address is a plain symbol+RH displacement (not a BP).
    u=[('low=%s, high=%s, trna=%d'%(lo,hi,trna),[a,b]+([5] if trna else [])+[6],J)
       for a,lo in ((0,'MEM and lower bound zero'),(1,'literal'),(2,'RH immediate'))
       for b,hi in ((3,'literal'),(4,'RH immediate')) for trna in (0,1)]
    t=[('%s mask, length=%d%s'%(kind,length,'; reverse condition' if length==2 else ''),[i],J if length==2 else None)
       for i,kind in enumerate(('RH immediate','LH immediate','full literal','register or memory')) for length in (1,2)]
    j=[('ordinary label output; %F may follow acyclic label',[0,1],None),
       ('opt>=2, no fallthrough, eligible unconditional jump/tailcall/return, no cycle, size restriction; final_scan_insn',[1],'eligible-jump-call-return')]
    return {C:(c,3,'pdp10_comparison_operator'),U:(u,None,None),T:(t,0,'pdp10_equality_operator'),J:(j,None,None)}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for x in ('git-root','build-gcc','prefix','md-inventory','test-result','constant-replay','control-replay','work','output'):
        p.add_argument('--'+x,type=Path,required=True)
    a=p.parse_args();root=a.git_root.resolve();gcc=root/'pdp10-gcc';m=HERE.parent/'manifests';build=a.build_gcc.resolve();prefix=a.prefix.resolve()
    prev=m/'PDP6-GCC-MD-INVENTORY-20261204-V127.json';rebase=m/'PDP6-GCC-MD-REBASE-20261204-V127.json';em=m/'PDP6-GCC-EMISSION-20261204-V123.json'
    old,prior,emission=[json.loads(f.read_text()) for f in (prev,rebase,em)];new=json.loads(a.md_inventory.read_text());test=json.loads(a.test_result.read_text());const=json.loads(a.constant_replay.read_text());guards=json.loads(a.control_replay.read_text())
    require(sha(prev.read_bytes())==prior['refreshed_md_sha256'],'stale v127 MD')
    require(sha(em.read_bytes())==prior['parent_sha256'][em.name],'stale v123 emission')
    for name,h in prior['parent_sha256'].items():require(sha((m/name).read_bytes())==h,'stale prior '+name)
    require(set(old['source_sha256'])==set(new['source_sha256']),'source domain changed')
    require({k for k in old['source_sha256'] if old['source_sha256'][k]!=new['source_sha256'][k]}=={'gcc/config/pdp10/pdp10.md'},'unexpected source changes')
    for k,h in new['source_sha256'].items():require(sha((gcc/k).read_bytes())==h,'stale source '+k)
    for k,h in emission['source_sha256'].items():require(sha((root/k).read_bytes())==h,'stale emitter dependency '+k)
    require(old['actual_cc1_states']==new['actual_cc1_states'],'profile drift')
    require(old['generated_codes_sha256']==new['generated_codes_sha256'],'code ID drift')
    require(sha((build/'insn-emit.c').read_bytes())==prior['generated_emit_sha256'],'generated lowering changed')
    generated=(build/'insn-output.c').read_bytes();cc1=sha((build/'cc1').read_bytes())
    require(sha(generated)==new['generated_output_sha256']==test['generated_output_sha256']==const['generated_output_sha256'],'output identity mismatch')
    require(cc1==new['cc1_sha256']==test['cc1_sha256']==const['cc1_sha256']==sha((prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1').read_bytes()),'compiler identity mismatch')
    for replay,n in ((test,3407),(const,1629)):
        require(replay['template_cases']==n and len(replay['results'])==14 and all(x['status']=='PASS' for x in replay['results']),'missing execution guard')
        require(len({x['name'] for x in replay['results']})==14,'duplicate execution guard')
    require(sha((HERE/'test-gcc-pdp6-dynamic-adjbp-v128.py').read_bytes())==test['test_sha256'],'stale dynamic test')
    require(sha((HERE/'test-gcc-pdp6-adjbp-v127.py').read_bytes())==const['test_sha256'],'stale constant test')
    require(sha((HERE.parent/'tests/semantic/regression/gcc-packed-logical-adjbp-signed-v128.c').read_bytes())==test['fixture_sha256'],'stale C witness')
    require(guards['cc1_sha256']==cc1 and len(guards['results'])==12 and all(x['status']=='PASS' for x in guards['results']) and sum(len(x['checks']) for x in guards['results'])==20,'missing control guard')
    require(guards['test_sha256']==sha((HERE/'test-gcc-pdp6-control-emission-v128.py').read_bytes()),'stale control guard')
    for n,h in guards['tool_sha256'].items():require(sha((prefix/'bin'/n).read_bytes())==h,'stale guard tool '+n)
    for n,h in guards['support_sha256'].items():require(sha((HERE.parent/'support'/n).read_bytes())==h,'stale guard support '+n)
    for row in guards['results']:require(sha((HERE.parent/row['fixture']).read_bytes())==row['source_sha256'],'stale control fixture')
    before={r['id']:r for r in old['definitions']};after={r['id']:r for r in new['definitions']}
    require(set(before)==set(after),'definition ID drift')
    changed={k for k in before if R['normalized'](before[k])!=R['normalized'](after[k])}
    repair='define_insn:*ADJBP_noKL10up_dynamic';require(changed=={repair},'unexpected definition delta '+str(changed))
    table=E['OLD']['mnemonic_table'](root/'das/das.c');E['check_alias_source'](root)
    src=(gcc/'gcc/config/pdp10/pdp10.c').read_text(encoding='ascii');helpers={}
    for name,(spec,op,pred) in helper_specs().items():
        line,body=V['BIT']['body'](src,name);ts=V['strings'](body)
        row=dict(id=name,operands=[] if op is None else [dict(number=op,kind='match_operator',predicate=pred)])
        helpers[name]=dict(line=line,body=body,body_sha256=sha(body.encode('ascii')),templates=ts,branches=branches(spec,ts,row,table),
                           calls=E['source_calls'](body,r'output_asm_insn|pdp10_\w+|final_scan_insn|maybe_remove_label_and_following_code'))
    # These bodies choose or rewrite target labels but emit no additional
    # instruction mnemonic; final_scan targets existing reviewed roots.
    supporting={}
    for name in ('jrst_or_popj_p','jump_target','large_jump_address_p','pdp10_follow_jrst_label','pdp10_jrst_chain_has_cycle_p','follow_label','condition_string','pdp10_comparison_operator','pdp10_equality_operator','pdp10_output_call_as_jrst_p'):
        l,b=V['BIT']['body'](src,name);supporting[name]=dict(line=l,body=b,sha256=sha(b.encode('ascii')))
    rows=[];oldroots={r['id']:r for r in emission['dynamic_roots']}
    require({'define_insn:'+k for k in ROOTS}==set(prior['unresolved_dynamic_roots']),'control root coverage mismatch')
    for name,spec in ROOTS.items():
        k='define_insn:'+name;r=after[k];code=r['generated'][0]['code']
        match=re.search(r'^output_%d \(operands, insn\)\n.*?^\{\n(.*?)^\}\n'%code,generated.decode('ascii'),re.M|re.S)
        require(match is not None and match[1]==oldroots[k]['generated_body'],'control generated body drift '+k)
        ts=V['strings'](match[1]);row=dict(r)
        if name=='cbranchsi':
            # The generic comparison predicate is wider than the target
            # printer. Unsigned relations are normally sign-flipped by
            # expanders. Reachability of unsupported codes is G2.3/G5.
            row['predicate_scope']='EQ NE LT LE GT GE; other condition_string inputs abort'
        rows.append(dict(id=k,line=r['line'],code=code,alternatives=r['alternatives'],generated_body_sha256=sha(match[1].encode('ascii')),branches=branches(spec,ts,row,table),
                         predicate_scope=row.get('predicate_scope','target comparison predicate or fixed relation'),status='reviewed-output-family'))
    require(len(rows)==23 and sum(len(r['alternatives']) for r in rows)==39,'control path count mismatch')
    seqs=[b['sequence'] for r in rows+list(helpers.values()) for b in r['branches']]
    enc={e['name']:e for seq in seqs for s in seq for e in s.get('encodings',[])}
    # Repaired static dynamic-ADJBP template uses the already reviewed
    # v127 negative predecessor, plus runtime sign dispatch and IBP.
    replacement=[]
    for i,t in enumerate(test['templates']):
        seq=[]
        for s in E['statements'](t):
            n=s.split()[0].upper();require(n in table,'unknown repair spelling '+n)
            enc[n]=dict(name=n,opcode='%03o'%(table[n]&0o777))
            literals=[]
            for x in re.findall(r'\[([^\[\]]+)\]',s):
                require(x in ('%1','POINT 6,%0,11','POINT 6,%0,5','POINT 6,(17),5'),'unknown repair literal '+x)
                literals.append(dict(text=x,kind='operand-value' if x=='%1' else 'byte-pointer-data'))
            seq.append(dict(mnemonic=n,text=s,literals=literals))
        require(len(seq)==30,'dynamic ADJBP length drift');replacement.append(dict(alternative=i,sequence=seq,execution_paths=['positive IBP loop','zero no adjustment','negative P/S predecessor loop']))
    assembler=prefix/'bin/pdp10-dec-none-as';require(sha(assembler.read_bytes())==emission['assembler_sha256'],'assembler drift')
    a.work.mkdir(parents=True,exist_ok=False);probe=E['encoder_probe'](assembler.resolve(),a.work,enc)
    oldnames=set(prior['encoder_probe']['words'])
    for name in ('PDP6-GCC-EMISSION-20261204-V123.json','PDP6-GCC-BITFIELD-EMISSION-20261204-V124.json','PDP6-GCC-ARITHMETIC-EMISSION-20261204-V125.json'):
        oldnames.update(json.loads((m/name).read_text())['encoder_probe']['words'])
    result=dict(schema='gcc-pdp6-control-emission-v128',parents={f.name:sha(f.read_bytes()) for f in (prev,rebase,em)},refreshed_md_sha256=sha(a.md_inventory.read_bytes()),test_result_sha256=sha(a.test_result.read_bytes()),constant_replay_sha256=sha(a.constant_replay.read_bytes()),control_replay_sha256=sha(a.control_replay.read_bytes()),
                source_sha256=new['source_sha256'],cc1_sha256=cc1,generated_output_sha256=sha(generated),generated_emit_sha256=prior['generated_emit_sha256'],tool_sha256=sha(Path(__file__).read_bytes()),
                changed_definition=dict(id=repair,old_sha256=before[repair]['sha256'],new_sha256=after[repair]['sha256'],alternatives=after[repair]['alternatives'],replacement=replacement),unchanged_definitions=len(after)-1,profiles=len(new['actual_cc1_states']),
                roots=rows,helpers=helpers,supporting=supporting,encoder_probe=probe,new_spellings=sorted(set(enc)-oldnames),static_paths=393,dynamic_paths=189,dynamic_roots=119,reviewed_output_paths=582,
                scope='all candidate MD output paths mapped at template/family level; generic condition reachability, lowering, other stream writers, DAS/link and semantic/cost coverage remain open',source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('MD roots',len(rows),'paths',sum(len(r['alternatives']) for r in rows),'root branches',sum(len(r['branches']) for r in rows))
    print('Helpers',len(helpers),'branches',sum(len(h['branches']) for h in helpers.values()),'supporting',len(supporting),'spellings',len(enc),'new',result['new_spellings'])


if __name__=='__main__':main()
