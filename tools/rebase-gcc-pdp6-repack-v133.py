#!/usr/bin/env python3
"""Rebase the reviewed MD domain after removing obsolete repack rewrites.

Check surviving generated functions and previously reviewed helpers,
and record the bounded ADJSP producer domain. Prior execution evidence
is historical unless replayed on the new compiler.
"""
import argparse
import json
from pathlib import Path
import re
import runpy
import subprocess

HERE=Path(__file__).resolve().parent
R=runpy.run_path(str(HERE/'rebase-gcc-pdp6-pop-v131.py'))
sha,require=R['sha'],R['require']
function_body=R['OLD']['function_body']
REMOVED='define_peephole2:a3dd9e4b51b925fc'
REMOVED_HELPERS={'pdp10_reorg_set_parts','pdp10_reorg_mem_addr','pdp10_reorg_unspec_code_p',
                 'pdp10_reorg_install_blt','pdp10_reorg_word_repack_blt','pdp10_reorg_word_repack_spill_blt',
                 'pdp10_reorg_word_repack_dmove_direct','pdp10_reorg_word_repack_dmove',
                 'pdp10_reorg_word_repack_copies','pdp10_address_base_offset','pdp10_word_address_plus_one_p'}


def domain(before,after):
    require(set(before)-set(after)=={REMOVED} and not set(after)-set(before),'unexpected MD delta')
    require(all(R['normalize'](before[k])==R['normalize'](after[k]) for k in after),'surviving MD changed')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('git-root','old-build-gcc','build-gcc','old-source-dir','md-inventory','test-result','output'):
        p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args();root=a.git_root.resolve();gcc=root/'pdp10-gcc';backend=gcc/'gcc/config/pdp10';old=a.old_build_gcc.resolve();new=a.build_gcc.resolve();m=HERE.parent/'manifests'
    names=('PDP6-GCC-MD-INVENTORY-20261204-V131.json','PDP6-GCC-POP-REBASE-20261204-V131.json',
           'PDP6-GCC-REMAINING-LOWERING-20261204-V132.json','PDP6-GCC-STACK-LOWERING-20261204-V132.json',
           'PDP6-GCC-BITFIELD-EMISSION-20261204-V124.json','PDP6-GCC-ARITHMETIC-EMISSION-20261204-V125.json',
           'PDP6-GCC-CONTROL-EMISSION-20261204-V128.json','PDP6-GCC-COMPARE-LOWERING-20261204-V129.json',
           'PDP6-GCC-MOVEMENT-LOWERING-20261204-V130.json')
    paths=[m/n for n in names];ledgers=[json.loads(f.read_text()) for f in paths];md,prior,remaining,stack=ledgers[:4]
    latest=json.loads(a.md_inventory.read_text());test=json.loads(a.test_result.read_text())
    require(sha(paths[0].read_bytes())==prior['refreshed_md_sha256'],'stale v131 MD')
    for ledger in (prior,remaining,stack):
        for n,h in ledger['parents'].items():require(sha((m/n).read_bytes())==h,'stale parent '+n)
    oldsrc={n:(a.old_source_dir/(n.rsplit('.',1)[0]+'-before-v133.'+n.rsplit('.',1)[1])).read_text(encoding='ascii') for n in ('pdp10.c','pdp10.md','pdp10-protos.h')}
    for n in ('pdp10.c','pdp10.md'):require(sha(oldsrc[n].encode('ascii'))==md['source_sha256']['gcc/config/pdp10/'+n],'stale original '+n)
    for k,h in latest['source_sha256'].items():require(sha((gcc/k).read_bytes())==h,'current source drift '+k)
    require({k for k,h in md['source_sha256'].items() if latest['source_sha256'].get(k)!=h}=={'gcc/config/pdp10/pdp10.c','gcc/config/pdp10/pdp10.md'},'unexpected source changes')
    require(latest['actual_cc1_states']==md['actual_cc1_states'] and len(latest['actual_cc1_states'])==64,'profile state changed')
    require(sha((old/'cc1').read_bytes())==md['cc1_sha256']==test['tool_sha256']['before']['cc1'],'old compiler mismatch')
    require(sha((new/'cc1').read_bytes())==latest['cc1_sha256']==test['tool_sha256']['after']['cc1'],'new compiler mismatch')
    require(test['test_sha256']==sha((HERE/'test-gcc-pdp6-repack-removal-v133.py').read_bytes()),'test tool drift')
    require(len(test['results'])==84 and all(r['status']=='PASS' and r['identical'] and r['assembly']['before']==r['assembly']['after'] and len(r['checks'])==2 for r in test['results']),'missing regression evidence')
    for r in test['results']:require(sha((HERE.parent/'tests/semantic/regression'/(r['fixture']+'.c')).read_bytes())==r['source_sha256'],'fixture drift')
    for k,h in test['support_sha256'].items():require(sha((HERE.parent/'support'/k).read_bytes())==h,'support drift')
    for build,ledger in ((old,md),(new,latest)):
        for filename,key in (('insn-output.c','generated_output_sha256'),('insn-codes.h','generated_codes_sha256')):require(sha((build/filename).read_bytes())==ledger[key],'generated table mismatch '+filename)
    require(sha((old/'insn-emit.c').read_bytes())==prior['generated_emit_sha256']==remaining['generated_emit_sha256']==stack['generated_emit_sha256'],'old lowering mismatch')
    require(subprocess.check_output([new/'genemit','pdp10.md'],cwd=backend)==(new/'insn-emit.c').read_bytes(),'regenerated lowering mismatch')
    before={r['id']:r for r in md['definitions']};after={r['id']:r for r in latest['definitions']};domain(before,after)
    code_map=[];out={};lower={};candidate_lower=[];static=dynamic=dynamic_roots=0
    o1=(old/'insn-output.c').read_text(encoding='ascii');o2=(new/'insn-output.c').read_text(encoding='ascii');e1=(old/'insn-emit.c').read_text(encoding='ascii');e2=(new/'insn-emit.c').read_text(encoding='ascii')
    for k,r in after.items():
        for g,h in zip(before[k].get('generated',[]),r.get('generated',[])):
            code_map.append(dict(id=k,role=h['role'],old=g['code'],new=h['code']));fmt=h['output_format'];role=h['role']
            if fmt==3:
                b=R['body'](o1,'output_'+str(g['code']));c=R['body'](o2,'output_'+str(h['code']));require(b==c,'output body changed '+k);out[k]=sha(b.encode('ascii'))
            elif fmt==0:
                if role=='define_expand':f=j='gen_'+r['name']
                else:
                    stem='gen_split_' if role=='split' else 'gen_peephole2_';f=stem+str(g['code']);j=stem+str(h['code'])
                b=R['body'](e1,f);c=R['body'](e2,j);require(b==c,'lowering body changed '+k);lower[k+('/split' if role=='split' else '')]=sha(b.encode('ascii'))
            if r['classification']!='candidate':continue
            if fmt in (1,2):static+=len(r['alternatives'])
            elif fmt==3:dynamic+=len(r['alternatives']);dynamic_roots+=1
            elif fmt==0:candidate_lower.append(k+('/split' if role=='split' else ''))
    require((len(after),len(code_map),len(out),len(lower),static,dynamic,dynamic_roots,len(candidate_lower))==(570,565,132,122,391,189,119,103),'count drift')
    require(set(candidate_lower)==set(remaining['reviewed_lowering_roots'])-{REMOVED},'reviewed lowering domain mismatch')
    c=(backend/'pdp10.c').read_text(encoding='ascii');h=(backend/'pdp10-protos.h').read_text(encoding='ascii');helpers={}
    for name in sorted(REMOVED_HELPERS):
        line,b=function_body(oldsrc['pdp10.c'],name);require(re.search(r'\b'+name+r'\b',c+h) is None,'retained helper '+name)
        helpers[name]=dict(old_line=line,sha256=sha(b.encode('ascii')),disposition='removed obsolete repack helper')
    surviving={}
    for ledger in ledgers[3:]:
        for name,entry in ledger.get('helpers',{}).items():
            if name in REMOVED_HELPERS:continue
            if re.search(r'^'+re.escape(name)+r' \(',oldsrc['pdp10.c'],re.M) is None:continue
            l,b=function_body(oldsrc['pdp10.c'],name);n,d=function_body(c,name);require(b==d,'reviewed helper body changed '+name)
            surviving[name]=dict(old_line=l,new_line=n,sha256=sha(d.encode('ascii')))
    # All four calls of the public stack-adjust constructor. Keep the
    # source argument expressions, not assumptions about arbitrary RTL.
    adj=[];source_hashes={}
    for f in (gcc/'gcc/calls.c',gcc/'gcc/explow.c',gcc/'gcc/expr.c',backend/'pdp10.c',backend/'pdp10.md',backend/'pdp10-protos.h'):
        key=str(f.relative_to(root));source_hashes[key]=sha(f.read_bytes())
        for line,s in enumerate(f.read_text(encoding='ascii').splitlines(),1):
            if 'pdp10_gen_stack_adjust (' in s and not s.startswith('pdp10_gen_stack_adjust ('):
                adj.append(dict(source=key,line=line,text=s.strip()))
    require(len(adj)==4,'stack-adjust caller domain changed')
    require(any('GEN_INT (-stack_adjust / 4)' in x['text'] for x in adj) and any('GEN_INT (stack_adjust / 4)' in x['text'] for x in adj) and any('(words)' in x['text'] for x in adj) and any('(y)' in x['text'] for x in adj),'stack adjust source domain changed')
    # Example valid local stack, no address wrap: replicating -1 in
    # each half and adding is not equivalent to subtracting 1,,1.
    mask=(1<<36)-1;sp=(0o777000<<18)|0o1000;delta=(1<<18)|1
    actual=(sp+mask)&mask;expected=(sp-delta)&mask
    require(actual!=expected,'negative raw ADJSP control did not fail')
    negatives={}
    for name,bad in (('omitted-survivor',{k:v for k,v in after.items() if k!='define_insn:BLT'}),('retained-repack',dict(after,**{REMOVED:before[REMOVED]}))):
        try:domain(before,bad)
        except ValueError as exc:negatives[name]=str(exc)
        else:raise ValueError('accepted negative control '+name)
    result=dict(schema='gcc-pdp6-repack-rebase-v133',parents={f.name:sha(f.read_bytes()) for f in paths},refreshed_md_sha256=sha(a.md_inventory.read_bytes()),test_result_sha256=sha(a.test_result.read_bytes()),tool_sha256=sha(Path(__file__).read_bytes()),cc1_sha256=latest['cc1_sha256'],source_sha256=latest['source_sha256'],additional_source_sha256=source_hashes,generated_emit_sha256=sha((new/'insn-emit.c').read_bytes()),generated_output_sha256=latest['generated_output_sha256'],generated_codes_sha256=latest['generated_codes_sha256'],removed_definition=before[REMOVED],removed_helpers=helpers,unchanged_helpers=surviving,code_map=code_map,unchanged_dynamic_bodies=out,unchanged_lowering_bodies=lower,reviewed_lowering_roots=sorted(candidate_lower),remaining_lowering_roots=[],profile_states=64,static_paths=static,dynamic_paths=dynamic,dynamic_roots=dynamic_roots,reviewed_output_paths=static+dynamic,negative_controls=negatives,adj_sp=dict(callers=adj,negative_control=dict(sp=oct(sp),count=-1,actual=oct(actual),expected=oct(expected)),scope='positive allocations fitting local stack; negative constants use SUB; dynamic restore via saved SP; no supported negative register count producer identified'),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('Removed 1 MD root and',len(helpers),'helpers;',len(surviving),'reviewed C helpers unchanged;',len(candidate_lower),'lowering roots;',static+dynamic,'output paths; profiles 64')


if __name__=='__main__':main()
