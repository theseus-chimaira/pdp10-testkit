#!/usr/bin/env python3
"""Bind the four guarded assignment constructors and literal output guard
to the existing finite MD coverage ledger. Keep historical manifests.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

HERE = Path(__file__).resolve().parent
R = runpy.run_path(str(HERE/'rebase-gcc-pdp6-pop-v131.py'))
normalize, body, require = R['normalize'], R['body'], R['require']
CHANGED = {
    116: ('define_insn:move_two_halves', 'define_insn:move_two_halves'),
    536: ('define_peephole2:dbf406304825a6f0', 'define_peephole2:4d6eb455d45bc4e3'),
    537: ('define_peephole2:3338675a0457160d', 'define_peephole2:767084a44e8eaf8f'),
    538: ('define_peephole2:02c1aab2042e3c14', 'define_peephole2:3eea1d44f7e57349'),
    539: ('define_peephole2:4dd97b793d1d39c7', 'define_peephole2:792d3d5352e07710'),
}
GUARDS = {
    116: ('pdp10_halfword_constant_v139 (operands[1], 0)',
          'pdp10_halfword_constant_v139 (operands[2], 0)'),
    536: ('peep2_reg_dead_p (3, operands[0])',
          '!reg_overlap_mentioned_p (operands[0], operands[1])',
          '!reg_overlap_mentioned_p (operands[0], operands[2])',
          '!reg_overlap_mentioned_p (operands[1], operands[2])',
          '!side_effects_p (operands[1])', '!side_effects_p (operands[2])'),
    537: ('!reg_overlap_mentioned_p (operands[0], operands[1])',
          '!side_effects_p (XEXP (operands[0], 0))',
          '!side_effects_p (XEXP (operands[1], 0))'),
    538: ('!TARGET_EXTENDED', 'pdp10_halfword_constant_v139 (operands[1], 0)',
          'pdp10_halfword_constant_v139 (operands[2], 0)'),
    539: ('!TARGET_EXTENDED', 'peep2_reg_dead_p (3, operands[0])',
          '!reg_overlap_mentioned_p (operands[0], operands[2])',
          'pdp10_halfword_constant_v139 (operands[1], 1)',
          'plus_constant (operands[1], 1)'),
}
OUTPUT = {536:'define_insn:*EXCH',537:'define_insn:*SETZB',
          538:'define_insn:move_two_halves',539:'define_insn:move_two_halves'}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def domain(old,new):
    oldids={u for u,v in CHANGED.values() if u!=v}
    newids={v for u,v in CHANGED.values() if u!=v}
    require(set(old)-set(new)==oldids and set(new)-set(old)==newids,
            'unexpected definition IDs')
    require(all(normalize(old[k])==normalize(new[k])
                for k in old.keys() & new.keys() if k!='define_insn:move_two_halves'),
            'unchanged definition drift')
    for code,(u,v) in CHANGED.items():
        require(old[u]['generated'][0]['code']==new[v]['generated'][0]['code']==code,
                'wrong changed ordinal')
        require(old[u]['sha256']!=new[v]['sha256'],'missing definition change')
        require(all(g in new[v]['source'] for g in GUARDS[code]),
                'missing required guard/action at code '+str(code))
        require(old[u]['classification']==new[v]['classification']=='candidate',
                'changed supported-domain class')
    require(old['define_insn:move_two_halves']['alternatives']==new['define_insn:move_two_halves']['alternatives'],
            'literal output template changed')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('git-root','old-build-gcc','build-gcc','old-prefix','prefix',
                 'old-source','md-inventory','test-result','halfword-result','output'):
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args()
    root=a.git_root/'pdp10-gcc'
    backend=root/'gcc/config/pdp10'
    oldb,newb=a.old_build_gcc.resolve(),a.build_gcc.resolve()
    paths=[HERE.parent/'manifests'/n for n in (
        'PDP6-GCC-MD-INVENTORY-20261204-V138.json',
        'PDP6-GCC-SCALAR-STORE-REBASE-20261204-V138.json')]
    prior,parent=[json.loads(f.read_text()) for f in paths]
    latest=json.loads(a.md_inventory.read_text())
    test=json.loads(a.test_result.read_text())
    half=json.loads(a.halfword_result.read_text())
    require(sha(paths[0])==parent['refreshed_md_sha256'],'stale v138 parent')
    require(prior['actual_cc1_states']==latest['actual_cc1_states'] and
            len(latest['actual_cc1_states'])==64,'profile drift')
    require(set(prior['source_sha256'])==set(latest['source_sha256']) and
            {k for k in prior['source_sha256'] if prior['source_sha256'][k]!=latest['source_sha256'][k]}==
            {'gcc/config/pdp10/pdp10.md','gcc/config/pdp10/pdp10.c'},
            'unexpected source change')
    for k,h in latest['source_sha256'].items():
        require(sha(root/k)==h,'stale source '+k)
    for n in ('pdp10.c','pdp10.md'):
        saved=a.old_source/n.replace('.', '-before-v139.',1)
        require(sha(saved)==prior['source_sha256']['gcc/config/pdp10/'+n],
                'old source mismatch '+n)
    proto_old=a.old_source/'pdp10-protos-before-v139.h'
    proto_new=backend/'pdp10-protos.h'
    require(proto_old.read_text().replace(
        'int\t\tpdp10_scalar_mem_p PARAMS ((rtx op));',
        'int\t\tpdp10_scalar_mem_p PARAMS ((rtx op));\nextern int\tpdp10_halfword_constant_v139 PARAMS ((rtx, int));')==
        proto_new.read_text(),'unexpected prototype delta')
    # Prove the only C implementation change is the helper insertion.
    before=(a.old_source/'pdp10-before-v139.c').read_text()
    after=(backend/'pdp10.c').read_text()
    marker='/* Keep the tag and signed displacement in independent RTL operands'
    start=before.index(marker)
    require(after.startswith(before[:start]) and after.endswith(before[start:]),
            'unexpected backend implementation delta')
    helper=after[start:len(after)-len(before[start:])]
    require('pdp10_halfword_constant_v139 (x, adjacent)' in helper,
            'missing helper')
    for b,m,k in ((oldb,prior,'old_cc1_sha256'),(newb,latest,'cc1_sha256')):
        require(sha(b/'cc1')==m['cc1_sha256']==test[k],'compiler mismatch')
        for f,key in (('insn-output.c','generated_output_sha256'),('insn-codes.h','generated_codes_sha256')):
            require(sha(b/f)==m[key],'generated table mismatch '+f)
    require(sha(newb/'cc1')==half['cc1_sha256'],'halfword compiler mismatch')
    require(test['test_sha256']==sha(HERE/'test-gcc-pdp6-assignment-combine-v139.py') and
            half['tool_sha256']==sha(HERE/'test-gcc-pdp6-halfword-constant-v139.py'),
            'test tool drift')
    for name,h in test['fixture_sha256'].items():
        require(sha(HERE.parent/'tests/semantic/regression'/name)==h,'fixture drift '+name)
    require(len(test['results'])==42 and all(r['status']=='PASS' and len(r['checks'])==2 for r in test['results']) and
            sum(r['mode']=='old' for r in test['results'])==2 and
            sum(r.get('compact_controls',0) for r in test['results'])==32 and
            sum(r.get('identical',False) for r in test['results'])==24,
            'incomplete replay')
    require(len(half['profiles'])==5 and sum(len(r['checks']) for r in half['profiles'])==252 and
            len(half['guest_checks'])==8,'incomplete halfword oracle')
    for name,h in half['tools'].items():
        require(h==test['tools_sha256'][name],'halfword tool mismatch '+name)
    require(test['old_tools_sha256']['pdp10-dec-none-as']==test['tools_sha256']['pdp10-dec-none-as'],'assembler drift')
    old,new=[{r['id']:r for r in m['definitions']} for m in (prior,latest)]
    domain(old,new)
    require(len(old)==len(new)==567,'MD count drift')
    rows=[{g['code']:(r,g) for r in m['definitions'] for g in r.get('generated',[])} for m in (prior,latest)]
    require(set(rows[0])==set(rows[1]) and len(rows[0])==562,'generated rows drift')
    emit=[(b/'insn-emit.c').read_bytes() for b in (oldb,newb)]
    require(sha(oldb/'insn-emit.c')==parent['generated_emit_sha256'],'old emit drift')
    for gen,name in (('genemit','insn-emit.c'),('genrecog','insn-recog.c')):
        require(subprocess.check_output([newb/gen,'pdp10.md'],cwd=backend)==
                (newb/name).read_bytes(),'regeneration mismatch '+name)
    out=[(b/'insn-output.c').read_text(encoding='ascii') for b in (oldb,newb)]
    dyn=0; lower=0; changed_bodies=[]; code_map=[]; roots=[]; static=dynamic=0
    for code,(r,g) in sorted(rows[0].items()):
        v,h=rows[1][code]
        require({k:v for k,v in g.items() if k!='name'}==
                {k:v for k,v in h.items() if k!='name'},
                'generated row changed '+str(code))
        require(normalize(r)['generated'][r['generated'].index(g)]==
                normalize(v)['generated'][v['generated'].index(h)],
                'generated name or metadata drift '+str(code))
        require((r['id'],v['id'])==CHANGED.get(code,(r['id'],r['id'])),
                'unexpected ID change '+str(code))
        code_map.append(dict(code=code,old=r['id'],new=v['id'],role=h['role']))
        fmt=h['output_format'];role=h['role']
        if fmt==3:
            require(body(out[0],'output_'+str(code))==body(out[1],'output_'+str(code)),
                    'dynamic body drift '+str(code))
            dyn+=1
        elif fmt==0:
            f='gen_'+v['name'] if role=='define_expand' else ('gen_split_' if role=='split' else 'gen_peephole2_')+str(code)
            x,y=[body(e.decode('ascii'),f) for e in emit]
            if x!=y:changed_bodies.append(code)
            else:lower+=1
        if v['classification']!='candidate':continue
        if fmt in (1,2):static+=len(v['alternatives'])
        elif fmt==3:dynamic+=len(v['alternatives'])
        elif fmt==0:roots.append(v['id']+('/split' if role=='split' else ''))
    require((dyn,lower,changed_bodies,static,dynamic,len(roots))==
            (132,120,[536,537,539],387,189,104),'generated coverage delta')
    mapping={u:v for u,v in CHANGED.values()}
    require(set(roots)=={mapping.get(k,k) for k in parent['reviewed_lowering_roots']},
            'lowering coverage reconciliation failed')
    archive_root=lambda prefix: prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    archives=[{str(f.relative_to(archive_root(prefix))):sha(f) for f in archive_root(prefix).rglob('*.a')}
              for prefix in (a.old_prefix,a.prefix)]
    require(archives[0]==archives[1]==parent['archives'] and len(archives[1])==20,'archive drift')
    negative={}
    tests=[('missing-survivor',{k:v for k,v in new.items() if k!='define_insn:POP'})]
    for code,guard in ((536,GUARDS[536][3]),(537,GUARDS[537][0]),(539,GUARDS[539][1])):
        key=CHANGED[code][1]
        bad=copy.deepcopy(new)
        bad[key]['source']=bad[key]['source'].replace(guard,'1')
        tests.append(('missing-guard-%d'%code,bad))
    for name,bad in tests:
        try:domain(old,bad)
        except ValueError as ex:negative[name]=str(ex)
        else:raise ValueError('accepted negative '+name)
    result=dict(schema='gcc-pdp6-assignment-combine-rebase-v139',
        parents={f.name:sha(f) for f in paths},refreshed_md_sha256=sha(a.md_inventory),
        test_result_sha256=sha(a.test_result),halfword_result_sha256=sha(a.halfword_result),
        tool_sha256=sha(Path(__file__)),cc1_sha256=latest['cc1_sha256'],
        source_sha256=dict(latest['source_sha256'],**{'gcc/config/pdp10/pdp10-protos.h':sha(proto_new)}),
        old_prototypes_sha256=sha(proto_old),helper_source=helper,
        generated_emit_sha256=sha(newb/'insn-emit.c'),generated_recog_sha256=sha(newb/'insn-recog.c'),
        generated_output_sha256=latest['generated_output_sha256'],generated_codes_sha256=latest['generated_codes_sha256'],
        changed=[dict(code=code,old=old[u],new=new[v],
                      candidate_output_ids=[OUTPUT[code]] if code in OUTPUT else [])
                 for code,(u,v) in sorted(CHANGED.items())],
        code_map=code_map,unchanged_definitions=562,unchanged_dynamic_bodies=dyn,
        unchanged_lowering_bodies=lower,changed_lowering_bodies=changed_bodies,
        static_paths=static,dynamic_paths=dynamic,reviewed_output_paths=static+dynamic,
        reviewed_lowering_roots=sorted(roots),remaining_lowering_roots=[],profile_states=64,
        archives=archives[1],negative_controls=negative,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('5 changed, 562 unchanged definitions; 576 output paths; 104 lowering roots; 64 profiles; 20 identical archives')


if __name__=='__main__':main()
