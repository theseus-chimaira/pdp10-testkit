#!/usr/bin/env python3
"""G2.3 movement and packed-field source-constructor mappings.

Keep the typed pointer routes and raw UNSPEC_ADJBP producers separate.
Candidate destinations are source-family links, not a proof of all
generic compiler transformations or of peephole semantic equivalence.
"""
import argparse
import json
from pathlib import Path
import re
import runpy
import subprocess

HERE=Path(__file__).resolve().parent
OLD=runpy.run_path(str(HERE/'inventory-gcc-pdp6-compare-lowering-v129.py'))
sha,require=OLD['sha'],OLD['require']
WORD=('*movsi_nocache',)
QI=('*movqi_reg','*movqi_subreg','*LDBqi','*LDBzqi','*DPBqi','*native_qi_reg_load','*native_qi_reg_store','truncsiqi2')
HI=('*movhi','*loadhi','*zloadhi','*sloadhi_1','*sloadhi_2','storehi','*zstorehi','*sstorehi','*native_hi_reg_load','*native_hi_reg_store','truncsihi2')
EXTRACT=('*extv_reg','*extv_mem','*extv_memsi','*extzv_reg_sequence','*extzv_memsi_sequence','*extzv_mem_sequence','*extzv_reg','*extzv_mem','*extzv_memsi','*scalar_qi_extzv_memsi','*scalar_hi_extzv_memsi')
INSERT=('*insv_reg','*insv_mem','*insv_memsi_32','*insv_memsi','*insv_memblk','*move_dpb','*move_dpb2','*HxRM','*HxLM','HRR')
ADDRESS=('MOVEI','MOVEI_sp','*move_from_sp','*MOVEI_const_plus_reg')
POINTER=WORD+('IBP','*ADJBP_0','*ADJBP_noKL10up_minus_one','*ADJBP_noKL10up_const','*ADJBP_noKL10up_dynamic','*addsi3','*andsi3','ashrsi3_pointer','LSH_right','HRR','cbranchsi','jump')

# Each entry is (ordered branch descriptions, candidate output families).
# Direct output IDs are resolved against the current MD, not a text-only
# mnemonic list. The original constructor and guard remain in the ledger.
SPEC={
436:(['dead zero-extension temporary, low QI subreg to scalar SI MEM; replace with whole-word store'],WORD),
439:(['dead zero-extension temporary, low HI subreg to scalar SI MEM; replace with whole-word store'],WORD),
441:(['SUBREG of ZERO_EXTRACT destination: unwrap low-QI source register or convert to SI; emit insertion and DONE','no_new_pseudos: widen constant register destination only','before reload: extracted source or constant through SI temporary, QI subreg offset 3; memory destination forces QI register','ordinary QI SET'],WORD+QI+EXTRACT+INSERT),
442:(['no_new_pseudos: widen constant register destination','SUBREG extract destination: low aligned 18-bit scalar MEM becomes full-word store; otherwise preserve insertion','extracted or constant source through SI temporary, HI subreg offset 2; force memory-store source to HI register','ordinary HI SET'],WORD+HI+EXTRACT+INSERT),
443:(['field exceeds word: FAIL','pre-XKL2: aligned halfword remains extract; normalize memory position; 32-bit pos0 becomes MOVE and ASH right 4','other signed extract continues to MD SET'],WORD+EXTRACT+('ASH_right',)),
444:(['field exceeds word: FAIL','pos0: word MOVE then logical right shift 36-len','right-aligned field: MOVE then AND low mask','other position: keep ZERO_EXTRACT RTL'],WORD+EXTRACT+('LSH_right','*andsi3')),
445:(['before reload: adjust DI memory to second SI word by UNITS_PER_WORD; bit63 maps to bit27, length9'],EXTRACT),
446:(['field exceeds word: FAIL','true 36-bit pos0 register-address MEM: full-word move and DONE','partial field including 32-bit insert: retain ZERO_EXTRACT destination and preserve neighbors'],WORD+INSERT),
447:(['promoted packed 9-bit parameter source: extract before CSE, use temporary when destination is not REG','canonicalize CONST_INT to signed 36-bit representation','ZERO_EXTRACT destination forces register source','ordinary SI SET'],WORD+EXTRACT+INSERT+ADDRESS),
448:(['native71 pre-KI10 negative small constant before reload: materialize positive magnitude then negate pair; copy destination if necessary','nonoffsettable or indirect memory: split to two SI transfers','otherwise keep DI SET for pair emitter'],WORD+('*movdi','*negdi2_71_no_dmovn')),
450:(['nonoffsettable or indirect memory: split DF pair to SI moves','otherwise retain DF SET; no native DMOVE on PDP6'],WORD+('*movdf_notKI10up',)),
483:(['signed QI extension constructor; register source'],('*extendqisi2_reg','*extendqisi2')),
484:(['native71 only: force pair into register, take low word, reconstruct bit35 from high word bit0, copy result'],WORD+('canonicalize_mulsi_low',)),
541:(['three-way swap, REG_DEAD temporary and at least one register operand; order operands for EXCH'],('*EXCH',)),
542:(['two zero assignments, at least one register operand; order register as second destination'],('*SETZB',)),
544:(['two UNSPEC_ADDRESS constants with left-half insertion: compose IOR of shifted address and low address'],('move_two_halves',)),
545:(['dead_or_set address temporary, build adjacent address pair as two symbolic halves'],('move_two_halves',)),
547:(['size-only local SI load/copy/decrement: construct parallel POP-shaped RTL'],('*popsi_combine',)),
548:(['size-only local SF load/copy/decrement: construct parallel POP-shaped RTL'],('*popsf_combine',)),
549:(['local SP or SP+offset address temporary dead after copy: retarget UNSPEC_ADDRESS directly'],ADDRESS),
}
HELPERS={
 'pdp10_scalar_mem_p':'Reject nested MEM and pointer storage; scalar metadata or qualifying frame-slot fallback; no unproven narrow frame register identity.',
 'pdp10_frame_address_p':'Classify real/virtual frame, argument and stack pointer addresses.',
 'pdp10_packed_parm_byte_position':'Recognize promoted SI MEM of one byte, frame address, actual packed formal parameter field; derive in-word position or decline.',
 'pdp10_expand_packed_parm_byte_load':'Build containing-word SI MEM, conservative alias identity and preserved volatility; dispatch signed/unsigned extract.',
 'pdp10_expand_extv':'Halfword decline; normalize memory; 32-bit high field MOVE/ASH; otherwise leave SIGN_EXTRACT.',
 'pdp10_expand_extzv':'High field MOVE/LSH; low field MOVE/AND; interior extraction left to MD.',
 'normalize_bitfield_mem':'Normalize constant byte offset with nonnegative remainder and add bit displacement.',
 'pdp10_expand_dmove':'Retain offsettable pairs; split nonoffsettable/indirect memory into SI components, integer or DF constants into physical words; order low first if high destination overlaps source address.',
 'pdp10_pair_load_low_first_v14':'Test high destination subreg overlap with memory source address.',
 'pdp10_split_integer_double':'Integer constants to physical high/low words with native71 versus raw72 layout.',
 'pdp10_const_logical_bit_pointer_p':'Local symbolic word decomposition and S=1 selector recognition; extended tags excluded.',
 'pdp10_expand_addbp3':'Normalize explicit short16 scaled index forms and selected constant C-unit multiples; do not divide already element-scaled short18.',
 'pdp10_expand_addbp_elements':'Constant S=1 exact16/32 scale by logical width, fold constant UNSPEC or emit raw signed ADJBP; runtime S selection emits typed one-bit arithmetic or native word/byte adjustment with common nonoverlapping result.',
 'pdp10_expand_addbp_units':'Constant whole-word symbolic Y update or ordinary ADD; try small IBP decomposition; otherwise typed pre-KL10 fallback.',
 'expand_adjust_byte_pointer_size':'Two/four bytes per word: signed floor quotient and mask remainder; other sizes: explicit positive/negative counted RTL loops; not hidden raw ADJBP.',
 'pdp10_emit_ibp1':'If memory destination, materialize temp then tied IBP and store; otherwise gen_IBP.',
 'maybe_expand_ibp':'Constant split into word adjustment and nonnegative IBPs; preserve symbolic Y and register RH when using addi path.',
 'expand_add_or_sub_pointer':'Normalize signed pointer increments; distinguish exact32, static symbolic folding, word pointers and typed byte pointers. Full function retained; other type/cast branches not independently qualified.',
}


def verify(rows,expected):
    ids=[r['id'] for r in rows];require(set(ids)==expected and len(ids)==len(expected),'movement root domain mismatch')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('git-root','build-gcc','test-result','output'):p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args();root=a.git_root.resolve();gcc=root/'pdp10-gcc';backend=gcc/'gcc/config/pdp10';build=a.build_gcc.resolve();m=HERE.parent/'manifests'
    paths=[m/n for n in ('PDP6-GCC-EMISSION-20261204-V123.json','PDP6-GCC-MD-INVENTORY-20261204-V128.json','PDP6-GCC-CONTROL-EMISSION-20261204-V128.json','PDP6-GCC-COMPARE-LOWERING-20261204-V129.json')]
    old,md,control,prior=[json.loads(f.read_text()) for f in paths];test=json.loads(a.test_result.read_text())
    for name,digest in prior['parents'].items():require(sha((m/name).read_bytes())==digest,'stale parent '+name)
    require(sha(paths[1].read_bytes())==control['refreshed_md_sha256'],'stale MD baseline')
    for key,h in md['source_sha256'].items():require(sha((gcc/key).read_bytes())==h,'source drift '+key)
    for key,h in prior['source_sha256'].items():require(sha((root/key).read_bytes())==h,'lowering source drift '+key)
    emit=(build/'insn-emit.c').read_bytes();require(sha(emit)==prior['generated_emit_sha256']==old['generated_emit_sha256'],'generated lowering changed')
    require(subprocess.check_output([build/'genemit','pdp10.md'],cwd=backend)==emit,'regeneration differs')
    require(sha((build/'cc1').read_bytes())==prior['cc1_sha256']==test['tool_sha256']['cc1'],'compiler mismatch')
    require(sha((build/'insn-output.c').read_bytes())==md['generated_output_sha256'],'generated output drift')
    require(test['test_sha256']==sha((HERE/'test-gcc-pdp6-movement-lowering-v130.py').read_bytes()),'test tool drift')
    require(len(test['results'])==30 and all(r['status']=='PASS' and r['checks']==['aap','simh'] for r in test['results']),'missing movement replay')
    for r in test['results']:
        require(sha((HERE.parent/'tests/semantic/regression'/(r['fixture']+'.c')).read_bytes())==r['source_sha256'],'stale fixture')
    for k,h in test['support_sha256'].items():require(sha((HERE.parent/k).read_bytes())==h,'stale support '+k)
    by_id={r['id']:r for r in md['definitions']};by_name={}
    for r in by_id.values():
        if r['classification']=='candidate' and any(g['output_format'] for g in r.get('generated',[])):
            by_name.setdefault(r['name'],[]).append(r['id'])
    def families(names):
        out=[]
        for name in names:
            require(name in by_name,'unknown output family '+name);out.extend(by_name[name])
        return sorted(set(out))
    selected=[r for r in old['lowering_roots'] if r['code'] in SPEC];require(len(selected)==len(SPEC)==20,'root count mismatch');rows=[]
    for r in selected:
        require(r['id'] in prior['remaining_lowering_roots'],'already mapped '+r['id']);definition=by_id[r['id'].removesuffix('/split')]
        fn=r['generated_function'];match=re.search(r'^'+re.escape(fn)+r' \([^\n]*\)\n.*?^\{\n(.*?)^\}\n',emit.decode('ascii'),re.M|re.S)
        require(match is not None and match[1]==r['generated_body'],'generated root drift '+fn)
        desc,names=SPEC[r['code']];rows.append(dict(id=r['id'],code=r['code'],line=definition['line'],guard=definition['guard'],md_sha256=definition['sha256'],generated_body_sha256=sha(match[1].encode('ascii')),generated_calls=r['calls'],branches=desc,candidate_output_ids=families(names),status='reviewed-source-lowering'))
    expected={r['id'] for r in selected};verify(rows,expected)
    src=(backend/'pdp10.c').read_text(encoding='ascii');helpers={}
    for name,desc in HELPERS.items():
        line,b=OLD['function_body'](src,name);helpers[name]=dict(line=line,body=b,sha256=sha(b.encode('ascii')),description=desc,calls=OLD['E']['source_calls'](b,r'gen_\w+|emit_\w+|pdp10_\w+|expand_\w+|maybe_expand_ibp|normalize_bitfield_mem|force_reg'))
    require('gen_rtx_ADJBP' in helpers['pdp10_expand_addbp_elements']['body'] and 'logical_width' in helpers['pdp10_expand_addbp_elements']['body'],'raw logical pointer path changed')
    require('gen_IBP' in helpers['pdp10_emit_ibp1']['body'],'IBP route missing')
    # Generic expr.c raw producers, static simplification and pointer
    # metadata dependencies are retained as open transitive obligations.
    expr=gcc/'gcc/expr.c';calls=OLD['E']['source_calls'](expr.read_text(encoding='ascii'),r'gen_rtx_ADJBP|pdp10_expand_addbp3|pdp10_expand_addbp_elements')
    controls={}
    for name,bad in (('omitted-root',rows[1:]),('duplicate-root',rows+rows[:1])):
        try:verify(bad,expected)
        except ValueError as ex:controls[name]=str(ex)
        else:raise ValueError('accepted negative control '+name)
    try:families(('unreviewed_output_v130',))
    except ValueError as ex:controls['unknown-output']=str(ex)
    else:raise ValueError('accepted unknown output')
    remaining=[x for x in prior['remaining_lowering_roots'] if x not in expected]
    obligations=[dict(codes=[436,439],question='Prove scalar slot invariant permits whole source word instead of masked QI/HI value.'),dict(codes=[547,548],question='Check temp liveness, source/destination address overlap, and whether POP left-half update is unobservable. No explicit guards for these in these two peepholes.'),dict(codes=[541,542,544,545],question='Verify alias, ordering and liveness for combined assignments.'),dict(codes=[448,450],question='Check split MEM metadata/volatility and address-unit correctness for nonoffsettable pair moves.'),dict(helper='expand_adjust_byte_pointer_size',question='Typed word adjustment uses full ADD; raw address wrap differs from RH-only update. Prove defined C object domain or repair if reachable.'),dict(helper='pdp10_simplify_unspec',question='Review constant fold count narrowing and general expr.c producer domains in G2.3/G5.')]
    result=dict(schema='gcc-pdp6-movement-lowering-v130',parents={f.name:sha(f.read_bytes()) for f in paths},test_result_sha256=sha(a.test_result.read_bytes()),cc1_sha256=prior['cc1_sha256'],generated_emit_sha256=sha(emit),tool_sha256=sha(Path(__file__).read_bytes()),source_sha256={str(x.relative_to(root)):sha(x.read_bytes()) for x in (backend/'pdp10.c',backend/'pdp10.md',expr)},roots=rows,helpers=helpers,pointer_output_ids=families(POINTER),generic_pointer_calls=calls,semantic_obligations=obligations,negative_controls=controls,remaining_lowering_roots=remaining,source_complete=False,deployment_ready=False,scope='source-constructor family links; no exhaustive generic lowering/peephole equivalence; non-MD writer inventory unchanged')
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('Reviewed',len(rows),'additional roots; cumulative',106-len(remaining),'/106; remaining',len(remaining),'helper bodies',len(helpers),'generic pointer calls',len(calls),'branches',sum(len(r['branches']) for r in rows),'controls',len(controls))


if __name__=='__main__':main()
