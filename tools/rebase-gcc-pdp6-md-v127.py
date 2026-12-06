#!/usr/bin/env python3
"""Reconcile the v127 ADJBP repair with immutable G1/G2 evidence.

Only the two repaired MD definitions may differ semantically. Source
line movements are tracked by stable definition IDs. Earlier execution
evidence is historical, not automatically a replay on the new binary.
"""
import argparse
import copy
import json
from pathlib import Path
import re
import runpy

HERE=Path(__file__).resolve().parent
V=runpy.run_path(str(HERE/'inventory-gcc-pdp6-arithmetic-emission-v125.py'))
sha,require=V['sha'],V['require']
EXPECTED={'define_insn:*ADJBP_noKL10up_minus_one','define_insn:*ADJBP_noKL10up_const'}


def normalized(row):
    r=copy.deepcopy(row);r.pop('line')
    for g in r.get('generated',[]):
        if not r['name']:
            g['name']=re.sub(r'^\*pdp10\.md:\d+', '*pdp10.md:line',g['name'])
    return r


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--git-root',type=Path,required=True);p.add_argument('--build-gcc',type=Path,required=True)
    p.add_argument('--prefix',type=Path,required=True);p.add_argument('--md-inventory',type=Path,required=True)
    p.add_argument('--test-result',type=Path,required=True);p.add_argument('--work',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();root=a.git_root.resolve();gcc=root/'pdp10-gcc';m=HERE.parent/'manifests'
    parents=[m/x for x in ('PDP6-GCC-MD-INVENTORY-20261204-V122.json','PDP6-GCC-EMISSION-20261204-V123.json','PDP6-GCC-BITFIELD-EMISSION-20261204-V124.json','PDP6-GCC-ARITHMETIC-EMISSION-20261204-V125.json')]
    old,em,bit,arith=[json.loads(f.read_text()) for f in parents];new=json.loads(a.md_inventory.read_text());test=json.loads(a.test_result.read_text())
    require(em['parent_sha256']==sha(parents[0].read_bytes()) and bit['parent_sha256']==sha(parents[1].read_bytes()),'stale parent chain')
    for f in parents[:3]:require(arith['parent_sha256'][f.name]==sha(f.read_bytes()),'stale arithmetic parent')
    require(set(old['source_sha256'])==set(new['source_sha256']),'source identity domain changed')
    require({k for k in old['source_sha256'] if old['source_sha256'][k]!=new['source_sha256'][k]}=={'gcc/config/pdp10/pdp10.md'},'unexpected G1 source change')
    for k,h in new['source_sha256'].items():require(sha((gcc/k).read_bytes())==h,'stale refreshed G1 '+k)
    for ledger in (em,bit,arith):
        for k,h in ledger['source_sha256'].items():
            if k=='pdp10-gcc/gcc/config/pdp10/pdp10.md':continue
            require(sha((root/k).read_bytes())==h,'unexpected G2 source change '+k)
    require(old['actual_cc1_states']==new['actual_cc1_states'],'profile state changed')
    require(old['generated_codes_sha256']==new['generated_codes_sha256'],'instruction codes changed')
    build=a.build_gcc.resolve();prefix=a.prefix.resolve()
    require(sha((build/'insn-emit.c').read_bytes())==em['generated_emit_sha256'],'lowering changed')
    require(sha((build/'insn-output.c').read_bytes())==new['generated_output_sha256']==test['generated_output_sha256'],'output identity mismatch')
    require(sha((build/'cc1').read_bytes())==new['cc1_sha256']==test['cc1_sha256']==sha((prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1').read_bytes()),'compiler identity mismatch')
    require(test['template_cases']==1629 and len(test['results'])==14 and all(r['status']=='PASS' for r in test['results']),'missing ADJBP qualification')
    require(sha((HERE/'test-gcc-pdp6-adjbp-v127.py').read_bytes())==test['test_sha256'],'stale ADJBP test')
    before={r['id']:r for r in old['definitions']};after={r['id']:r for r in new['definitions']}
    require(set(before)==set(after),'definition ID domain changed')
    changed={k for k in before if normalized(before[k])!=normalized(after[k])}
    require(changed==EXPECTED,'unexpected definition changes '+str(changed))
    for k in changed:
        require(before[k]['profiles']==after[k]['profiles'] and len(before[k]['alternatives'])==3 and len(after[k]['alternatives'])==2,'repair alternative/profile mismatch')
    # Reconstruct the changed output families from the tested generated
    # strings, recording POINT literals as data rather than instructions.
    templates=test['templates'];repairs=[];names=set()
    for k in sorted(changed):
        r=after[k];branches=[]
        if k.endswith('minus_one'):
            inputs=[('alternative%d'%i,[t]) for i,t in enumerate(templates['minus_one'])]
        else:
            inputs=[('alternative%d %s'%(i,g),([templates['const'][0]] if i else [])+[templates['const'][j]]) for i in (0,1) for j,g in ((1,'positive RH immediate'),(2,'positive full literal'),(3,'negative signed counter'))]
        for i,(condition,ts) in enumerate(inputs):
            seq=[]
            for t in ts:
                for s in V['V']['statements'](t):
                    name=s.split()[0].upper();names.add(name)
                    literals=[]
                    for x in re.findall(r'\[([^\[\]]+)\]',s):
                        if x=='%2':kind='operand-value'
                        elif x in ('POINT 6,%0,11','POINT 6,%0,5','POINT 6,(17),5'):kind='byte-pointer-data'
                        else:raise ValueError('unreviewed literal '+x)
                        literals.append(dict(kind=kind,text=x))
                    seq.append(dict(mnemonic=name,text=s,literals=literals))
            branches.append(dict(id=k+'/branch%d'%i,condition=condition,sequence=seq,instruction_words=len(seq)))
        repairs.append(dict(id=k,old_sha256=before[k]['sha256'],new_sha256=r['sha256'],old_line=before[k]['line'],new_line=r['line'],alternatives=r['alternatives'],branches=branches))
    want_lengths={5,6,19,20,24,25}
    require({b['instruction_words'] for r in repairs for b in r['branches']}==want_lengths,'unexpected repair lengths')
    assembler=prefix/'bin/pdp10-dec-none-as';require(sha(assembler.read_bytes())==em['assembler_sha256'],'assembler changed')
    table=V['V']['OLD']['mnemonic_table'](root/'das/das.c')
    enc={n:dict(name=n,opcode='%03o'%(table[n]&0o777)) for n in sorted(names)}
    a.work.mkdir(parents=True,exist_ok=False);probe=V['V']['encoder_probe'](assembler.resolve(),a.work,enc)
    reviewed={r['id'] for r in em['dynamic_roots'] if r['status']=='reviewed-output-family'}|{r['id'] for r in bit['roots']}|{r['id'] for r in arith['roots']}|{'define_insn:*ADJBP_noKL10up_const'}
    static=[];dynamic=[]
    for r in after.values():
        if r['classification']!='candidate':continue
        for g in r.get('generated',[]):
            if g['output_format'] in (1,2):static+=r['alternatives']
            if g['output_format']==3:dynamic.append(r)
    resolved=sum(len(r['alternatives']) for r in dynamic if r['id'] in reviewed);total=sum(len(r['alternatives']) for r in dynamic)
    require((len(static),len(dynamic),total,len(reviewed),resolved)==(393,119,189,96,150),'unexpected rebase coverage counts')
    oldnames={n for j in (em,bit,arith) for n in j['encoder_probe']['words']}
    result=dict(schema='gcc-pdp6-md-rebase-v127',parent_sha256={f.name:sha(f.read_bytes()) for f in parents},refreshed_md_sha256=sha(a.md_inventory.read_bytes()),test_result_sha256=sha(a.test_result.read_bytes()),
                cc1_sha256=new['cc1_sha256'],source_sha256=new['source_sha256'],generated_output_sha256=new['generated_output_sha256'],generated_emit_sha256=em['generated_emit_sha256'],
                rebase_tool_sha256=sha(Path(__file__).read_bytes()),test_tool_sha256=test['test_sha256'],
                retained_execution_tools_sha256={n:sha((prefix/'bin'/n).read_bytes()) for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','dlink','p10run','pdp6','pdp6-aap','pdp6-aap-batch-v1')},
                template_fixture_sha256=sha((a.test_result.parent/'template-guards-v127.s').read_bytes()),
                support_sha256={n:sha((HERE.parent/'support'/n).read_bytes()) for n in ('crt0-upstream-v1.s','exit-v1.s','abort-v1.s')},
                changed_definitions=repairs,unchanged_definitions=len(after)-len(changed),profile_states=len(new['actual_cc1_states']),encoder_probe=probe,new_spellings=sorted(names-oldnames),
                static_paths=len(static),dynamic_roots=len(dynamic),dynamic_paths=total,reviewed_dynamic_roots=len(reviewed),reviewed_dynamic_paths=resolved,
                unresolved_dynamic_roots=[r['id'] for r in dynamic if r['id'] not in reviewed],source_complete=False,deployment_ready=False,
                scope='source-family rebase and targeted ADJBP execution; previous semantic evidence historical; dynamic nonpositive raw count reachability still to review')
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('Changed definitions',len(changed),'unchanged',len(after)-len(changed),'profiles',len(new['actual_cc1_states']))
    print('Static',len(static),'dynamic reviewed',resolved,'/',total,'roots',len(reviewed),'/',len(dynamic),'new spellings',result['new_spellings'])


if __name__=='__main__':main()
