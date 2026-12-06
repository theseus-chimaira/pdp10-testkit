#!/usr/bin/env python3
"""Rebase immutable MD and lowering ledgers after removing invalid POP.

Generator ordinals change, so compare stable source IDs, normalized
metadata, and actual generated C bodies by their old/new code mapping.
Only the four invalid definitions may disappear. Earlier execution
evidence is not a replay on the rebuilt compiler.
"""
import argparse
import copy
import json
from pathlib import Path
import re
import runpy
import subprocess

HERE=Path(__file__).resolve().parent
OLD=runpy.run_path(str(HERE/'inventory-gcc-pdp6-compare-lowering-v129.py'))
sha,require=OLD['sha'],OLD['require']
REMOVED={'define_insn:*popsi_combine','define_insn:*popsf_combine',
         'define_peephole2:6282ab6e1ad2ef61','define_peephole2:a86a209a66bc226c'}


def normalize(row):
    r=copy.deepcopy(row);r.pop('line')
    for g in r.get('generated',[]):
        g.pop('code')
        # Generated unnamed entries use the preceding named entry or
        # source location plus a relative ordinal. The actual row's
        # stable identity, role, source and constraints remain checked.
        g['name']=re.sub(r'^\*pdp10\.md:\d+', '*pdp10.md:line',g['name'])
        if g['role']!='insn':g['name']=re.sub(r'\+\d+$','+ordinal',g['name'])
    return r


def body(source,name):
    m=re.search(r'^'+re.escape(name)+r' \([^\n]*\)\n.*?^\{\n(.*?)^\}\n',source,re.M|re.S)
    require(m is not None,'missing generated function '+name)
    return m[1]


def domain(before,after):
    require(set(before)-set(after)==REMOVED and not set(after)-set(before),'unexpected MD ID delta')
    require(all(normalize(before[k])==normalize(after[k]) for k in after),'surviving MD definition changed')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('git-root','old-build-gcc','build-gcc','md-inventory','test-result','output'):p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args();root=a.git_root.resolve();gcc=root/'pdp10-gcc';backend=gcc/'gcc/config/pdp10';old=a.old_build_gcc.resolve();new=a.build_gcc.resolve();m=HERE.parent/'manifests'
    names=('PDP6-GCC-EMISSION-20261204-V123.json','PDP6-GCC-MD-INVENTORY-20261204-V128.json','PDP6-GCC-CONTROL-EMISSION-20261204-V128.json','PDP6-GCC-COMPARE-LOWERING-20261204-V129.json','PDP6-GCC-MOVEMENT-LOWERING-20261204-V130.json')
    paths=[m/n for n in names];em,md,ctrl,comp,mov=[json.loads(f.read_text()) for f in paths]
    latest=json.loads(a.md_inventory.read_text());test=json.loads(a.test_result.read_text())
    for ledger in (comp,mov):
        for name,h in ledger['parents'].items():require(sha((m/name).read_bytes())==h,'stale parent '+name)
    require(ctrl['refreshed_md_sha256']==sha(paths[1].read_bytes()),'stale v128 MD')
    require(set(md['source_sha256'])==set(latest['source_sha256']),'source identity domain changed')
    require({k for k in md['source_sha256'] if md['source_sha256'][k]!=latest['source_sha256'][k]}=={'gcc/config/pdp10/pdp10.md'},'unexpected G1 source change')
    for k,h in latest['source_sha256'].items():require(sha((gcc/k).read_bytes())==h,'stale new source '+k)
    for ledger in (comp,mov):
        for k,h in ledger['source_sha256'].items():
            if k=='pdp10-gcc/gcc/config/pdp10/pdp10.md':continue
            require(sha((root/k).read_bytes())==h,'unexpected lowering source change '+k)
    require(md['actual_cc1_states']==latest['actual_cc1_states'] and len(latest['actual_cc1_states'])==64,'profile state changed')
    require(sha((old/'cc1').read_bytes())==md['cc1_sha256']==test['old_cc1_sha256'],'old compiler mismatch')
    require(sha((new/'cc1').read_bytes())==latest['cc1_sha256']==test['cc1_sha256'],'new compiler mismatch')
    require(sha((HERE/'test-gcc-pdp6-pop-scalar-v131.py').read_bytes())==test['test_sha256'],'stale replay tool')
    require(sha((HERE.parent/'tests/semantic/regression/gcc-pdp6-pop-scalar-decrement-v131.c').read_bytes())==test['fixture_sha256'],'stale witness')
    require(sha((HERE.parent/'tests/semantic/regression/gcc-packed-pointer-words-v60c.c').read_bytes())==test['stack_fixture_sha256'],'stale stack witness')
    require(len(test['results'])==21 and all(r['status']=='PASS' and r['checks']==['aap','simh'] for r in test['results']),'missing execution evidence')
    require(sum(r['name'].startswith('old-') and r['general_pop']>0 for r in test['results'])==3,'missing old negative controls')
    require(sum(r['name'].startswith('stack-') and r['stack_pop']>0 for r in test['results'])==2,'missing stack guard')
    require(test['old_tools_sha256']['pdp10-dec-none-as']==test['tools_sha256']['pdp10-dec-none-as'],'assembler changed')
    before={r['id']:r for r in md['definitions']};after={r['id']:r for r in latest['definitions']};domain(before,after)
    require(len(before)==575 and len(after)==571,'definition count mismatch')
    for build,ledger in ((old,md),(new,latest)):
        for filename,key in (('insn-output.c','generated_output_sha256'),('insn-codes.h','generated_codes_sha256')):require(sha((build/filename).read_bytes())==ledger[key],'generated table mismatch '+filename)
    require(subprocess.check_output([new/'genemit','pdp10.md'],cwd=backend)==(new/'insn-emit.c').read_bytes(),'stale new genemit')
    require(sha((old/'insn-emit.c').read_bytes())==em['generated_emit_sha256']==comp['generated_emit_sha256']==mov['generated_emit_sha256'],'old generated lowering mismatch')
    out={};lower={};code_map=[]
    old_out=(old/'insn-output.c').read_text(encoding='ascii');new_out=(new/'insn-output.c').read_text(encoding='ascii');old_emit=(old/'insn-emit.c').read_text(encoding='ascii');new_emit=(new/'insn-emit.c').read_text(encoding='ascii')
    static=dynamic=0;dynamic_roots=0;lowering=[]
    for k,r in after.items():
        for g,h in zip(before[k].get('generated',[]),r.get('generated',[])):
            code_map.append(dict(id=k,role=h['role'],old=g['code'],new=h['code']))
            fmt=h['output_format'];role=h['role']
            if fmt==3:
                b=body(old_out,'output_'+str(g['code']));c=body(new_out,'output_'+str(h['code']));require(b==c,'dynamic output body changed '+k);out[k]=sha(b.encode('ascii'))
            elif fmt==0:
                if role=='define_expand':f=j='gen_'+r['name']
                else:
                    stem='gen_split_' if role=='split' else 'gen_peephole2_';f=stem+str(g['code']);j=stem+str(h['code'])
                b=body(old_emit,f);c=body(new_emit,j);require(b==c,'lowering body changed '+k);lower[k+('/split' if role=='split' else '')]=sha(b.encode('ascii'))
            if r['classification']!='candidate':continue
            if fmt in (1,2):static+=len(r['alternatives'])
            elif fmt==3:dynamic+=len(r['alternatives']);dynamic_roots+=1
            elif fmt==0:lowering.append(k+('/split' if role=='split' else ''))
    require((len(code_map),len(out),len(lower),static,dynamic,dynamic_roots,len(lowering))==(566,132,123,391,189,119,104),'unexpected output/lowering counts')
    reviewed=({r['id'] for r in comp['roots']}|{r['id'] for r in mov['roots']})-REMOVED
    require(len(reviewed)==47 and set(lowering)-reviewed==set(mov['remaining_lowering_roots']),'lowering coverage reconciliation failed')
    negatives={}
    for name,bad in (('missing-survivor',{k:v for k,v in after.items() if k!='define_insn:POP'}),('retained-invalid-pattern',dict(after,**{'define_insn:*popsi_combine':before['define_insn:*popsi_combine']}))):
        try:domain(before,bad)
        except ValueError as ex:negatives[name]=str(ex)
        else:raise ValueError('accepted negative control '+name)
    result=dict(schema='gcc-pdp6-pop-rebase-v131',parents={f.name:sha(f.read_bytes()) for f in paths},refreshed_md_sha256=sha(a.md_inventory.read_bytes()),test_result_sha256=sha(a.test_result.read_bytes()),tool_sha256=sha(Path(__file__).read_bytes()),source_sha256=latest['source_sha256'],cc1_sha256=latest['cc1_sha256'],generated_emit_sha256=sha((new/'insn-emit.c').read_bytes()),generated_output_sha256=latest['generated_output_sha256'],generated_codes_sha256=latest['generated_codes_sha256'],removed=[before[k] for k in sorted(REMOVED)],unchanged_definitions=len(after),code_map=code_map,unchanged_dynamic_bodies=out,unchanged_lowering_bodies=lower,profile_states=64,static_paths=static,dynamic_paths=dynamic,dynamic_roots=dynamic_roots,reviewed_output_paths=static+dynamic,reviewed_lowering_roots=sorted(reviewed),remaining_lowering_roots=[k for k in lowering if k not in reviewed],negative_controls=negatives,source_complete=False,deployment_ready=False,scope='source rebase after invalid scalar POP removal; earlier execution evidence historical unless replayed on v131')
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('Removed',len(REMOVED),'unchanged',len(after),'generated rows',len(code_map),'dynamic bodies',len(out),'lowering bodies',len(lower),'output paths',static+dynamic,'reviewed lowering',len(reviewed),'/',len(lowering))


if __name__=='__main__':main()
