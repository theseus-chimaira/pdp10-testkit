#!/usr/bin/env python3
"""Reconcile the signed constant ADJBP repair and numeric constant control.

Only the backend C implementation changes. Historical coverage is not
silently promoted to execution evidence for the new compiler.
"""
import argparse
import copy
import difflib
import hashlib
import itertools
import json
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
BACKEND='gcc/config/pdp10/pdp10.c'


def require(ok,message):
    if not ok:raise ValueError(message)


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def domain(old,new):
    require(old['definitions']==new['definitions'] and len(new['definitions'])==567,'MD definition drift')
    require(old['actual_cc1_states']==new['actual_cc1_states'] and len(new['actual_cc1_states'])==64,'profile drift')
    require(set(old['source_sha256'])==set(new['source_sha256']) and
        {k for k in old['source_sha256'] if old['source_sha256'][k]!=new['source_sha256'][k]}=={BACKEND},'source drift')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','old-prefix','rejected-prefix','prefix','old-build-gcc','build-gcc',
              'old-source','rejected-source','md-inventory','test-result','construct-result',
              'rejected-result','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();gcc=a.git_root/'pdp10-gcc';backend=gcc/'gcc/config/pdp10'
    oldb,newb=a.old_build_gcc,a.build_gcc
    paths=[ROOT/'manifests'/n for n in ('PDP6-GCC-MD-INVENTORY-20261205-V140.json',
        'PDP6-GCC-VOLATILE-PAIR-REBASE-20261205-V140A.json')]
    old,parent=[json.loads(f.read_text()) for f in paths]
    new=json.loads(a.md_inventory.read_text());test=json.loads(a.test_result.read_text())
    rejected=json.loads(a.rejected_result.read_text());construct=json.loads(a.construct_result.read_text())
    require(sha(paths[0])==parent['refreshed_md_sha256'],'stale parent')
    domain(old,new)
    for k,h in parent['source_sha256'].items():
        if k!=BACKEND:require(sha(gcc/k)==h,'unreviewed source '+k)
    for k,h in new['source_sha256'].items():require(sha(gcc/k)==h,'stale source '+k)
    require(sha(a.old_source)==old['source_sha256'][BACKEND],'old source mismatch')
    before=a.old_source.read_text();after=(gcc/BACKEND).read_text();candidate=a.rejected_source.read_text()
    # The second candidate must differ from the first only in numeric
    # constant construction, not in the signed-count arithmetic.
    start='\t      return pdp10_plus_constant_word36 (op0, (pdp10_word36) n);'
    require(candidate.count(start)==1,'missing rejected fallback')
    left,right=candidate.split(start)
    require(after.startswith(left) and after.endswith(right),'unexpected v141a source delta')
    fix=after[len(left):len(after)-len(right)]
    require('base == NULL_RTX' in fix and 'pdp10_gen_word36_constant (offset + (pdp10_word36) n)' in fix,
        'missing canonical numeric repair')
    diff=list(difflib.unified_diff(before.splitlines(),after.splitlines(),fromfile='v140',tofile='v141a',lineterm=''))
    require('long long *adjust;' in after and 'pdp10_adjbp_slots_v141 (adjust, n, byte_pos / s)' in after and
        'pdp10_adjbp_slots_v141 (&addi, bytes_per_word, 0)' in after and
        'adjust = INTVAL (adj);' not in after,'missing count-width repair')
    cc1=lambda prefix:prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc1(a.old_prefix))==old['cc1_sha256']==test['old_cc1_sha256']==rejected['old_cc1_sha256'],'old compiler drift')
    require(sha(cc1(a.prefix))==new['cc1_sha256']==test['cc1_sha256']==sha(newb/'cc1'),'new compiler drift')
    require(sha(cc1(a.rejected_prefix))==rejected['cc1_sha256']!=test['cc1_sha256'],'rejected identity')
    require(sha(oldb/'cc1')==old['cc1_sha256'],'old build identity')
    generated={}
    for gen,name in (('genemit','insn-emit.c'),('genrecog','insn-recog.c'),('genoutput','insn-output.c'),
                     ('gencodes','insn-codes.h'),('genpeep','insn-peep.c'),('genopinit','insn-opinit.c')):
        data=(newb/name).read_bytes()
        require((oldb/name).read_bytes()==data and sha(newb/name)==parent['generated'][name],'table drift '+name)
        require(subprocess.check_output([newb/gen,'pdp10.md'],cwd=backend)==data,'generator replay '+name)
        generated[name]=sha(newb/name)
    require(test['tool_sha256']==rejected['tool_sha256']==sha(HERE/'test-gcc-pdp6-adjbp-count-v141.py'),'replay script drift')
    require(construct['tool_sha256']==sha(HERE/'test-gcc-pdp6-adjbp-construct-v141a.py') and
            construct['oracle_tool_sha256']==test['tool_sha256'],'constructor script drift')
    for k,h in test['fixture_sha256'].items():require(sha(ROOT/'tests/semantic/regression'/k)==h,'fixture drift')
    for k,h in test['support_sha256'].items():require(sha(ROOT/'support'/k)==h,'support drift')
    for k,h in test['tools_sha256'].items():
        require(sha(a.prefix/'bin'/k)==h,'tool drift '+k)
        if k!='pdp10-dec-none-gcc':require(sha(a.old_prefix/'bin'/k)==h,'noncompiler tool drift '+k)
    profiles=test['profiles'];require(len(profiles)==5 and len(profiles[0]['mismatches'])==len(profiles[0]['checks'])==9,'old controls missing')
    require(sum(len(r['checks']) for r in profiles[1:])==2116 and all(not r['mismatches'] and all(v==1 for v in r['checks'].values()) for r in profiles[1:]),'folding controls failed')
    require(len(test['results'])==72 and all(r['status']=='PASS' and r['checks']==['aap','simh'] and r['identical'] for r in test['results']),'incomplete replay')
    require({(r['fixture'],r['bits'],r['arch'],r['opt']) for r in test['results']}==set(itertools.product(test['fixture_sha256'],(71,72),('base','pdp6'),('O0','O2','Os'))),'matrix mismatch')
    c=construct['profiles'];require(len(c)==5 and c[0]['checks']=={'numeric_regression':0} and c[0]['cc1_sha256']==rejected['cc1_sha256'],'rejected numeric control missing')
    require(all(r['cc1_sha256']==new['cc1_sha256'] and all(v==1 for v in r['checks'].values()) and r['emissions'] for r in c[1:]),'constructor evidence incomplete')
    arc=lambda prefix:prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    archives={str(f.relative_to(arc(a.prefix))):sha(f) for f in arc(a.prefix).rglob('*.a')}
    require(archives==parent['archives'] and len(archives)==20,'archive drift')
    require(all(sha(arc(a.old_prefix)/k)==v for k,v in archives.items()),'old archive drift')
    negative={}
    for n in ('definition','profile','source'):
        bad=copy.deepcopy(new)
        if n=='definition':bad['definitions'].pop()
        elif n=='profile':bad['actual_cc1_states'].pop(next(iter(bad['actual_cc1_states'])))
        else:bad['source_sha256']['gcc/config/pdp10/pdp10.md']='bad'
        try:domain(old,bad)
        except ValueError as ex:negative[n]=str(ex)
        else:raise ValueError('accepted negative '+n)
    result=dict(schema='gcc-pdp6-adjbp-count-rebase-v141a',parents={f.name:sha(f) for f in paths},
        cc1_sha256=new['cc1_sha256'],rejected_cc1_sha256=rejected['cc1_sha256'],
        refreshed_md_sha256=sha(a.md_inventory),test_result_sha256=sha(a.test_result),
        construct_result_sha256=sha(a.construct_result),rejected_result_sha256=sha(a.rejected_result),
        tool_sha256=sha(Path(__file__)),source_sha256=dict(parent['source_sha256'],**{BACKEND:sha(gcc/BACKEND)}),
        backend_delta=diff,rejected_source_sha256=sha(a.rejected_source),numeric_repair=fix,
        generated=generated,generated_emit_sha256=generated['insn-emit.c'],generated_recog_sha256=generated['insn-recog.c'],
        generated_output_sha256=generated['insn-output.c'],generated_codes_sha256=generated['insn-codes.h'],
        unchanged_definitions=567,unchanged_generated_rows=562,profile_states=64,
        static_paths=parent['static_paths'],dynamic_paths=parent['dynamic_paths'],reviewed_output_paths=parent['reviewed_output_paths'],
        reviewed_lowering_roots=parent['reviewed_lowering_roots'],remaining_lowering_roots=[],archives=archives,
        folding_checks=2116,constructor_checks=sum(len(r['checks']) for r in c[1:]),emission_checks=sum(len(r['emissions']) for r in c[1:]),
        guest_checks=144,negative_controls=negative,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('567 definitions; 562 generated rows; 64 profiles; 576 output paths; 104 roots; 20 archives; 144 guest checks')


if __name__=='__main__':main()
