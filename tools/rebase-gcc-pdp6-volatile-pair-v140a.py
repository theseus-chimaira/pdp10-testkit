#!/usr/bin/env python3
"""Bind the v140 pair/field source repair to the finite v139 MD ledger.

This is a bounded source reconciliation, not a replay of every historical
optab, writer, or runtime test. Keep both source-unit and word-EA changes
explicit and reject unexpected source/table changes.
"""
import argparse
import copy
import difflib
import hashlib
import itertools
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
MAN = HERE.parent/'manifests'
REG = HERE.parent/'tests/semantic/regression'
BACKEND = 'gcc/config/pdp10/pdp10.c'
EXPR = 'gcc/expr.c'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_delta(before, after, anchors, required, removed):
    """All changed lines must belong to the explicitly reviewed hunks."""
    hunks = list(difflib.unified_diff(before.splitlines(), after.splitlines(),
                                    fromfile='before', tofile='after', lineterm=''))
    additions = '\n'.join(l[1:] for l in hunks if l.startswith('+') and not l.startswith('+++'))
    deletions = '\n'.join(l[1:] for l in hunks if l.startswith('-') and not l.startswith('---'))
    require(all(s in additions for s in required), 'missing required source change')
    require(all(s in deletions for s in removed), 'missing removed source')
    oldlines = before.splitlines()
    ranges = [(oldlines.index(start), oldlines.index(end)) for start,end in anchors]
    for tag,i,j,k,l in difflib.SequenceMatcher(None,oldlines,after.splitlines(),autojunk=False).get_opcodes():
        if tag != 'equal':
            require(any(a<=i<=j<=b for a,b in ranges), 'unreviewed source hunk')
    return hunks


def domain(prior, latest):
    require(prior['definitions']==latest['definitions'] and len(latest['definitions'])==567,
            'MD definition drift')
    require(prior['actual_cc1_states']==latest['actual_cc1_states'] and
            len(latest['actual_cc1_states'])==64, 'profile drift')
    require(set(prior['source_sha256'])==set(latest['source_sha256']) and
            {k for k in prior['source_sha256'] if prior['source_sha256'][k]!=latest['source_sha256'][k]}=={BACKEND},
            'unexpected MD source hash delta')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','old-build-gcc','build-gcc','old-prefix','prefix','old-source',
              'md-inventory','test-result','field-result','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    root=a.git_root/'pdp10-gcc'; backend=root/'gcc/config/pdp10'
    oldb,newb=a.old_build_gcc.resolve(),a.build_gcc.resolve()
    paths=[MAN/n for n in ('PDP6-GCC-MD-INVENTORY-20261205-V139.json',
        'PDP6-GCC-ASSIGNMENT-COMBINE-REBASE-20261205-V139.json',
        'PDP6-GCC-OPTABS-20261204-V137.json',
        'PDP6-GCC-VOLATILE-PAIR-REBASE-20261205-V140.json')]
    prior,parent,optabs,old_rebase=[json.loads(f.read_text()) for f in paths]
    latest=json.loads(a.md_inventory.read_text()); test=json.loads(a.test_result.read_text())
    fields=json.loads(a.field_result.read_text())
    require(sha(paths[0])==parent['refreshed_md_sha256'],'stale v139 MD')
    domain(prior,latest)
    for key,h in latest['source_sha256'].items():
        require(sha(root/key)==h,'stale source '+key)
    for key,h in parent['source_sha256'].items():
        if key!=BACKEND:
            require(sha(root/key)==h,'unexpected v139 source change '+key)
    optab_sources={k:sha(a.git_root/k) for k in optabs['source_sha256']}
    require({k for k,h in optabs['source_sha256'].items() if optab_sources[k]!=h}=={'pdp10-gcc/'+EXPR},
            'unexpected v137 generic source drift')
    saved_backend=a.old_source/'pdp10-before-v140.c'
    saved_expr=a.old_source/'expr-before-v140.c'
    require(sha(saved_backend)==prior['source_sha256'][BACKEND], 'old backend identity mismatch')
    require(sha(saved_expr)==optabs['source_sha256']['pdp10-gcc/'+EXPR], 'old expr identity mismatch')
    # Match the exact reviewed delta, with a second explicit hunk-domain
    # check to prevent silently incorporating other working-tree changes.
    b0,b1=saved_backend.read_text(),(root/BACKEND).read_text()
    e0,e1=saved_expr.read_text(),(root/EXPR).read_text()
    bdelta=source_delta(b0,b1, [
        ('      /* Indirect addressing.  */','\treturn pdp10_legitimate_address_p (Pmode, XEXP (x, 0), strict);'),
        ('pdp10_expand_dmove (destination, source)','/* Emit instructions to move four words.  Return nonzero on success.  */')],
        ('!TARGET_KI10up && (mode == DImode || mode == DFmode)',
         'force_reg (Pmode, XEXP (destination, 0))', 'force_reg (Pmode, XEXP (source, 0))',
         'source = force_reg (GET_MODE (source), source);',
         'destination0 = adjust_address_nv (destination, mode0, 0);',
         'destination1 = adjust_automodify_address_nv (destination, mode1,',
         'source0 = adjust_address_nv (source, mode0, 0);',
         'source1 = adjust_automodify_address_nv (source, mode1,',
         'set_mem_align (destination1, MIN (MEM_ALIGN (destination),',
         'set_mem_align (source1, MIN (MEM_ALIGN (source),'),
        ('destination0 = gen_rtx_MEM (mode0, XEXP (destination, 0));',
         'source0 = gen_rtx_MEM (mode0, XEXP (source, 0));'))
    edelta=source_delta(e0,e1,[('      /* Now build a reference to just the desired component.  */',
                              '      if (to_rtx == target)')],
        ('#if REAL_BITS_PER_UNIT == 36','HOST_WIDE_INT words = bitpos / BITS_PER_WORD;',
         'plus_constant (XEXP (target, 0), words),','words * UNITS_PER_WORD);',
         'to_rtx = validize_mem (to_rtx);'),('/* PDP-10.  */',))
    for b,m,prefix,key in ((oldb,prior,a.old_prefix,'old_cc1_sha256'),(newb,latest,a.prefix,'cc1_sha256')):
        require(sha(b/'cc1')==m['cc1_sha256']==test[key]==fields[key]==
                sha(prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'),'compiler mismatch')
        for f,k in (('insn-output.c','generated_output_sha256'),('insn-codes.h','generated_codes_sha256')):
            require(sha(b/f)==m[k],'generated table mismatch '+f)
    require(sha(oldb/'insn-emit.c')==parent['generated_emit_sha256'] and
            sha(oldb/'insn-recog.c')==parent['generated_recog_sha256'],'stale v139 generated tables')
    generated={}
    for gen,name in (('genemit','insn-emit.c'),('genrecog','insn-recog.c'),
                     ('genoutput','insn-output.c'),('gencodes','insn-codes.h'),
                     ('genpeep','insn-peep.c'),('genopinit','insn-opinit.c')):
        data=(newb/name).read_bytes()
        require((oldb/name).read_bytes()==data,'generated delta '+name)
        require(subprocess.check_output([newb/gen,'pdp10.md'],cwd=backend)==data,
                'generator replay mismatch '+name)
        generated[name]=sha(newb/name)
    require(test['test_sha256']==sha(HERE/'test-gcc-pdp6-volatile-pair-v140.py') and
            fields['test_sha256']==sha(HERE/'test-gcc-pdp6-field-offset-v140.py'),'test drift')
    for evidence in (test,fields):
        for n,h in evidence['fixture_sha256'].items():
            require(sha(REG/n)==h,'fixture drift '+n)
        for n,h in evidence['support_sha256'].items():
            require(sha(HERE.parent/'support'/n)==h,'support drift '+n)
    for prefix,key in ((a.old_prefix,'old_tools_sha256'),(a.prefix,'tools_sha256')):
        for n,h in test[key].items():
            require(sha(prefix/'bin'/n)==h,'tool drift '+n)
    require(all(test['old_tools_sha256'][n]==h for n,h in test['tools_sha256'].items()
                if n!='pdp10-dec-none-gcc'),'noncompiler tool drift')
    old=[r for r in test['results'] if r['mode']=='old']
    new=[r for r in test['results'] if r['mode']=='new']
    require(len(old)==8 and all(r['status']=='PASS' and not r['checks'] and len(r['access_controls'])==12 for r in old),
            'missing old access controls')
    require(len(new)==68 and all(r['status']=='PASS' and r['checks']==['aap','simh'] for r in new), 'incomplete pair replay')
    require(sum(len(r.get('access_controls',{}))==12 for r in new)==16 and
            sum(r.get('identical',False) for r in new)==28,'pair coverage drift')
    require(len(fields['results'])==80 and all(r['status']=='PASS' and r['checks']==['aap','simh'] for r in fields['results']) and
            sum(r['identical'] for r in fields['results'])==72,'incomplete field replay')
    require({(r['fixture'],r['bits'],r['arch'],r['opt']) for r in fields['results']}==
            set(itertools.product(fields['fixture_sha256'],(71,72),('base','pdp6'),('O0','O2'))),
            'field matrix mismatch')
    archive_root=lambda prefix: prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    archives=[{str(f.relative_to(archive_root(prefix))):sha(f) for f in archive_root(prefix).rglob('*.a')}
              for prefix in (a.old_prefix,a.prefix)]
    require(archives[0]==archives[1]==parent['archives'] and len(archives[1])==20,'archive drift')
    roots=[];static=dynamic=rows=0
    for r in latest['definitions']:
        for g in r.get('generated',[]):
            rows+=1
            if r['classification']!='candidate':continue
            fmt=g['output_format']
            if fmt in (1,2):static+=len(r['alternatives'])
            elif fmt==3:dynamic+=len(r['alternatives'])
            elif fmt==0:roots.append(r['id']+('/split' if g['role']=='split' else ''))
    require((rows,static,dynamic,len(roots))==(562,387,189,104) and
            set(roots)==set(parent['reviewed_lowering_roots']),'coverage drift')
    # Preserve the earlier resident-size observations, and independently
    # re-read the actual DOBJ headers from both retained comparison runs.
    # Counts exclude relocation/symbol records and linker overhead.
    require(old_rebase['cc1_sha256']==latest['cc1_sha256'] and
            old_rebase['test_result_sha256']==sha(a.test_result),
            'historical size ledger identity mismatch')
    size_rows=old_rebase['size_comparisons']
    require(len(size_rows)==60,'incomplete size comparison')
    sixbit=lambda text: sum((ord(c)-32) << (30-6*i) for i,c in enumerate(text))
    for r in size_rows:
        name='new-%s-%d-%s-%s'%(Path(r['fixture']).stem,r['bits'],r['arch'],r['opt'])
        for tag in ('before','after'):
            info=r[tag]
            for run in (1,2):
                f=a.old_source/('size-v140-%d'%run)/(name+'-'+tag+'.dobj')
                require(sha(f)==info['sha256'],'object identity mismatch '+f.name)
                data=f.read_bytes()[:40]
                words=[int.from_bytes(data[i:i+8],'little') for i in range(0,40,8)]
                require(len(data)==40 and all(w<1<<36 for w in words) and
                        words[0] in (sixbit('DOBJ1 '),sixbit('DOBJ1A')),'bad DOBJ header')
                text,data,bss=words[1]>>18,words[1]&0o777777,words[2]>>18
                require((text,data,bss,text+data+bss)==
                        tuple(info[k] for k in ('text','data','bss','resident_words')),
                        'resident word count mismatch '+f.name)
        require(r['delta_words']==r['after']['resident_words']-r['before']['resident_words'],
                'size delta mismatch')
    require(sum(r['delta_words']==0 for r in size_rows)==41 and
            sum(r['delta_words']==-1 for r in size_rows)==8 and
            sum(r['delta_words']>0 for r in size_rows)==11,'size summary mismatch')
    negative={}
    for name in ('missing-definition','changed-profile','changed-md-source'):
        bad=copy.deepcopy(latest)
        if name=='missing-definition':bad['definitions'].pop()
        elif name=='changed-profile':bad['actual_cc1_states'].pop(next(iter(bad['actual_cc1_states'])))
        else:bad['source_sha256']['gcc/config/pdp10/pdp10.md']='bad'
        try:domain(prior,bad)
        except ValueError as ex:negative[name]=str(ex)
        else:raise ValueError('accepted negative '+name)
    result=dict(schema='gcc-pdp6-volatile-pair-rebase-v140a',parents={p.name:sha(p) for p in paths},
        refreshed_md_sha256=sha(a.md_inventory),test_result_sha256=sha(a.test_result),
        field_result_sha256=sha(a.field_result),tool_sha256=sha(Path(__file__)),cc1_sha256=latest['cc1_sha256'],
        source_sha256=dict(latest['source_sha256'],**{EXPR:sha(root/EXPR),
            'gcc/config/pdp10/pdp10-protos.h':sha(backend/'pdp10-protos.h')}),
        old_source_sha256={BACKEND:sha(saved_backend),EXPR:sha(saved_expr)},
        backend_delta=bdelta,expr_delta=edelta,optab_source_sha256=optab_sources,
        generated=generated,generated_emit_sha256=generated['insn-emit.c'],
        generated_recog_sha256=generated['insn-recog.c'],
        generated_output_sha256=generated['insn-output.c'],generated_codes_sha256=generated['insn-codes.h'],
        unchanged_definitions=567,unchanged_generated_rows=562,static_paths=static,dynamic_paths=dynamic,
        reviewed_output_paths=static+dynamic,reviewed_lowering_roots=sorted(roots),remaining_lowering_roots=[],
        profile_states=64,archives=archives[1],size_comparisons=size_rows,negative_controls=negative,
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('567 unchanged definitions; 562 unchanged generated rows; 576 output paths; 104 lowering roots; 64 profiles; 20 identical archives; 296 guest checks')


if __name__=='__main__':main()
