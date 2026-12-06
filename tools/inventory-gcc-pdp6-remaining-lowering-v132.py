#!/usr/bin/env python3
"""Map the 57 remaining generated lowering roots after the v131 POP repair.

Use the immutable pre-repair ordinals solely to identify review entries;
stable definition IDs and the v131 code map bind actual generated bodies.
Output-family links are conservative, not optimizer reachability proofs.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import runpy
import subprocess

HERE=Path(__file__).resolve().parent
OLD=runpy.run_path(str(HERE/'inventory-gcc-pdp6-compare-lowering-v129.py'))
sha,require=OLD['sha'],OLD['require']
W=('*movsi_nocache',)
PAIR=W+('*movdi',)
ADD=('*addsi3','*addsi3_nested_const','*ADDI_reg','*ADDI_const_plus_reg','*ADDB1','*ADDB2','pdp10_aos_and_move')
SUB=('*subsi3','*SUBI_reg','*SUBI_const_plus_reg','*SUBB','pdp10_sos_and_move')
NEG=('*negdi2','*negdi2_71_no_dmovn')
LSH=('LSH_right','*LSH_right_plus')
ASH=('ASH_right','*ASH_right_plus')
LSHC=('LSHC_right_71','LSHC_right','*LSHC_right_plus_71','*LSHC_right_plus')
ASHC=('ASHC_right','ASHC','*ASHC_right_plus','ashrdi3_36','sign_extension_di')
AND=('*andsi3','*ANDI_reg','*ANDI_const_plus_reg','*ANDB1','*ANDB2')
BR=('cbranchsi','jump','test_and_skip')
CALL=('*call_reg','*call_mem2','*call_symbol','*call_mem1','*call_value_reg','*call_value_mem1','*call_value_mem2','*call_value_symbol','*call_value_mem3')
FRAME=W+('PUSH','POP','POPJ_17','MOVEI','MOVEI_sp','*move_from_sp','ADJSP_noKL10up_const','ADJSP_noKL10up_reg','pdp10_blt_setup','BLT')
BLOCK=W+ADD+('pdp10_blt_setup','BLT','MOVEI','*LDBzqi','*DPBqi','IBP','decrement_and_branch_until_zero','*andsi3','iorsi3')+BR
UDIV=PAIR+('pdp10_udivmodsi4_positive','pdp10_udivmodsi4_general')
SDIV=PAIR+('pdp10_sdivmodsi4_166',)

# Explicit branch and fallback dispositions. The source guard and full
# generated constructor are independently checked in the main routine.
# Entries: group, branch descriptions, output candidates, runtime edges.
SPEC={
451:('block',['reject unknown alignment; packed or fractional word length uses exact 9-bit copy loop','aligned local whole words use BLT setup/end; zero no emission; nonconstant or negative length declines','string and XBLT routes excluded; FAIL returns to generic block move'],BLOCK,('generic block move / memcpy fallback',)),
452:('block',['require word alignment and nonnegative constant whole-word size; zero no emission','one word or selected small Type166 size: scalar zero stores','otherwise seed zero and propagate with BLT; XBLT excluded','FAIL returns to generic clear'],BLOCK,('generic block clear / memset fallback',)),
463:('integer',['extract either promoted packed formal byte before ADD; force second operand for MEM except register or +/-1','ordinary PLUS RTL'],W+ADD+('*extv_memsi','*extzv_memsi','*extzv_memsi_sequence'),()),
464:('integer',['native71 pre-KL10: force lhs register; retain offsettable rhs; try wide MEM preparation or materialize pair','emit normalized adddi3_71_no_dadd; native DADD excluded'],PAIR+('adddi3_71_no_dadd',),()),
465:('integer',['force lhs register when necessary; construct MINUS SI'],W+SUB,()),
466:('integer',['raw72: force nonoffsettable/non-regmem rhs to pair, emit raw72 subtract','native71 pre-KL10: prepare or force rhs, normalized subtract; later Dsub excluded'],PAIR+('subdi3_raw72','subdi3_71_no_dadd'),()),
467:('integer',['copy multiplicand into high AC of temporary pair; MUL/MULI/literal','reconstruct low bit35 from high bit0; copy low word result'],PAIR+('MUL','canonicalize_mulsi_low'),()),
468:('integer',['native71 signed widening product constructor'],('*mulsidi3',),()),
470:('integer',['all-ones CONST_INT or full all-ones CONST_DOUBLE becomes pair negation','native71: force pair operands and emit muldi3_71_no_dmul','raw72: force pairs and emit muldi3_raw72; otherwise FAIL'],PAIR+NEG+('muldi3_71_no_dmul','muldi3_raw72'),()),
472:('integer',['place dividend in high AC; TARGET_166 signed divide/remainder pair; force nonconstant divisor to register','copy quotient high word; other CPU IDIV excluded'],SDIV,()),
473:('integer',['same Type166 signed division pair; copy remainder low word; other CPU IDIV excluded'],SDIV,()),
476:('integer',['divisor one: quotient input/remainder zero','nonnegative constant divisor uses positive pair template; other divisor forced to register and general pair','copy both outputs; division by zero not defined C'],UDIV,()),
477:('integer',['divisor one copy input; nonnegative constant positive pair; other register general pair','copy high quotient; XKL2 excluded'],UDIV,()),
478:('integer',['divisor one zero; nonnegative constant positive pair; other register general pair','copy low remainder; XKL2 excluded'],UDIV,()),
479:('integer',['native71: indirect or nonoffsettable MEM address forced to Pmode register, copy MEM attributes','emit normalized pair NEG'],PAIR+NEG,()),
480:('integer',['allocate two temporaries, XOR bit35; signed GE selects original unsigned operand'],('xorsi3','*umaxsi3'),()),
481:('integer',['allocate two temporaries, XOR bit35; signed LE selects original unsigned operand'],('xorsi3','*uminsi3'),()),
485:('integer',['raw72 constant positive power of two <= 01000000: bias negative dividend then arithmetic right shift','other constants, variable divisors and native71 FAIL to generic division'],PAIR+('divdi3_pow2_bias',)+ASHC+LSHC+('xordisi3','iorsi3')+BR,('__divdi3 (generic fallback)',)),
486:('shift',['force HI source to register; emit ASH_left_hi'],W+('ASH_left_hi',),()),
487:('shift',['force HI source register; constant count negated for LSH_right_hi','variable count temporary NEG SI then logical right HI'],W+('negsi2','LSH_right_hi'),()),
488:('shift',['force HI source register; constant count negated for ASH_right_hi','variable count temporary NEG SI then arithmetic right HI'],W+('negsi2','ASH_right_hi'),()),
489:('shift',['constant count negated for LSH_right; variable count NEG SI then LSH'],('negsi2',)+LSH,()),
490:('shift',['constant negative hardware shift count selected for native71 or raw72','variable count temporary NEG SI then corresponding pair logical shift'],('negsi2',)+LSHC,()),
491:('shift',['constant negative count ASH_right; variable NEG SI then arithmetic right shift'],('negsi2',)+ASH,()),
492:('shift',['ordinary DI left-shift SET; native71 sign repair versus raw72 pair shift'],('*ashldi3','*ashldi3_71bit','LSHC_left','*LSHC_left_plus','*LSHC_left_plus_71bit','real_ashldi3'),()),
493:('shift',['raw72 constant <=35: logical shift then sign-test and OR mask; special mask boundaries 17/35','raw72 count36 specialized emitter; >=71 nonsize sign extend; otherwise ASHC count 1-n','raw72 variable: sign mask from high word, XOR pair, logical shift, XOR pair','native71 constant ASHC_right with negative count; variable NEG SI then ASHC'],PAIR+LSHC+ASHC+ASH+('negsi2','xordisi3','iorsi3','test_and_skip'),()),
494:('shift',['temporary NEG SI then rotate-right RTL, constant may simplify'],('negsi2','rotlsi3','*ROT_left_plus','*ROT_right','*ROT_right_plus'),()),
495:('shift',['raw72 only: temporary NEG SI then pair rotate-right RTL'],('negsi2','rotldi3','*ROTC_left_plus','*ROTC_right','*ROTC_right_plus'),()),
496:('integer',['ordinary AND SET, immediate or memory constraint selection'],AND,()),
502:('float',['pre-KI10 DFSC FAIL; KI10 normalization/FSC and XKL2 route excluded'],(),('generic DF scaling fallback (not a direct runtime symbol)',)),
503:('float',['bare local/pre-KI10 calls signed SF-to-SI helper and DONE'],CALL+W,('__fixsfsi',)),
504:('float',['local unsigned SF-to-SI helper and DONE'],CALL+W,('__fixunssfsi',)),
507:('float',['bare local/pre-KI10 signed SI-to-SF helper and DONE'],CALL+('movsf',),('__floatsisf',)),
508:('float',['bare local/pre-KI10 unsigned SI-to-SF helper and DONE'],CALL+('movsf',),('__floatunssisf',)),
509:('float',['both ABIs with bare conversions: unsigned DI-to-SF helper'],CALL+PAIR+('movsf',),('__floatundisf',)),
510:('float',['both ABIs canonical D: unsigned DI-to-DF helper'],CALL+PAIR+('*movdf_notKI10up',),('__floatundidf',)),
512:('float',['pre-KI10 unsigned SI-to-DF direct helper retains all 36 bits; later DF normalization route excluded'],CALL+('*movdf_notKI10up',),('__floatunsidf',)),
514:('float',['canonical D: nonregister destination uses temp and recursive register expand then DF move','register result uses SF-to-DF SET; G format excluded'],('*extendsfdf2','*movdf_notKI10up'),()),
515:('float',['bare canonical D: nearest-even DF-to-SF helper then result move; nonbare and G-format excluded'],CALL+('movsf',),('__truncdfsf2',)),
516:('control',['absolute integer computed-jump target masked to 18-bit Y; symbolic plus addend masked likewise','register/MEM targets retained; local JRST uses address half'],('*indirect_jump',),()),
517:('control',['ordinary CALL RTL; symbol, register and memory forms; tail/noreturn substitution in output'],CALL[:4],()),
518:('control',['CALL with value SET; symbol/register/memory forms'],CALL[4:],()),
519:('control',['call with zero argument-count operand; copy each value result SET; blockage preserves ordering'],CALL+W+('*movdi','movsf','*movdf_notKI10up','blockage'),()),
520:('control',['subtract minimum into index; signed lower and upper guards; indexed absolute ADDR_VEC jump table with USE'],W+SUB+BR+('*casesi_tablejump',),()),
534:('frame',['compute callee saves and total frame; small pure save uses PUSH, otherwise stack adjust/fixed slots or BLT','local static chain AC14 saved then initialized from AC0; move return PC for pretend args; set up frame pointer'],FRAME,()),
535:('frame',['restore regs reverse push/pop or fixed slots/BLT; return PC relocation; balance frame; POPJ_17'],FRAME,()),
536:('frame',['same epilogue without POPJ for sibling transfer'],FRAME,()),
537:('frame',['stack allocation returns effective SP+1, not raw pushdown pointer; constant ceil(units/4) or ADD3/ASH -2','pdp10_gen_stack_adjust local ADJSP expansion; extended excluded'],FRAME+ADD+ASH,()),
538:('frame',['pre-KL10 local large constants split into signed RH chunks; emit no zero residual','dynamic count forced register and ADJSP_noKL10up_reg; small constant retained'],('ADJSP_noKL10up_const','ADJSP_noKL10up_reg')+W,()),
539:('peephole',['equal constant shift counts in pointer UNSPEC/truncate: replace with truncate of source'],('truncsi',)+W,()),
540:('peephole',['equal pointer UNSPEC_SHIFT and arithmetic right count: replace with original SI value'],W,()),
543:('peephole',['two adjacent source words and destination stores followed by BLT; exact address adjacency guard; replace by adjusted BLT setup and copy'],('pdp10_blt_setup','BLT'),()),
553:('peephole',['native71 speed: fold two dead adjacent pair loads into memory ADD only when helper approves liveness, alignment, interference, address and cost'],('adddi3_71_no_dadd',),()),
554:('peephole',['same guarded adjacent pair folding into SUB'],('subdi3_71_no_dadd',),()),
555:('peephole',['increment and copy updated result; nonzero result AC; parallel two SETs'],('pdp10_aos_and_move',),()),
556:('peephole',['decrement and copy updated result; nonzero result AC; parallel two SETs'],('pdp10_sos_and_move',),()),
557:('peephole',['native speed +/-1 memory update/copy then AC copy; previous AC dead; retarget nonzero new AC'],('pdp10_aos_and_move','pdp10_sos_and_move'),()),
}
HELPERS={
 'pdp10_expand_movstrsi':'Unwrap BLK addresses; route alignment and length to byte-copy or BLT; XBLT/string excluded.',
 'pdp10_expand_clrstrsi':'Aligned local BLT clear or decline.',
 'use_xblt':'Returns false in all current unextended PDP6 profiles.',
 'pdp10_block_word_address':'Strip symbolic selector, retain physical Y displacement.',
 'expand_blt':'Constant whole words; materialize pointer values; atomic BLT control, inclusive end address.',
 'expand_blt_clear':'Zero/one/small scalar cases; seed plus BLT for larger blocks.',
 'expand_byte_copy':'Constant nonnegative 9-bit byte loop; tied decrement/branch; no copy at zero.',
 'pdp10_block_copy_byte_pointer':'Copy pointer, materialize frame EA, set POINT 9 only if selector absent.',
 'pdp10_pdp6_block_active_v59':'Architecture/tune selector for block policy.',
 'pdp10_pdp6_block_blt_v59':'Cost and size policy for scalar versus BLT; runtime forms bounded by address class.',
 'pdp10_address_base_offset':'Extract base and constant offset.',
 'pdp10_word_address_plus_one_p':'Same base and exactly one native word displacement.',
 'pdp10_prepare_wide_mem_v11':'Native speed, cost guard; retain offsettable MEM or materialize EA preserving metadata.',
 'pdp10_fold_pair_load_v11':'Reject live RHS, volatile/side-effecting reads, bad alignment, interference, nonadjacency or invalid address/cost.',
 'pdp10_gen_stack_adjust':'Local ADJSP; extended MOVEI/ADD excluded.',
 'pdp10_expand_prologue':'Pure push frame or fixed stack frame, local context save, return relocation and frame pointer.',
 'pdp10_expand_epilogue':'Restore symmetric frame, optionally POPJ.',
 'clobbered_regs':'Live non-call-used ACs, SP excluded.',
 'expand_save_or_restore_return_address':'Pretend-argument area moves return PC using AC0.',
 'expand_save_or_restore_regs':'Push/pop order, fixed-slot moves or BLT for contiguous save runs.',
 'expand_set_up_frame_pointer':'If needed, materialize local effective address via MOVEI.',
}


def verify(rows,expected):
    ids=[r['id'] for r in rows];require(set(ids)==expected and len(ids)==len(expected),'remaining lowering root domain mismatch')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('git-root','build-gcc','test-result','output'):p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args();root=a.git_root.resolve();gcc=root/'pdp10-gcc';backend=gcc/'gcc/config/pdp10';build=a.build_gcc.resolve();m=HERE.parent/'manifests'
    paths=[m/n for n in ('PDP6-GCC-EMISSION-20261204-V123.json','PDP6-GCC-MD-INVENTORY-20261204-V131.json','PDP6-GCC-POP-REBASE-20261204-V131.json','PDP6-GCC-COMPARE-LOWERING-20261204-V129.json','PDP6-GCC-MOVEMENT-LOWERING-20261204-V130.json')]
    old,md,rebase,comp,mov=[json.loads(f.read_text()) for f in paths];test=json.loads(a.test_result.read_text())
    for name,digest in rebase['parents'].items():require(sha((m/name).read_bytes())==digest,'stale parent '+name)
    require(sha(paths[1].read_bytes())==rebase['refreshed_md_sha256'],'stale MD baseline')
    for key,h in md['source_sha256'].items():require(sha((gcc/key).read_bytes())==h,'source drift '+key)
    for ledger in (comp,mov):
        for key,h in ledger['source_sha256'].items():
            if key.endswith('/pdp10.md'):continue
            require(sha((root/key).read_bytes())==h,'source drift '+key)
    emit=(build/'insn-emit.c').read_bytes();require(sha(emit)==rebase['generated_emit_sha256'],'generated lowering changed')
    require(subprocess.check_output([build/'genemit','pdp10.md'],cwd=backend)==emit,'regeneration differs')
    require(sha((build/'cc1').read_bytes())==md['cc1_sha256']==rebase['cc1_sha256']==test['tool_sha256']['cc1'],'compiler mismatch')
    require(sha((build/'insn-output.c').read_bytes())==md['generated_output_sha256'],'generated output drift')
    for k,h in test['source_sha256'].items():require(sha((HERE.parent/k).read_bytes())==h,'stale replay source '+k)
    require(len(test['results'])==68 and all(r['status']=='PASS' and r['checks']==['aap','simh'] for r in test['results']),'missing replay evidence')
    by_id={r['id']:r for r in md['definitions']};by_name={}
    for r in by_id.values():
        if r['classification']=='candidate' and any(g['output_format'] for g in r.get('generated',[])):
            by_name.setdefault(r['name'],[]).append(r['id'])
    def families(names):
        out=[]
        for name in names:
            require(name in by_name,'unknown output family '+name);out.extend(by_name[name])
        return sorted(set(out))
    expected=set(rebase['remaining_lowering_roots']);selected=[r for r in old['lowering_roots'] if r['code'] in SPEC]
    require(len(selected)==len(SPEC)==len(expected)==57,'remaining root count mismatch')
    rows=[];code_map={(r['id'],r['role']):r['new'] for r in rebase['code_map']}
    for r in selected:
        definition=by_id[r['id'].removesuffix('/split')];require(definition['classification']=='candidate','excluded root '+r['id'])
        code=code_map[(definition['id'],r['role'])];fn=r['generated_function'] if r['role']=='define_expand' else ('gen_split_' if r['role']=='split' else 'gen_peephole2_')+str(code)
        match=re.search(r'^'+re.escape(fn)+r' \([^\n]*\)\n.*?^\{\n(.*?)^\}\n',emit.decode('ascii'),re.M|re.S)
        require(match is not None and match[1]==r['generated_body'],'generated root drift '+fn)
        digest=sha(match[1].encode('ascii'));require(digest==rebase['unchanged_lowering_bodies'][r['id']],'rebase body drift')
        group,desc,names,edges=SPEC[r['code']]
        rows.append(dict(id=r['id'],old_code=r['code'],code=code,generated_function=fn,group=group,line=definition['line'],guard=definition['guard'],md_sha256=definition['sha256'],generated_body_sha256=digest,generated_calls=r['calls'],branches=desc,candidate_output_ids=families(names),runtime_edges=edges,status='reviewed-source-lowering'))
    verify(rows,expected)
    covered=set(rebase['reviewed_lowering_roots'])|expected
    all_current={r['id']+('/split' if g['role']=='split' else '') for r in by_id.values() if r['classification']=='candidate' for g in r.get('generated',[]) if g['output_format']==0}
    require(covered==all_current and len(covered)==104,'surviving lowering domain mismatch')
    src=(backend/'pdp10.c').read_text(encoding='ascii');helpers={}
    for name,desc in HELPERS.items():
        line,b=OLD['function_body'](src,name);helpers[name]=dict(line=line,body=b,sha256=sha(b.encode('ascii')),description=desc,calls=OLD['E']['source_calls'](b,r'gen_\w+|emit_\w+|pdp10_\w+|expand_\w+|force_reg|use_xblt|clobbered_regs'))
    negatives={}
    for name,bad in (('omitted-root',rows[1:]),('duplicate-root',rows+rows[:1])):
        try:verify(bad,expected)
        except ValueError as ex:negatives[name]=str(ex)
        else:raise ValueError('accepted negative control '+name)
    try:families(('*popsi_combine',))
    except ValueError as ex:negatives['removed-pop-family']=str(ex)
    else:raise ValueError('accepted removed POP family')
    result=dict(schema='gcc-pdp6-remaining-lowering-v132',parents={f.name:sha(f.read_bytes()) for f in paths},test_result_sha256=sha(a.test_result.read_bytes()),cc1_sha256=md['cc1_sha256'],generated_emit_sha256=sha(emit),tool_sha256=sha(Path(__file__).read_bytes()),source_sha256={str(x.relative_to(root)):sha(x.read_bytes()) for x in (backend/'pdp10.c',backend/'pdp10.md')},roots=rows,helpers=helpers,groups=dict(Counter(r['group'] for r in rows)),reviewed_lowering_roots=sorted(covered),remaining_lowering_roots=[],negative_controls=negatives,source_complete=False,deployment_ready=False,
                semantic_obligations=[dict(code=543,question='BLT peephole adjacency alone does not establish dataflow equivalence of removed shifts/stores, volatility, dead temporaries or overlap; investigate actual reachability before acceptance.'),dict(codes=[555,556],question='Check combined update/copy address interference and volatile read count; source matches alone do not prove equivalence.'),dict(code=493,question='Raw72 constant mask uses signed host left shift; check host UB and legal count domain.'),dict(code=502,question='DFSC fails on pre-KI10; generic fallback route remains to be mapped if selected.'),dict(question='Outstanding v130 semantic obligations other than removed POP remain open; see parent movement ledger.' )],scope='All surviving generated lowering roots mapped at source-constructor level; transitive generic lowering, non-MD writer review and semantic obligations remain open')
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('Reviewed',len(rows),'remaining roots; cumulative',len(covered),'/104; groups',result['groups'],'helper bodies',len(helpers),'branches',sum(len(r['branches']) for r in rows),'controls',len(negatives))


if __name__=='__main__':main()
