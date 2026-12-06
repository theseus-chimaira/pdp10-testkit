#!/usr/bin/env python3
"""Review the stack lowering subset and account for surviving POP sinks.

Use the v131 stable-ID rebase, not the pre-removal numeric ordinals.
The direct frame oracle is independent of the C compiler. Source-level
mapping does not certify every possible stack or optimizer state.
"""
import argparse
import json
from pathlib import Path
import re
import runpy
import subprocess

HERE=Path(__file__).resolve().parent
R=runpy.run_path(str(HERE/'inventory-gcc-pdp6-compare-lowering-v129.py'))
E=R['E'];sha,require=R['sha'],R['require']
SAVE=('PUSH','*pushsi_combine','*movsi_nocache','pdp10_blt_setup','BLT','ADJSP_noKL10up_const','MOVEI','MOVEI_sp')
RESTORE=('POP','*movsi_nocache','pdp10_blt_setup','BLT','ADJSP_noKL10up_const')
ADJUST=('ADJSP_noKL10up_const','ADJSP_noKL10up_reg')
SPEC={
    'prologue':(SAVE,('pure one-word save frame, or two/three words at Os: save FP first, then ascending saved ACs with PUSH','otherwise reserve all frame words, preserve local static chain if needed, relocate return address for pretend args, save registers in fixed slots or BLT runs, establish FP')),
    'epilogue':(RESTORE+('POPJ_17',),('same pure-frame predicate as prologue; POP saved ACs in descending order, FP last','otherwise restore fixed slots or BLT runs; relocate return address, subtract frame words','emit POPJ_17')),
    'sibcall_epilogue':(RESTORE,('same restore and frame adjustment, no POPJ; transfer to sibling is a separate call output family',)),
    'allocate_stack':(ADJUST+('MOVEI','MOVEI_sp','*movsi_nocache','*addsi3','ASH_right'),('round C storage units to words, constant division or (units+3)>>2','construct word address SP+1 before stack adjustment','emit stack adjustment using rounded positive allocation size')),
    'ADJSP':(ADJUST,('pre-KL10 small signed constant: ADD positive equal halves or SUB positive magnitude for negative','large constant: legal signed RH chunks without postreload pseudos','register count: replicate right half in scratch and ADD; current allocation callers nonnegative; negative raw count obligation remains','KL10/extended route excluded in supported profile')),
}
POP_NAMES=('*ADJBP_noKL10up_minus_one','*ADJBP_noKL10up_const','*ADJBP_noKL10up_dynamic','POP','POPJ','POPJ_17')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('git-root','build-gcc','frame-replay','stack-replay','scalar-replay','original-scalar-work','output'):p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args();root=a.git_root.resolve();gcc=root/'pdp10-gcc';backend=gcc/'gcc/config/pdp10';build=a.build_gcc.resolve();m=HERE.parent/'manifests'
    paths=[m/n for n in ('PDP6-GCC-EMISSION-20261204-V123.json','PDP6-GCC-MD-INVENTORY-20261204-V131.json','PDP6-GCC-POP-REBASE-20261204-V131.json','PDP6-GCC-POP-REPLAY-20261204-V131.json')]
    old,md,prior,scalar_old=[json.loads(f.read_text()) for f in paths]
    frame,stack,scalar=[json.loads(x.read_text()) for x in (a.frame_replay,a.stack_replay,a.scalar_replay)]
    require(sha(paths[1].read_bytes())==prior['refreshed_md_sha256'] and sha(paths[3].read_bytes())==prior['test_result_sha256'],'stale v131 evidence')
    for n,h in prior['parents'].items():require(sha((m/n).read_bytes())==h,'stale parent '+n)
    for k,h in md['source_sha256'].items():require(sha((gcc/k).read_bytes())==h,'source drift '+k)
    cc1=sha((build/'cc1').read_bytes());require(cc1==md['cc1_sha256']==prior['cc1_sha256']==frame['tool_sha256']['cc1']==stack['tool_sha256']['cc1']==scalar['cc1_sha256'],'compiler identity mismatch')
    require(sha((build/'insn-output.c').read_bytes())==prior['generated_output_sha256'],'generated output drift')
    emit=(build/'insn-emit.c').read_bytes();require(sha(emit)==prior['generated_emit_sha256'] and subprocess.check_output([build/'genemit','pdp10.md'],cwd=backend)==emit,'generated lowering drift')
    for replay,n,tool in ((frame,20,'test-gcc-pdp6-pop-frame-v132.py'),(stack,16,'test-gcc-pdp6-stack-lowering-v132.py'),(scalar,21,'test-gcc-pdp6-pop-scalar-v131.py')):
        require(replay['test_sha256']==sha((HERE/tool).read_bytes()),'replay tool drift '+tool)
        require(len(replay['results'])==n and all(r['status']=='PASS' and r['checks']==['aap','simh'] for r in replay['results']),'missing guest evidence '+tool)
    require(frame['source_sha256']==sha((HERE.parent/'tests/semantic/regression/gcc-pdp6-pop-frame-v132.c').read_bytes()),'stale frame fixture')
    require(frame['caller_sha256']==sha(runpy.run_path(str(HERE/'test-gcc-pdp6-pop-frame-v132.py'))['caller']().encode('ascii')),'stale frame caller')
    for r in stack['results']:require(r['source_sha256']==sha((HERE.parent/'tests/semantic/regression'/r['fixture']).read_bytes()),'stale stack fixture')
    # RTL dump block notes contain host allocation addresses. Compare
    # everything else, including exact assembly and guest dispositions.
    def without_rtl_hash(j):
        return dict(j,results=[{k:v for k,v in r.items() if k!='rtl_sha256'} for r in j['results']])
    require(without_rtl_hash(scalar)==without_rtl_hash(scalar_old),'scalar replay evidence changed')
    normalized_rtl={}
    for before,after in zip(scalar_old['results'],scalar['results']):
        dumps=[]
        for r,directory in ((before,a.original_scalar_work),(after,a.scalar_replay.parent)):
            candidates=list((directory/r['name']).glob('*.mach'));require(len(candidates)==1,'missing scalar RTL dump')
            data=candidates[0].read_bytes();require(sha(data)==r['rtl_sha256'],'stale scalar RTL dump')
            dumps.append(re.sub(rb'0x[0-9a-f]+(?= NOTE_INSN_BLOCK_(?:BEG|END)\b)',b'HOST_BLOCK',data))
        require(dumps[0]==dumps[1],'scalar RTL changed beyond block addresses '+after['name']);normalized_rtl[after['name']]=sha(dumps[0])
    by_id={r['id']:r for r in md['definitions']};rows=[]
    for name,(families,branches) in SPEC.items():
        id='define_expand:'+name;require(id in prior['remaining_lowering_roots'],'root not remaining '+id)
        r=next(r for r in old['lowering_roots'] if r['id']==id);d=by_id[id];fn=r['generated_function']
        match=re.search(r'^'+re.escape(fn)+r' \([^\n]*\)\n.*?^\{\n(.*?)^\}\n',emit.decode('ascii'),re.M|re.S)
        require(match is not None and match[1]==r['generated_body'],'generated root drift '+id)
        require(sha(match[1].encode('ascii'))==prior['unchanged_lowering_bodies'][id],'rebase body drift')
        ids=['define_insn:'+x for x in families]
        require(all(by_id[k]['classification']=='candidate' for k in ids),'unknown output family '+id)
        rows.append(dict(id=id,code=d['generated'][0]['code'],line=d['line'],md_sha256=d['sha256'],generated_body_sha256=sha(match[1].encode('ascii')),generated_calls=r['calls'],branches=branches,candidate_output_ids=ids,status='reviewed-source-lowering'))
    helpers={};files={}
    for path,names in ((backend/'pdp10.c',('clobbered_regs','expand_save_or_restore_return_address','expand_save_or_restore_regs','expand_set_up_frame_pointer','pdp10_gen_stack_adjust','pdp10_expand_prologue','pdp10_expand_epilogue','pdp10_pop_operand','pdp10_push_operand','pdp10_output_return','pdp10_output_maybe_bitptr_hi','pdp10_output_func_prologue','pdp10_output_func_epilogue','pdp10_function_profiler')),(gcc/'gcc/explow.c',('allocate_dynamic_stack_space',)),(gcc/'gcc/final.c',('profile_function',))):
        src=path.read_text(encoding='ascii');key=str(path.relative_to(root));files[key]=sha(path.read_bytes())
        for name in names:
            line,b=R['function_body'](src,name);helpers[name]=dict(source=key,line=line,body=b,sha256=sha(b.encode('ascii')))
    for n in ('calls.c','config/pdp10/pdp10.h'):
        f=gcc/'gcc'/n;files[str(f.relative_to(root))]=sha(f.read_bytes())
    pop_pattern=by_id['define_insn:POP'];require('pdp10_pop_operand' in pop_pattern['source'] and '!TARGET_EXTENDED' in pop_pattern['guard'],'POP guard drift')
    require('REGNO (op) == STACK_POINTER_REGNUM' in helpers['pdp10_pop_operand']['body'],'POP stack guard missing')
    require('clobbered[STACK_POINTER_REGNUM] = 0;' in helpers['clobbered_regs']['body'],'SP restore exclusion missing')
    # All actual POP/POPJ output spellings in current MD actions, plus
    # the return helper. Do not count comments as instructions.
    pop_ids={r['id'] for r in md['definitions'] if re.search(r'\bpopj?\s',str(r.get('action','')),re.I)}
    pop_ids.add('define_insn:POPJ_17');require(pop_ids=={'define_insn:'+n for n in POP_NAMES},'unexpected POP action domain')
    dispositions={n:('scratch stack on AC17' if 'ADJBP' in n else 'real stack POST_DEC' if n in ('POP','POPJ') else 'return helper uses AC17') for n in POP_NAMES}
    c=(backend/'pdp10.c').read_text(encoding='ascii');h=(backend/'pdp10.h').read_text(encoding='ascii')
    calls=E['source_calls'](c,r'output_asm_insn|asm_fprintf');pops=[x for x in calls if re.search(r'"pop\s',x['arguments'],re.I)]
    require(len(pops)==2 and all('pop 017,%0' in x['arguments'] for x in pops),'unexpected C POP output')
    macro=next(x for x in E['source_calls'](h,r'fprintf') if r'\tPOP %o,%o' in x['arguments'])
    require('STACK_POINTER_REGNUM' in macro['arguments'],'POP macro not stack based')
    emitted=sum(len(f['pop']) for r in frame['results'] for f in r['frames'].values());require(emitted==52,'frame POP count drift')
    dyn=sum(r['counts']['dynamic_adjust'] for r in stack['results']);sib=sum(r['counts']['sibling_call'] for r in stack['results']);require((dyn,sib)==(16,12),'stack selection count drift')
    reviewed=set(prior['reviewed_lowering_roots'])|{r['id'] for r in rows};remaining=[x for x in prior['remaining_lowering_roots'] if x not in reviewed]
    require(len(reviewed)==52 and len(remaining)==52,'lowering domain mismatch')
    result=dict(schema='gcc-pdp6-stack-lowering-v132',parents={f.name:sha(f.read_bytes()) for f in paths},replays={n:sha(f.read_bytes()) for n,f in (('frame',a.frame_replay),('stack',a.stack_replay),('scalar',a.scalar_replay))},scalar_normalized_rtl_sha256=normalized_rtl,cc1_sha256=cc1,generated_emit_sha256=sha(emit),tool_sha256=sha(Path(__file__).read_bytes()),source_sha256=files,roots=rows,helpers=helpers,pop_md=[dict(id='define_insn:'+n,disposition=dispositions[n]) for n in POP_NAMES],pop_direct_output_calls=pops,pop_macro=macro,pop_return_helper='pdp10_output_return',frame_pop_occurrences=emitted,dynamic_adjust_occurrences=dyn,sibling_call_occurrences=sib,reviewed_lowering_roots=sorted(reviewed),remaining_lowering_roots=remaining,
        obligations=['raw ADJSP register negative count would carry into left half; identified allocation callers use nonnegative word counts; establish full producer domain before G5 closure','PUSH combine limited to actual SP; generic SP-specific RTL and alias semantics still require full optimizer-domain review','profile_function macro saves/restores context/structure registers on true stack; profiler hook is empty, no profiling runtime qualification','all remaining non-MD writer sites must be reconciled with previous reviewed helper sinks'],source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('Reviewed',len(rows),'additional roots;',len(reviewed),'/',len(reviewed)+len(remaining),'total; POP MD families',len(pop_ids),'direct C POP sinks',len(pops),'frame POPs',emitted)


if __name__=='__main__':main()
