#!/usr/bin/env python3
"""G2.3 comparison and conditional peephole lowering ledger.

Bind each reviewed lowering root to its exact generated RTL constructor
and conservative downstream output families. Keep generic optimizer
reachability and non-MD writers separate from source-level mappings.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import runpy
import subprocess

HERE=Path(__file__).resolve().parent
R=runpy.run_path(str(HERE/'rebase-gcc-pdp6-md-v127.py'))
V=R['V'];E=V['V'];sha,require=V['sha'],V['require']
REL=('eq','ne','lt','le','gt','ge')
UNSIGNED=('ltu','gtu','leu','geu')
SET_FAMILIES=('*snesi','*sgesi','*sccsi','*snesf','*sltsf','*sgesf','*sccsf','*snedf','*sltdf','*sgedf')
RANGE_SET=('*sgeu','*sgeu_plus','*sltu','*sltu_plus')
BRANCH_FAMILIES=('cbranchsi','*cbranchsf','*cbranchdf','*CAI_reg','*CAI_const_plus_reg','*move_and_skipsi','*move_and_skipsf','test_and_skip','test_extract_skip','TLZN','jump')
RANGE_BRANCH=tuple('*cbranch'+r+s for r in ('geu','ltu') for s in ('','_mem','_plus'))
PEEP={562:('*AOJ','increment then compare new value against zero'),563:('decrement_and_branch_until_zero','decrement then compare new value against zero'),564:('*AOSx_and_move','increment, copy new value and compare; destination AC nonzero'),565:('*SOSx_and_move','decrement, copy new value and compare; destination AC nonzero'),566:('*AOJA','increment AC and unconditional transfer'),568:('*SOJA','decrement AC and unconditional transfer')}


def review(root):
    code=root['code'];name=root['id'].split(':',1)[1];b=root['generated_body'];families=[];branches=[];calls=[]
    if code in PEEP:
        target,desc=PEEP[code];families=[target];branches=[desc+'; retain label and relation from input RTL']
        require('gen_rtx_PARALLEL' in b,'peephole must emit parallel RTL')
    elif name in ('cmpsi','cmpsf'):
        branches=['save compare operands; DONE; no instruction emitted'];require('pdp10_compare_op0 = operand' in b and 'pdp10_compare_op1 = operand' in b,'compare state missing')
    elif name=='cmpdf':
        branches=['DF zero: save comparison against CONST0_RTX (DFmode); no instruction',
                  'nonzero DF: pre-KI10 __cmpdf2 call with two DF arguments; compare signed SI result against zero',
                  'later-CPU subtract DF branch excluded by all v128 profiles']
        calls=['__cmpdf2'];families=['cbranchsi','*cbranchdf','*sccsi'];require('__cmpdf2' in b and '!TARGET_KI10up' in b,'DF helper route missing')
    elif name[0] in ('s','b'):
        rel=name[1:];unsigned=rel in UNSIGNED;signed=rel.rstrip('u')
        require(signed in REL,'unknown relation '+name)
        require(re.search(r'gen_rtx_'+signed.upper()+r'\s*\(',b) is not None,'missing signed RTL relation '+name)
        require(b.count('pdp10_flip_sign_bit (')==(2 if unsigned else 0),'unexpected sign transform '+name)
        if unsigned:
            branches=['XOR bit35 of each operand before signed '+signed.upper()+' RTL; constants fold, other operands use XOR emitter']
            families=['xorsi3']+list(RANGE_SET if name[0]=='s' else RANGE_BRANCH)
        else:
            branches=['reuse compare operands and construct '+signed.upper()+' RTL']
            if name[0]=='s':branches.append('DF compare state: FAIL, generic expansion may use branch instead')
            if name=='bne':branches.append('pdp10_generate_cbranchdi currently returns 0; DONE path not taken')
        families+=list(SET_FAMILIES if name[0]=='s' else BRANCH_FAMILIES)
    else:raise ValueError('unknown comparison lowering '+name)
    return dict(id=root['id'],code=code,generated_function=root['generated_function'],generated_body_sha256=sha(b.encode('ascii')),generated_calls=root['calls'],branches=branches,
                candidate_output_ids=['define_insn:'+x for x in dict.fromkeys(families)],runtime_symbols=calls,status='reviewed-source-lowering')


def verify(rows,expected):
    ids=[r['id'] for r in rows];require(len(ids)==len(set(ids)) and set(ids)==expected,'comparison lowering domain mismatch')


def function_body(source,name):
    # K&R declarations precede the opening brace. Mask strings and
    # comments so indented closing braces and literal braces are safe.
    m=re.search(r'^'+re.escape(name)+r' \(',source,re.M)
    require(m is not None,'missing helper '+name)
    mask=re.sub(r'"(?:\\[\s\S]|[^"\\])*"|\'(?:\\[\s\S]|[^\'\\])*\'|/\*[\s\S]*?\*/|//[^\n]*',lambda x:' '*len(x[0]),source[m.start():])
    start=mask.index('{');depth=0
    for i in range(start,len(mask)):
        depth+=(mask[i]=='{')-(mask[i]=='}')
        if depth==0:return source.count('\n',0,m.start())+1,source[m.start():m.start()+i+1]
    raise ValueError('unbalanced helper '+name)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('git-root','build-gcc','test-result','output'):p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args();root=a.git_root.resolve();gcc=root/'pdp10-gcc';backend=gcc/'gcc/config/pdp10';build=a.build_gcc.resolve();m=HERE.parent/'manifests'
    paths=[m/n for n in ('PDP6-GCC-EMISSION-20261204-V123.json','PDP6-GCC-MD-INVENTORY-20261204-V128.json','PDP6-GCC-CONTROL-EMISSION-20261204-V128.json')]
    old,md,control=[json.loads(f.read_text()) for f in paths];test=json.loads(a.test_result.read_text())
    require(sha(paths[1].read_bytes())==control['refreshed_md_sha256'],'stale current MD parent')
    for name,digest in control['parents'].items():require(sha((m/name).read_bytes())==digest,'stale parent '+name)
    for k,h in md['source_sha256'].items():require(sha((gcc/k).read_bytes())==h,'source drift '+k)
    require(sha((build/'cc1').read_bytes())==md['cc1_sha256']==control['cc1_sha256']==test['tool_sha256']['cc1'],'compiler identity mismatch')
    emit=(build/'insn-emit.c').read_bytes();require(sha(emit)==old['generated_emit_sha256']==control['generated_emit_sha256'],'lowering identity changed')
    require(subprocess.check_output([build/'genemit','pdp10.md'],cwd=backend)==emit,'regenerated lowering differs')
    require(sha((build/'insn-output.c').read_bytes())==md['generated_output_sha256'],'output identity changed')
    require(sha((HERE/'test-gcc-pdp6-compare-lowering-v129.py').read_bytes())==test['test_sha256'],'stale test tool')
    require(test['pairs']==121 and len(test['results'])==16 and all(r['status']=='PASS' and len(r['checks'])==2 for r in test['results']),'missing guest evidence')
    relations=Counter()
    for r in test['results']:relations.update(r['relations'])
    require(set(relations)==set(REL),'unexpected observed relation domain')
    codes=set(range(453,463))|set(range(521,534))|set(PEEP);selected=[r for r in old['lowering_roots'] if r['code'] in codes];require(len(selected)==29,'lowering count mismatch')
    by_id={r['id']:r for r in md['definitions']};rows=[]
    for r in selected:
        require(by_id[r['id']]['classification']=='candidate','lowering root no longer candidate')
        fn=r['generated_function'];match=re.search(r'^'+re.escape(fn)+r' \([^\n]*\)\n.*?^\{\n(.*?)^\}\n',emit.decode('ascii'),re.M|re.S)
        require(match is not None and match[1]==r['generated_body'],'generated root drift '+fn)
        row=review(r);row['line']=by_id[r['id']]['line'];row['md_sha256']=by_id[r['id']]['sha256']
        for id in row['candidate_output_ids']:require(by_id[id]['classification']=='candidate','output family excluded '+id)
        rows.append(row)
    expected={r['id'] for r in selected};verify(rows,expected)
    # Actual initialized optab source distinguishes legacy compare/branch
    # expansion from combined cbranch MODE optab handlers.
    opt=(build/'insn-opinit.c').read_text(encoding='ascii')
    dispatch={k:dict(re.findall(pattern,opt)) for k,pattern in (
        ('setcc',r'setcc_gen_code\[\(int\) (\w+)\] = CODE_FOR_(\w+);'),
        ('bcc',r'bcc_gen_fctn\[\(int\) (\w+)\] = gen_(\w+);'),
        ('cmp',r'cmp_optab->handlers\[\(int\) (\w+)\]\.insn_code = CODE_FOR_(\w+);'))}
    require(dispatch['setcc']=={x.upper():'s'+x for x in REL+UNSIGNED} and dispatch['bcc']=={x.upper():'b'+x for x in REL+UNSIGNED},'comparison dispatch changed')
    require(all(dispatch['cmp'].get(x+'mode')=='cmp'+x.lower() for x in ('SI','SF','DF')),'compare mode dispatch changed')
    require('cbranch_optab->handlers' not in opt,'combined compare-branch dispatch now present')
    helpers={};files={}
    for path,names in ((backend/'pdp10.c',('pdp10_flip_sign_bit','pdp10_generate_cbranchdi','pdp10_comparison_operator','condition_string','pdp10_compare_and_jump','pdp10_emit_cmp_and_jump_insns','pdp10_unextended_pointer_compare_operand')),(gcc/'gcc/optabs.c',('emit_cmp_and_jump_insn_1',)),(gcc/'gcc/recog.c',('comparison_operator',))):
        src=path.read_text(encoding='ascii');key=str(path.relative_to(root));files[key]=sha(path.read_bytes())
        for name in names:
            line,b=function_body(src,name);helpers[name]=dict(source=key,line=line,body=b,sha256=sha(b.encode('ascii')))
    require('return 0;' in helpers['pdp10_generate_cbranchdi']['body'],'DI branch helper no longer stub')
    require('^ SIGN_BIT' in helpers['pdp10_flip_sign_bit']['body'] and 'gen_xorsi3' in helpers['pdp10_flip_sign_bit']['body'],'sign flip changed')
    negatives={}
    for name,bad in (('omitted-root',rows[1:]),('duplicate-root',rows+rows[:1])):
        try:verify(bad,expected)
        except ValueError as ex:negatives[name]=str(ex)
        else:raise ValueError('accepted negative control '+name)
    bad=dict(next(r for r in selected if r['id']=='define_expand:bgeu'));bad['generated_body']=bad['generated_body'].replace('pdp10_flip_sign_bit (','unreviewed_transform (',1)
    try:review(bad)
    except ValueError as ex:negatives['missing-sign-flip']=str(ex)
    else:raise ValueError('accepted missing sign flip')
    remaining=[r['id'] for r in old['lowering_roots'] if r['id'] not in expected]
    result=dict(schema='gcc-pdp6-compare-lowering-v129',parents={f.name:sha(f.read_bytes()) for f in paths},test_result_sha256=sha(a.test_result.read_bytes()),cc1_sha256=md['cc1_sha256'],generated_emit_sha256=sha(emit),generated_optab_sha256=sha((build/'insn-opinit.c').read_bytes()),source_sha256=files,tool_sha256=sha(Path(__file__).read_bytes()),roots=rows,helpers=helpers,dispatch=dispatch,observed_final_relations=dict(relations),negative_controls=negatives,remaining_lowering_roots=remaining,
                scope='comparison and conditional peephole source mappings; candidate output IDs not exhaustive optimizer reachability; generic cbranchsi predicate broader than condition printer; G5 universal exclusion remains unproved; non-MD writer inventory unchanged',source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('Reviewed',len(rows),'/',len(old['lowering_roots']),'lowering roots; remaining',len(remaining),'helper bodies',len(helpers),'observed cbranchsi',sum(relations.values()),'negative controls',len(negatives))


if __name__=='__main__':main()
