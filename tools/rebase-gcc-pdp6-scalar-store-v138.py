#!/usr/bin/env python3
"""Reconcile v137/v138 MD and generated tables after scalar-store repair."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

HERE = Path(__file__).resolve().parent
R = runpy.run_path(str(HERE/'rebase-gcc-pdp6-pop-v131.py'))
normalize, body, require = R['normalize'], R['body'], R['require']
REMOVED = {
    'define_peephole:ba7b1ef9dfe9c11f', 'define_peephole:9f1ef4fb84aca224',
    'define_peephole:9c0d73c2de652b22', 'define_peephole:b6ef538d2d00b33a',
    'define_peephole2:442ad10497a9aa88', 'define_peephole2:8a247775208a1fab',
}
OUTPUT_IDS = {
    'define_peephole2:405df17d6cd5e96d': 'define_insn:fc84d3c0f5c34ab2',
    'define_peephole2:db281cc6d0c9f12b': 'define_insn:dacef3ac938341b1',
    'define_peephole2:d06b949718aafbcc': 'define_insn:*zstorehi',
}
ADDED = set(OUTPUT_IDS)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def domain(old, new):
    require(set(old)-set(new)==REMOVED and set(new)-set(old)==ADDED,
            'unexpected MD definition delta')
    require(all(normalize(old[k])==normalize(new[k]) for k in old.keys() & new.keys()),
            'surviving MD definition changed')
    for key in ADDED:
        src = new[key]['source']
        require('peep2_reg_dead_p (2, operands[0])' in src and
                '!reg_overlap_mentioned_p (operands[0], XEXP (operands[2], 0))' in src,
                'missing liveness or address guard')
    require('(set (match_dup 2) (zero_extend:SI (match_dup 1)))' in
            new['define_peephole2:d06b949718aafbcc']['source'],
            'full-word zero-extension not retained')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('git-root','old-build-gcc','build-gcc','old-prefix','prefix',
                 'md-inventory','test-result','output'):
        p.add_argument('--'+name,type=Path,required=True)
    a = p.parse_args()
    root = a.git_root/'pdp10-gcc'
    oldb, newb = a.old_build_gcc.resolve(), a.build_gcc.resolve()
    paths = [HERE.parent/'manifests'/name for name in (
        'PDP6-GCC-MD-INVENTORY-20261204-V137.json',
        'PDP6-GCC-OPTABS-20261204-V137.json',
        'PDP6-GCC-AOS-SHIFT-REBASE-20261204-V134.json')]
    prior, optabs, earlier = [json.loads(f.read_text()) for f in paths]
    latest = json.loads(a.md_inventory.read_text())
    test = json.loads(a.test_result.read_text())
    require(sha(paths[0])==optabs['refreshed_md_sha256'],'stale v137 MD inventory')
    require(prior['actual_cc1_states']==latest['actual_cc1_states'] and
            len(latest['actual_cc1_states'])==64,'profile state drift')
    require(set(prior['source_sha256'])==set(latest['source_sha256']) and
            {k for k in prior['source_sha256'] if prior['source_sha256'][k]!=latest['source_sha256'][k]}==
            {'gcc/config/pdp10/pdp10.md'},'unexpected source change')
    for key,h in latest['source_sha256'].items():
        require(sha(root/key)==h,'stale source '+key)
    for b,ledger,key in ((oldb,prior,'old_cc1_sha256'),(newb,latest,'cc1_sha256')):
        require(sha(b/'cc1')==ledger['cc1_sha256']==test[key],'compiler mismatch')
        for f,k in (('insn-output.c','generated_output_sha256'),('insn-codes.h','generated_codes_sha256')):
            require(sha(b/f)==ledger[k],'generated table mismatch '+f)
    require(test['test_sha256']==sha(HERE/'test-gcc-pdp6-scalar-store-v138.py'), 'test drift')
    require(len(test['results'])==44 and all(r['status']=='PASS' and len(r['checks'])==2 for r in test['results']), 'incomplete replay')
    require(sum(r['mode']=='old' for r in test['results'])==4 and
            sum(r.get('compact_store_controls',0) for r in test['results'])==24,
            'missing negative or compact store controls')
    require(test['old_tools_sha256']['pdp10-dec-none-as']==test['tools_sha256']['pdp10-dec-none-as'], 'assembler drift')
    old, new = [{r['id']:r for r in m['definitions']} for m in (prior,latest)]
    domain(old,new)
    require(len(old)==570 and len(new)==567,'MD count mismatch')
    backend = root/'gcc/config/pdp10'
    emit = [(b/'insn-emit.c').read_bytes() for b in (oldb,newb)]
    require(sha(oldb/'insn-emit.c')==earlier['generated_emit_sha256'], 'old emit table drift')
    require(subprocess.check_output([newb/'genemit','pdp10.md'],cwd=backend)==emit[1], 'stale new emit table')
    output = [(b/'insn-output.c').read_text(encoding='ascii') for b in (oldb,newb)]
    dyn=0; lower=0; code_map=[]
    for key in sorted(old.keys() & new.keys()):
        for g,h in zip(old[key].get('generated',[]),new[key].get('generated',[])):
            code_map.append(dict(id=key,role=h['role'],old=g['code'],new=h['code']))
            if h['output_format']==3:
                require(body(output[0],'output_'+str(g['code']))==body(output[1],'output_'+str(h['code'])), 'dynamic body drift '+key)
                dyn+=1
            elif h['output_format']==0:
                role=h['role']
                if role=='define_expand':
                    f=j='gen_'+new[key]['name']
                else:
                    stem='gen_split_' if role=='split' else 'gen_peephole2_'
                    f,j=stem+str(g['code']),stem+str(h['code'])
                require(body(emit[0].decode('ascii'),f)==body(emit[1].decode('ascii'),j),'lowering body drift '+key)
                lower+=1
    static=dynamic=0; roots=[]; new_roots=[]
    for key,row in new.items():
        if row['classification']!='candidate':continue
        for g in row.get('generated',[]):
            fmt=g['output_format']; role=g['role']
            if fmt in (1,2):static+=len(row['alternatives'])
            elif fmt==3:dynamic+=len(row['alternatives'])
            elif fmt==0:
                roots.append(key+('/split' if role=='split' else ''))
                if key in ADDED:
                    require(OUTPUT_IDS[key] in new and new[OUTPUT_IDS[key]]['classification']=='candidate', 'missing output family')
                    new_roots.append(dict(id=key,code=g['code'],candidate_output_ids=[OUTPUT_IDS[key]],body_sha256=hashlib.sha256(body(emit[1].decode('ascii'),'gen_peephole2_'+str(g['code'])).encode('ascii')).hexdigest(),source=row['source']))
    require((dyn,lower,static,dynamic,len(roots),len(new_roots))==(132,120,387,189,104,3),'coverage count mismatch')
    require(set(roots)==(set(earlier['reviewed_lowering_roots'])-REMOVED)|ADDED,'lowering coverage reconciliation failed')
    archive_root=lambda prefix: prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    archive_maps=[{str(f.relative_to(archive_root(prefix))):sha(f) for f in archive_root(prefix).rglob('*.a')} for prefix in (a.old_prefix,a.prefix)]
    require(archive_maps[0]==archive_maps[1] and len(archive_maps[1])==20,'archive delta')
    negative={}
    missing_guard=dict(new)
    key='define_peephole2:405df17d6cd5e96d'
    missing_guard[key]=dict(new[key],source=new[key]['source'].replace('peep2_reg_dead_p (2, operands[0])','1'))
    for name,bad in [('omitted-survivor',{k:v for k,v in new.items() if k!='define_insn:POP'}),
                     ('retained-unsafe',dict(new,**{k:old[k] for k in REMOVED})),
                     ('missing-liveness',missing_guard)]:
        try:domain(old,bad)
        except ValueError as ex:negative[name]=str(ex)
        else:raise ValueError('accepted negative '+name)
    result=dict(schema='gcc-pdp6-scalar-store-rebase-v138',parents={f.name:sha(f) for f in paths},refreshed_md_sha256=sha(a.md_inventory),test_result_sha256=sha(a.test_result),tool_sha256=sha(Path(__file__)),cc1_sha256=latest['cc1_sha256'],source_sha256=latest['source_sha256'],generated_emit_sha256=sha(newb/'insn-emit.c'),generated_output_sha256=latest['generated_output_sha256'],generated_codes_sha256=latest['generated_codes_sha256'],removed=[old[k] for k in sorted(REMOVED)],added=new_roots,code_map=code_map,unchanged_definitions=len(old.keys() & new.keys()),unchanged_dynamic_bodies=dyn,unchanged_lowering_bodies=lower,static_paths=static,dynamic_paths=dynamic,reviewed_output_paths=static+dynamic,reviewed_lowering_roots=sorted(roots),remaining_lowering_roots=[],profile_states=64,archives=archive_maps[1],negative_controls=negative,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('6 removed, 3 added, 564 unchanged; 576 output paths; 104 lowering roots; 64 profiles; 20 identical archives')


if __name__=='__main__':main()
