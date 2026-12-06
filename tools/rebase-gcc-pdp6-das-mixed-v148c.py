#!/usr/bin/env python3
"""Bind the G3b2c2 mixed-field repair to v147e and actual GCC objects."""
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
PARENT=M/'PDP6-GCC-DAS-QUOTED-REBASE-20261205-V147E.json'
G3A=runpy.run_path(str(ROOT/'tools/inventory-gcc-pdp6-das-optimizer-v143.py'))
NATIVE=runpy.run_path(str(ROOT/'misc/das/check-das-native-chain.py'))
QUOTE=runpy.run_path(str(ROOT/'tools/test-das-quoted-literal-v147e.py'))
sha,require=QUOTE['sha'],QUOTE['require']

REGIONS=[
    ('static char *raw_text_span(', 'static char *raw_text_span(', 'struct das_word_reader'),
    ('static int das_read_line(', 'static int das_read_line(', 'static int das_s6_get('),
    ('static unsigned int literal_image_words(', 'static char *long_field_end(char *p);', 'static char *das_format_u10_digits('),
    ('static int literal_canonicalize(', 'static void literal_mark_pair(', 'static int lit_find_text('),
    ('static char *long_field_end(char *p)\n{', 'static char *lexical_comment_end(', 'static int split2('),
    ('static int parse_line_head(', 'static int parse_line_head(', '\n#if !defined(DAS_NATIVE_PHASE2_ONLY)'),
    ('static int fill_literals(', 'static int fill_literals(', '\n#endif'),
    ('static int macro_arg_scan(', 'static int macro_arg_scan(', 'static int macro_param_index('),
    ('static int iter_substitute_line(', 'static int iter_substitute_line(', 'static int macro_lookup('),
]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','old-prefix','prefix','work','object-work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    root=a.git_root.resolve();w=a.work.resolve();old=a.old_prefix.resolve();new=a.prefix.resolve()
    parent=json.loads(PARENT.read_text())
    source=root/'das/das.c';backup=w/'das-before-v148.c'
    before=backup.read_text();after=source.read_text()
    require(sha(backup)==parent['source_sha256']['das/das.c'],'old DAS drift')
    of,nf=G3A['functions'](before),G3A['functions'](after)
    require(of==nf and len(nf)==47,'optimizer body drift')
    require(all(hashlib.sha256(v.encode()).hexdigest()==parent['optimizer_functions'][k]['sha256']
                for k,v in nf.items()),'stale optimizer ledger')
    restored=after;changes={}
    for o,n,end in REGIONS:
        ob=before[before.index(o):before.index(end,before.index(o))]
        nb=after[after.index(n):after.index(end,after.index(n))]
        require(ob!=nb,'missing region '+o)
        if nb:
            require(restored.count(nb)==1,'ambiguous region '+n)
            restored=restored.replace(nb,ob,1)
        else:
            require(restored.count(end)==1,'ambiguous moved region '+o)
            restored=restored.replace(end,ob+end,1)
        changes[o]=[hashlib.sha256(v.encode()).hexdigest() for v in (ob,nb)]
    require(restored.count('das_read_line(reader, line, DAS_MAX_LINE, literal_word_operator)')==3
            and restored.count('das_read_line(&reader, line, DAS_MAX_LINE, literal_word_operator)')==1,
            'reader callers drift')
    restored=restored.replace(', DAS_MAX_LINE, literal_word_operator)', ', DAS_MAX_LINE)')
    require(restored==before,'unreviewed source delta')
    require(G3A['body'](before,'parse_octal_field')==G3A['body'](after,'parse_octal_field'),
            'operand scanner drift')
    for k,h in parent['source_sha256'].items():
        if k not in ('das/das.c','das/DAS.SIXMD'):
            require(sha(root/k)==h,'tool source drift '+k)
    paths=[w/'mixed-r2-v148c/results-v148c.json',w/'quoted-v148c/results-v147e.json',
           w/'mnemonic-v148c/results-v146b.json',
           w/'operand-v148c/results-v145b.json',w/'g3a-v148c/results-v143.json']
    u,r,m,t,g=[json.loads(p.read_text()) for p in paths]
    require(u['parent_sha256']==sha(PARENT) and
            u['source_sha256']==r['source_sha256']==m['source_sha256']==t['source_sha256']==sha(source),
            'source binding')
    for replay,name in zip((u,r,m,t,g),('test-das-mixed-literal-v148c.py','test-das-quoted-literal-v147e.py',
        'test-das-mnemonic-resolution-v146b.py','test-das-operands-v145b.py',
        'test-das-signed-immediate-opaque-skip-v143.py')):
        require(replay['tool_sha256']==sha(ROOT/'tools'/name),'test drift '+name)
        require(replay['das_sha256']==sha(new/'bin/das') and
                replay['das2_sha256']==sha(new/'bin/das2'),'new assembler binding')
        for k,h in replay.get('oracle_sha256',{}).items():require(sha(ROOT/'tools'/k)==h,'oracle drift '+k)
    require(u['old_das_sha256']==parent['driver_selection']['as']==sha(old/'bin/das') and
            u['old_das2_sha256']==parent['das2_sha256']==sha(old/'bin/das2'),'old assembler binding')
    require(u['fixture_sha256']==sha(ROOT/'misc/das/dxr-mixed-literal-v148c.s') and
            r['fixture_sha256']==sha(ROOT/'misc/das/dxr-quoted-literal-v147e.s') and
            m['fixture_sha256']==sha(ROOT/'misc/das/dxr-mnemonic-symbol-v146b.s') and
            g['fixture_sha256']==sha(ROOT/'misc/das/dxr-signed-immediate-opaque-skip-v143.s'),'fixture drift')
    for k,h in t['fixtures'].items():require(sha(ROOT/'misc/das'/k)==h,'operand fixture drift')
    require(len(u['results'])==180 and all(x['new']['correct'] for x in u['results']) and
            sum(not x['old']['correct'] for x in u['results'])==95,'mixed controls')
    require(len(u['matrices'])==15 and sum(x['words'] for x in u['matrices'])==2520 and
            sum(x['relocations'] for x in u['matrices'])==630,'mixed matrix domain')
    require(len(u['executions'])==5 and len(u['expected'])==9 and
            all(x['actual']==u['expected'] for x in u['executions']),'mixed guest domain')
    require(len(r['results'])==170 and all(x['new']['correct'] for x in r['results']) and
            sum(not x['old']['correct'] for x in r['results'])==95,'quote controls')
    require(len(r['matrices'])==15 and sum(x['words'] for x in r['matrices'])==1415 and
            sum(x['relocations'] for x in r['matrices'])==315,'quote matrix domain')
    require(len(r['executions'])==5 and len(r['expected'])==9 and
            all(x['actual']==r['expected'] for x in r['executions']),'quote guest domain')
    require(len(m['rows'])==457 and len(m['words'])==1371 and len(m['collisions'])==457 and
            len(m['negatives'])==240 and all(not x['new'] for x in m['negatives']) and
            len(m['executions'])==5 and all(x['actual']==m['expected'] for x in m['executions']),
            'mnemonic replay domain')
    require(sum(x['words'] for x in t['matrices'])==4495 and len(t['negative'])==145 and
            all(not x['new'] for x in t['negative']) and
            all(not x['mismatches'] for x in t['executions'] if x['version']=='new'),
            'operand replay domain')
    require(len(g['results'])==10 and all(not x['mismatches'] for x in g['results'] if x['version']=='new'),
            'optimizer replay domain')
    for k,h in r['tools_sha256'].items():require(sha(new/'bin'/k)==h==u['tools_sha256'][k]==t['tools_sha256'][k]==g['tools_sha256'][k],'guest tool drift '+k)
    for k,h in parent['archives'].items():
        for prefix in (old,new):
            require(sha(prefix/'lib/gcc-lib/pdp10-dec-none/3.2'/k)==h,'archive drift '+k)
    env=dict(os.environ,PDP10_PREFIX=str(new));gcc=new/'bin/pdp10-dec-none-gcc'
    selected={}
    for k in ('cc1','as'):
        path=Path(subprocess.check_output([gcc,'-print-prog-name='+k],env=env,text=True).strip())
        selected[k]=sha(path)
    require(selected=={'cc1':parent['driver_selection']['cc1'],'as':r['das_sha256']},'driver selection drift')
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
            subprocess.run([str(x) for x in cmd],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,
                           check=True,timeout=60)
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
        path=w/(k+'-v148c.log');require(marker in path.read_text(),'suite incomplete '+k)
        suite_hash[k]=sha(path)
    native={}
    for name in ('das','das1','das2'):
        path=w/'native-v148c'/(name+'.dxr')
        img,bss,proc=NATIVE['image_info'](path)
        subprocess.run([str(new/'bin/dxrcheck'),'-q',str(path)],check=True,timeout=30)
        native[name]=dict(image=img,bss=bss,process=proc,sha256=sha(path))
    require([native[k]['image'] for k in ('das','das1','das2')]==[378,15780,13864] and
            [native[k]['process'] for k in ('das','das1','das2')]==[1402,17639,15525],'native sizes drift')
    sources=dict(parent['source_sha256'],**{'das/das.c':sha(source),'das/DAS.SIXMD':sha(root/'das/DAS.SIXMD')})
    record=dict(schema='gcc-pdp6-das-mixed-g3b2c2-v148c',parent_sha256=sha(PARENT),
        source_sha256=sources,tool_sha256=sha(Path(__file__)),reviewed_regions=changes,
        mixed_replay_sha256=sha(paths[0]),quoted_replay_sha256=sha(paths[1]),mnemonic_replay_sha256=sha(paths[2]),
        operand_replay_sha256=sha(paths[3]),g3a_replay_sha256=sha(paths[4]),
        reader_selftest_sha256={k:sha(ROOT/'misc/das'/k) for k in ('das-input-selftest.c','das-native-comments-selftest.c')},
        driver_selection=selected,das2_sha256=r['das2_sha256'],archives=parent['archives'],
        optimizer_functions=parent['optimizer_functions'],rewrite_families=parent['rewrite_families'],
        gcc_objects=objects,suite_sha256=suite_hash,native_images=native,
        native_build_log_sha256=sha(w/'native-v148c.log'),
        native_build_tool_sha256={k:sha(new/'bin'/k) for k in ('kcc','dlink')},
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
    print('G3b2c2: source rebase PASS; 72 GCC objects and 20 archives unchanged')

if __name__=='__main__':main()
