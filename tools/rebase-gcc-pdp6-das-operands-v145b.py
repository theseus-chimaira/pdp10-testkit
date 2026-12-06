#!/usr/bin/env python3
"""Bind G3b2 operand repair to v144 and the actual compiler/object replay."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
REG=ROOT/'tests/semantic/regression'
PARENT=M/'PDP6-GCC-DAS-ENCODING-REBASE-20261205-V144.json'
G3A=runpy.run_path(str(ROOT/'tools/inventory-gcc-pdp6-das-optimizer-v143.py'))
NATIVE=runpy.run_path(str(ROOT/'misc/das/check-das-native-chain.py'))
ENC=runpy.run_path(str(ROOT/'tools/test-das-base-encoding-v144.py'))
sha,require=ENC['sha'],ENC['require']

# Each changed region has an explicit parser responsibility. Restore
# only these regions before comparing the rest of the source verbatim.
REGIONS=[
    ('static int parse_index_suffix(', 'static int parse_index_suffix(', '\n#endif'),
    ('static int parse_ea(', 'static int parse_point_word(struct asmctx *,', '\n#endif'),
    ('static int byte_paren_size(', 'static int byte_paren_size(', 'static int delimited_text_len('),
    ('static int parse_line_head(', 'static int parse_line_head(', '\n#if !defined(DAS_NATIVE_PHASE2_ONLY)'),
    ('static int parse_point_word(struct asmctx *c', 'static int parse_point_word(struct asmctx *c', '/* Global addresses'),
    ('static int emit_byte_directive(', 'static int emit_byte_directive(', 'static int emit_text_directive('),
    ('static int parse_instruction_word(', 'static int parse_instruction_word(', '/* Explicit WORD36'),
]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','old-prefix','prefix','work','object-work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    root=a.git_root.resolve();w=a.work.resolve();old=a.old_prefix.resolve();new=a.prefix.resolve()
    parent=json.loads(PARENT.read_text())
    source=root/'das/das.c';backup=w/'das-before-v145.c'
    before=backup.read_text();after=source.read_text()
    require(sha(backup)==parent['source_sha256']['das/das.c'],'old DAS source drift')
    of,nf=G3A['functions'](before),G3A['functions'](after)
    require(set(of)-set(nf)=={'opt_octal_ac'} and not set(nf)-set(of) and
            all(nf[k]==of[k] for k in nf),'optimizer decision body drift')
    restored=after
    changes={}
    for o,n,end in REGIONS:
        ob=before[before.index(o):before.index(end,before.index(o))]
        nb=after[after.index(n):after.index(end,after.index(n))]
        require(ob!=nb and restored.count(nb)==1,'missing changed region '+n)
        restored=restored.replace(nb,ob,1)
        changes[o]=[hashlib.sha256(v.encode()).hexdigest() for v in (ob,nb)]
    old_scanner=G3A['body'](before,'opt_octal_ac')
    new_scanner=G3A['body'](after,'parse_octal_field')
    require(new_scanner==old_scanner.replace('opt_octal_ac(const char **pp, unsigned int *ac)',
        'parse_octal_field(const char **pp, unsigned int *ac, unsigned int limit)').replace('v > 017U','v > limit'),
        'unexpected scanner algorithm change')
    restored=restored.replace(new_scanner,old_scanner,1).replace(
        'static int parse_octal_field(const char **pp, unsigned int *ac, unsigned int limit);',
        'static int opt_octal_ac(const char **pp, unsigned int *ac);',1)
    block=before[before.index('#if !defined(DAS_NATIVE_PHASE1_ONLY)\nstatic das_word_t parse_octal_w'):
                 before.index('#if !defined(DAS_NATIVE_PHASE1_ONLY)\nstatic int is_octal_end')]
    restored=restored.replace('#if !defined(DAS_NATIVE_PHASE1_ONLY)\nstatic int is_octal_end',
        block+'#if !defined(DAS_NATIVE_PHASE1_ONLY)\nstatic int is_octal_end',1)
    require(restored==before,'unreviewed DAS source changes')
    for k,h in parent['source_sha256'].items():
        if k not in ('das/das.c','das/DAS.SIXMD'):
            require(sha(root/k)==h,'tool source drift '+k)
    er=w/'operand-replay-r2-v145b/results-v145b.json'
    tr=w/'encoding-v145b/results-v144.json'
    gr=w/'g3a-replay-v145b/results-v143.json'
    r,t,g=[json.loads(p.read_text()) for p in (er,tr,gr)]
    require(r['parent_sha256']==sha(PARENT) and r['source_sha256']==t['source_sha256']==sha(source),
            'source binding mismatch')
    require(r['tool_sha256']==sha(ROOT/'tools/test-das-operands-v145b.py') and
            t['tool_sha256']==sha(ROOT/'tools/test-das-base-encoding-v144.py') and
            g['tool_sha256']==sha(ROOT/'tools/test-das-signed-immediate-opaque-skip-v143.py'),'test drift')
    for k,h in r['oracle_sha256'].items():require(sha(ROOT/'tools'/k)==h,'oracle drift '+k)
    for k,h in r['fixtures'].items():require(sha(ROOT/'misc/das'/k)==h,'fixture drift '+k)
    require(len(r['matrices'])==5 and sum(x['words'] for x in r['matrices'])==4495 and
            len(r['positive'])==6 and len(r['negative'])==145,'operand test domain')
    require(all(not x['new'] for x in r['negative']) and sum(x['old'] for x in r['negative'])==115,
            'malformed input test domain')
    require(len(r['executions'])==20 and sum(x['accepted'] for x in r['executions'])==15,
            'guest domain')
    for x in r['executions']:
        if x['accepted']:
            require(x['mismatches']==([0,2] if x['version']=='old' else []),'guest mismatch')
        else:
            require(x['version']=='old' and 'point-nested' in x['fixture'],'unexpected guest rejection')
    require(t['rows']==ENC['inventory'](before)==ENC['inventory'](after) and
            t['unrestricted_word_checks']==8226 and t['strict_candidate_checks']==2742 and
            sum(v['old'] and not v['new'] for x in t['results'] for v in x['strict'].values())==520,
            'G3b1 replay drift')
    require(len(g['results'])==10 and all(not x['mismatches'] for x in g['results'] if x['version']=='new'),
            'G3a replay drift')
    for k,h in r['tools_sha256'].items():require(sha(new/'bin'/k)==h==g['tools_sha256'][k],'guest tool drift '+k)
    require(r['das_sha256']==t['das_sha256']==g['das_sha256']==sha(new/'bin/das') and
            r['das2_sha256']==t['das2_sha256']==g['das2_sha256']==sha(new/'bin/das2'),'new assembler binding')
    require(r['old_das_sha256']==parent['selection']['new']['das_sha256']==sha(old/'bin/das') and
            r['old_das2_sha256']==parent['selection']['new']['das2_sha256']==sha(old/'bin/das2'),'old assembler binding')
    for k,h in parent['archives'].items():
        for prefix in (old,new):
            require(sha(prefix/'lib/gcc-lib/pdp10-dec-none/3.2'/k)==h,'archive drift '+k)
    env=dict(os.environ,PDP10_PREFIX=str(new));gcc=new/'bin/pdp10-dec-none-gcc'
    selected={}
    for k in ('cc1','as'):
        path=Path(subprocess.check_output([gcc,'-print-prog-name='+k],env=env,text=True).strip())
        selected[k]=sha(path)
    require(selected=={'cc1':parent['selection']['new']['cc1_sha256'],'as':r['das_sha256']},'driver selection drift')
    expected=parent['gcc_objects'];work=a.object_work.resolve();work.mkdir(exist_ok=False)
    g3a=json.loads((M/'PDP6-GCC-DAS-OPTIMIZER-INVENTORY-20261205-V143.json').read_text())
    for k,h in g3a['fixture_sha256'].items():require(sha(REG/k)==h,'C fixture drift '+k)
    def cell(x):
        d=work/('%s-%s-%d-%s'%(Path(x['fixture']).stem,x['arch'],x['bits'],x['opt']));d.mkdir()
        obj=d/'candidate.dobj'
        cmd=[gcc,'-march='+x['arch'],'-mlong-long-%dbit'%x['bits'],'-'+x['opt'],
             '-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-I'+str(ROOT/'support/include'),
             '-c',REG/x['fixture'],'-o',obj]
        with (d/'compile.log').open('w') as log:
            subprocess.run([str(x) for x in cmd],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(obj)==x['object_sha256'],'GCC object drift '+d.name)
        return x
    with ThreadPoolExecutor(max_workers=4) as pool:objects=list(pool.map(cell,expected))
    require(len(objects)==72,'object replay incomplete')
    suites={'fast':'das fast input and DXR equivalence tests passed',
            'full':'das DXR binary and native self-test passed',
            'optimizer':'DAIMOS SIXBIT filter contract passed',
            'link':'DAS DOBJ/DARC/DLINK integration passed',
            'layout':'7/7 relative layout cases, DOBJ execution and DXR phase transport PASS',
            'phase':'6/6 host phase naming and transport checks PASS'}
    suite_hash={}
    for k,marker in suites.items():
        path=w/(k+'-v145b.log');require(marker in path.read_text(),'suite incomplete '+k)
        suite_hash[k]=sha(path)
    native={}
    for name in ('das','das1','das2'):
        path=w/'native-v145b'/(name+'.dxr')
        img,bss,proc=NATIVE['image_info'](path)
        subprocess.run([str(new/'bin/dxrcheck'),'-q',str(path)],check=True,timeout=30)
        native[name]=dict(image=img,bss=bss,process=proc,sha256=sha(path))
    require([native[k]['image'] for k in ('das','das1','das2')]==[378,14893,13346] and
            [native[k]['process'] for k in ('das','das1','das2')]==[1402,16752,15007],
            'native sizes drift')
    sources=dict(parent['source_sha256'],**{'das/das.c':sha(source),'das/DAS.SIXMD':sha(root/'das/DAS.SIXMD')})
    record=dict(schema='gcc-pdp6-das-operands-g3b2a-v145b',parent_sha256=sha(PARENT),
        source_sha256=sources,tool_sha256=sha(Path(__file__)),reviewed_regions=changes,
        shared_octal_field_sha256=hashlib.sha256(new_scanner.encode()).hexdigest(),
        operand_replay_sha256=sha(er),encoding_replay_sha256=sha(tr),g3a_replay_sha256=sha(gr),
        driver_selection=selected,das2_sha256=r['das2_sha256'],archives=parent['archives'],
        optimizer_functions={k:v for k,v in parent['optimizer_functions'].items() if k!='opt_octal_ac'},
        rewrite_families=parent['rewrite_families'],gcc_objects=objects,suite_sha256=suite_hash,
        native_images=native,native_build_log_sha256=sha(w/'native-v145b.log'),
        native_build_tool_sha256={k:sha(new/'bin'/k) for k in ('kcc','dlink')},
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
    print('G3b2a source rebase PASS; 72 GCC objects unchanged; 20 archives unchanged')

if __name__=='__main__':main()
