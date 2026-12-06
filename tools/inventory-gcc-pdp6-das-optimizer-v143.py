#!/usr/bin/env python3
"""Source-bound G3a optimizer inventory and unchanged GCC object replay.

This is not a complete G3 encoder or link-relocation audit. The stable
function inventory records which decision and output families still
need their independent operand/relocation domain review.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
REG=ROOT/'tests/semantic/regression'
M=ROOT/'manifests'
# Predicate names in the shared pass1/pass2 decision order. The
# output action is a mapping, not a proof of every allowed operand.
REWRITES={
    'opt_jump_jrst_next_label':'invert conditional JUMP and replace target relocation',
    'opt_jrst_next_label':'remove adjacent unlabeled JRST',
    'opt_jump_jrst_transition':'defer second branch for adjacent-label decision',
    'opt_finish_pending_push':'retarget first MOVE/MOVEI/SETM AC; remove copy; re-encode overwrite',
    'opt_overwrite_prev':'re-encode next nonfaulting overwrite at previous word',
    'opt_redundant_mem_pair':'remove repeated direct MOVE/MOVEM',
    'opt_move_unary_fold':'replace opcode, retain EA and relocation',
    'opt_move_skip_fold':'replace opcode with SKIP family, retain EA and relocation',
    'opt_lshr_andi_redundant':'remove redundant immediate mask',
    'opt_movei_hrrz_redundant':'remove redundant right-half zero extension',
    'opt_zero_store':'replace accumulator-only MOVEI/SETZ and MOVEM with SETZB',
    'opt_zero_move_pair':'combine zero and register copy with SETZB',
    'opt_zero_pair':'combine two accumulator zeros with SETZB',
    'opt_immediate_fold':'replace MOVEI and ADDI/ANDI/IORI/IMULI by MOVEI',
    'opt_movei_right_shift_fold':'replace known positive MOVEI and right shift by MOVEI',
    'opt_movei_test_nonskip':'remove proven nonskipping test',
    'opt_movei_movn_fold':'replace MOVEI and MOVN with MOVNI',
    'opt_movei_unary_immediate_fold':'replace MOVEI and unary by immediate unary opcode',
    'opt_halfword_fold':'replace MOVE and ANDI/LSH by HRRZ/HLRZ/HRLZ',
    'opt_drop_line':'remove redundant direct register copies/initializations',
    'opt_move_literal_immediate':'replace small absolute MOVE literal with MOVEI',
    'opt_store_forward_emitted':'replace direct reload by register copy when encoded relocation matches',
}
OLD_REV='c48ba8edc7f6c133ffa50587a97f9dec2c326341'
CHANGED={'opt_ac_integer','opt_instruction_may_skip','opt_begin_line'}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(ok,message):
    if not ok:raise ValueError(message)


def functions(source):
    rows={}
    for m in re.finditer(r'^static (?:int|void) (opt_\w+)\([^;{}]*?\)\s*\n\{\n.*?^\}',source,re.M|re.S):
        name=m.group(1)
        require(name not in rows,'duplicate '+name)
        rows[name]=m.group()
    return rows


def body(source,name):
    m=re.search(r'^static (?:int|void) '+re.escape(name)+r'\([^;{}]*?\)\s*\n\{\n.*?^\}',source,re.M|re.S)
    require(m is not None,'missing '+name)
    return m.group()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','old-prefix','prefix','old-source','work','object-work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    root=a.git_root.resolve();old=a.old_prefix.resolve();new=a.prefix.resolve();w=a.work.resolve()
    ledger=M/'PDP6-GCC-TYPED-WRAP-REBASE-20261205-V142D.json'
    parent=json.loads(ledger.read_text())
    source=root/'das/das.c'
    before=a.old_source.read_text();after=source.read_text()
    require(subprocess.check_output(['git','-C',root/'das','show',OLD_REV+':das.c']).decode()==before,'old DAS source drift')
    of,nf=functions(before),functions(after)
    require(len(of)==len(nf) and set(of)==set(nf) and set(REWRITES)<=set(nf),'optimizer domain drift')
    require({k for k in of if of[k]!=nf[k]}==CHANGED,'unexpected optimizer delta')
    # No other function or text in DAS may have changed.
    normalized=after
    for k in CHANGED:normalized=normalized.replace(nf[k],of[k],1)
    require(normalized==before,'unreviewed DAS source changes')
    for k,h in parent['source_sha256'].items():require(sha(root/'pdp10-gcc'/k)==h,'compiler source drift '+k)
    pass_calls={}
    for stage in ('pass1_line','pass2_line','pass2_stmt','pass1_mark_relative_layout'):
        text=body(after,stage)
        pass_calls[stage]=re.findall(r'\b(opt_\w+)\s*\(',text)
    require(all(x in pass_calls['pass1_line'] and x in pass_calls['pass2_line']
                for x in set(REWRITES)-{'opt_move_literal_immediate','opt_store_forward_emitted'}),
            'shared decision disappeared')
    require('opt_move_literal_immediate' in pass_calls['pass1_line'] and
            'opt_move_literal_immediate' in pass_calls['pass2_stmt'] and
            'opt_store_forward_emitted' in pass_calls['pass2_line'],'mode-specific rewrite disappeared')
    archive_root=lambda p:p/'lib/gcc-lib/pdp10-dec-none/3.2'
    for k,h in parent['archives'].items():
        require(sha(archive_root(old)/k)==h==sha(archive_root(new)/k),'archive drift '+k)
    selection={}
    for name,prefix in (('old',old),('new',new)):
        env=dict(os.environ,PDP10_PREFIX=str(prefix))
        gcc=prefix/'bin/pdp10-dec-none-gcc'
        c=Path(subprocess.check_output([gcc,'-print-prog-name=cc1'],env=env,text=True).strip())
        asm=Path(subprocess.check_output([gcc,'-print-prog-name=as'],env=env,text=True).strip())
        require(sha(c)==parent['cc1_sha256'],'cc1 drift '+name)
        require(sha(asm)==sha(prefix/'bin/das'),'driver selected wrong DAS '+name)
        selection[name]={'cc1_sha256':sha(c),'as_sha256':sha(asm),
                         'das2_sha256':sha(prefix/'bin/das2')}
    replay_path=w/'guest-replay-final-v143/results-v143.json'
    r=json.loads(replay_path.read_text())
    require(r['das_sha256']==selection['new']['as_sha256'] and
            r['old_das_sha256']==selection['old']['as_sha256'],'replay assembler drift')
    require(r['fixture_sha256']==sha(ROOT/'misc/das/dxr-signed-immediate-opaque-skip-v143.s') and
            r['tool_sha256']==sha(ROOT/'tools/test-das-signed-immediate-opaque-skip-v143.py'),'replay source drift')
    require(len(r['results'])==10 and len(r['expected'])==23,'replay domain drift')
    for x in r['results']:
        expected=list(range(10))+list(range(12,19))+[22] if x['version']=='old' and 'plain' not in x['mode'] else []
        require(x['mismatches']==expected,'replay mismatch '+str(x))
    for k,h in r['tools_sha256'].items():require(sha(new/'bin'/k)==h==sha(old/'bin'/k),'non-DAS tool drift '+k)
    # Use the exact six adjacent C fixtures of the v142d typed replay.
    prev=json.loads((M/'PDP6-GCC-TYPED-WRAP-REPLAY-20261205-V142D.json').read_text())
    fixtures=prev['fixture_sha256']
    for k,h in fixtures.items():require(sha(REG/k)==h,'fixture drift '+k)
    runroot=a.object_work.resolve();runroot.mkdir(exist_ok=False)
    def cell(task):
        name,arch,bits,opt=task
        d=runroot/('%s-%s-%d-%s'%(Path(name).stem,arch,bits,opt));d.mkdir()
        hashes=[]
        for tag,prefix in (('old',old),('new',new)):
            output=d/(tag+'.dobj')
            cmd=[prefix/'bin/pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,
                 '-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-I'+str(ROOT/'support/include'),
                 '-c',REG/name,'-o',output]
            with (d/(tag+'.log')).open('w') as log:
                subprocess.run([str(x) for x in cmd],cwd=d,
                    env=dict(os.environ,PDP10_PREFIX=str(prefix)),stdout=log,stderr=subprocess.STDOUT,
                    check=True,timeout=60)
            hashes.append(sha(output))
        require(hashes[0]==hashes[1],'unoptimized GCC object changed '+d.name)
        return dict(fixture=name,arch=arch,bits=bits,opt=opt,object_sha256=hashes[0])
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(cell,itertools.product(sorted(fixtures),('base','pdp6'),(71,72),('O0','O2','Os'))))
    require(len(results)==72,'object replay incomplete')
    suite_markers={
        'full-v143.log':'das DXR binary and native self-test passed',
        'fast-v143.log':'das fast input and DXR equivalence tests passed',
        'link-v143.log':'DAS DOBJ/DARC/DLINK integration passed',
        'stream-v143.log':'das bounded stores passed',
        'phase-v143.log':'6/6 host phase naming and transport checks PASS',
        'layout-v143.log':'7/7 relative layout cases, DOBJ execution and DXR phase transport PASS',
        'optimizer-suite-final-v143.log':'DAIMOS SIXBIT filter contract passed',
        'reloc-v143.log':'PASS: 53 host DOBJ1 consumer checks',
    }
    for k,marker in suite_markers.items():require(marker in (w/k).read_text(),'missing suite completion '+k)
    # Reuse the tool chain sources as identity anchors, not as a claim
    # that their relocation/encoding branches have all been reviewed.
    sources=['das/das.c','das/das_native_runtime.h','das/Makefile',
             'daimos-tools/dobj.c','daimos-tools/dobj.h','daimos-tools/darc.c',
             'daimos-tools/dlink.c','daimos-tools/p10fold.c','daimos-tools/p10run.c']
    record=dict(schema='gcc-pdp6-das-optimizer-g3a-v143',parent_sha256=sha(ledger),old_das_git_revision=OLD_REV,
        source_sha256={k:sha(root/k) for k in sources},old_das_source_sha256=sha(a.old_source),
        optimizer_functions={k:dict(sha256=hashlib.sha256(v.encode()).hexdigest(),changed=k in CHANGED)
                             for k,v in sorted(nf.items())},
        rewrite_families=REWRITES,stage_calls=pass_calls,tool_sha256=sha(Path(__file__)),
        replay_sha256=sha(replay_path),driver_selection=selection,archives=parent['archives'],
        fixture_sha256=fixtures,gcc_objects=results,
        suite_log_sha256={k:sha(w/k) for k in suite_markers},
        zero_store_oracle_sha256=sha(ROOT/'misc/das/dxr-optimize-zero-store-check.py'),
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
    print('%d optimizer functions; %d rewrite families; %d byte-identical GCC objects'%
          (len(nf),len(REWRITES),len(results)))


if __name__=='__main__':main()
