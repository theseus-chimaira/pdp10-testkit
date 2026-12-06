#!/usr/bin/env python3
"""Bind G3c2a to actual source, previous link fixtures and GCC objects."""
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
PARENT=M/'PDP6-GCC-DLINK-LH18-REBASE-20261205-V149.json'
OLDER=M/'PDP6-GCC-DAS-MIXED-REBASE-20261205-V148C.json'
T=runpy.run_path(str(ROOT/'tools/test-das-dot-section-v150.py'))
G=runpy.run_path(str(ROOT/'tools/inventory-gcc-pdp6-das-optimizer-v143.py'))
N=runpy.run_path(str(ROOT/'misc/das/check-das-native-chain.py'))
sha,require=T['sha'],T['require']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','work','link-work','object-work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    root=a.git_root.resolve();w=a.work.resolve();prefix=w/'prefix-v150a';tools=prefix/'bin'
    parent=json.loads(PARENT.read_text());older=json.loads(OLDER.read_text())
    require(parent['parent_sha256']==sha(OLDER),'parent lineage')
    source=root/'das/das.c';backup=w/'das-before-v150.c'
    before=backup.read_text();after=source.read_text()
    require(sha(backup)==parent['source_sha256']['das/das.c'],'old DAS drift')
    # Reconcile the entire delta against the bounded reviewed changes.
    restored=after
    def revert(old,new,count=1):
        nonlocal restored
        require(restored.count(new)==count,'reviewed change count: '+new[:100])
        restored=restored.replace(new,old)
    revert('', '    int eval_section; /* Section of the undisplaced expression dot. */\n')
    import re
    restored,n=re.subn(r'^ +c->eval_section = \*sec;\n','',restored,flags=re.M)
    require(n==6,'expression section callers')
    revert('', '    c->eval_section = DAS_SEC_TEXT;\n')
    start=before.index('static int expr_reloc_section(')
    end=before.index('/* Addition and subtraction',start)
    ns=after.index('static int expr_same_reloc_base(')
    ne=after.index('/* Addition and subtraction',ns)
    revert(before[start:end],after[ns:ne])
    revert('expr_same_reloc_base(st, *a, b)','expr_same_reloc_base(*a, b)')
    revert('expr_set_local(&out, -1);','expr_set_local(&out, st->c->eval_section);')
    revert('''            if (target_sec == -1)
                target_sec = loc_sec; /* Dot, not its displaced value. */
            if (target_sec < DAS_SEC_TEXT || target_sec > DAS_SEC_BSS)''',
        '''            if (target_sec < DAS_SEC_TEXT || target_sec > DAS_SEC_BSS)''')
    revert('''        if (sec == -1)
            sec = dot < text_total(c) ? DAS_SEC_TEXT : DAS_SEC_DATA;
        if (sec < DAS_SEC_TEXT || sec > DAS_SEC_BSS)''',
        '''        if (sec < DAS_SEC_TEXT || sec > DAS_SEC_BSS)''')
    start=before.index('static int\nparse_data_word_radix(')
    end=before.index('static int\nparse_data_word(',start)
    ns=after.index('static int\nparse_data_word_radix(')
    ne=after.index('static int\nparse_data_word(',ns)
    revert(before[start:end],after[ns:ne])
    require(restored==before,'unreviewed source delta')
    of,nf=G['functions'](before),G['functions'](after)
    require(of==nf and len(nf)==47,'optimizer drift')
    require(G['body'](before,'parse_octal_field')==G['body'](after,'parse_octal_field'),'operand scanner drift')
    sources=dict(parent['source_sha256'])
    for k,h in sources.items():
        if k!='das/das.c':require(sha(root/k)==h,'unrelated source drift '+k)
    sources['das/das.c']=sha(source)
    replay=w/'dot-replay-r3-v150a/results-v150.json';r=json.loads(replay.read_text())
    require(r['parent_sha256']==sha(PARENT) and r['source_sha256']==sha(source)
            and r['tool_sha256']==sha(ROOT/'tools/test-das-dot-section-v150.py')
            and r['fixture_sha256']==sha(ROOT/'misc/das/dxr-dot-section-v150a.s'),'focused replay provenance')
    require(r['old_das_sha256']==parent['driver_selection']['as'] and
            r['das_sha256']==sha(tools/'das') and r['das2_sha256']==sha(tools/'das2') and
            r['link_sha256']==sha(tools/'dlink')==parent['driver_selection']['dlink'],'binary drift')
    require(len(r['rows'])==242 and all(x['new']['correct'] for x in r['rows'])
            and sum(not x['old']['correct'] for x in r['rows'])==186
            and sum(len(x['links']) for x in r['rows'])==1186
            and sum(len(x['relocs']) for x in r['rows'])==246,'focused object domain')
    require(len(r['negative'])==6 and all(not x['new'] for x in r['negative'])
            and len(r['direct'])==15,'focused control domain')
    require(len(r['executions'])==5 and all(x['new']['actual']==x['expected'] and
        len(x['expected'])==6 and x['old']['actual']!=x['expected'] for x in r['executions']),'guest replay')
    for k,h in r['oracle_sha256'].items():require(sha(ROOT/'tools'/k)==h,'oracle drift '+k)
    paths=[w/'mixed-v150a/results-v148c.json',w/'quoted-v150a/results-v147e.json',
           w/'mnemonic-v150a/results-v146b.json',w/'operand-v150a/results-v145b.json',
           w/'g3a-v150a/results-v143.json']
    u,q,m,t,g=[json.loads(p.read_text()) for p in paths]
    names=('test-das-mixed-literal-v148c.py','test-das-quoted-literal-v147e.py',
        'test-das-mnemonic-resolution-v146b.py','test-das-operands-v145b.py',
        'test-das-signed-immediate-opaque-skip-v143.py')
    for record,name in zip((u,q,m,t,g),names):
        require(record['tool_sha256']==sha(ROOT/'tools'/name) and
                record['das_sha256']==r['das_sha256'] and record['das2_sha256']==r['das2_sha256'],
                'previous replay binding '+name)
        if 'source_sha256' in record:require(record['source_sha256']==sha(source),'source mismatch')
        for k,h in record.get('oracle_sha256',{}).items():require(sha(ROOT/'tools'/k)==h,'oracle drift')
        for k,h in record['tools_sha256'].items():require(sha(tools/k)==h,'tool mismatch '+k)
    for record,count,words,rels in ((u,180,2520,630),(q,170,1415,315)):
        require(len(record['results'])==count and all(x['new']['correct'] for x in record['results'])
            and sum(x['words'] for x in record['matrices'])==words
            and sum(x['relocations'] for x in record['matrices'])==rels and
            len(record['executions'])==5 and all(x['actual']==record['expected'] for x in record['executions']),
            'previous quote domain')
    require(len(m['rows'])==457 and len(m['words'])==1371 and len(m['collisions'])==457
            and len(m['negatives'])==240 and all(not x['new'] for x in m['negatives'])
            and len(m['executions'])==5 and all(x['actual']==m['expected'] for x in m['executions']),
            'mnemonic domain')
    require(sum(x['words'] for x in t['matrices'])==4495 and len(t['negative'])==145
            and all(not x['new'] for x in t['negative'])
            and all(not x['mismatches'] for x in t['executions'] if x['version']=='new'),'operand domain')
    require(len(g['results'])==10 and all(not x['mismatches'] for x in g['results'] if x['version']=='new'),
            'optimizer replay')
    env=dict(os.environ,PDP10_PREFIX=str(prefix));gcc=tools/'pdp10-dec-none-gcc'
    selected={}
    for k in ('cc1','as','dlink'):
        path=Path(subprocess.check_output([gcc,'-print-prog-name='+k],env=env,text=True).strip())
        selected[k]=sha(path)
    require(selected==dict(parent['driver_selection'],**{'as':r['das_sha256']}),'driver selection')
    for k,h in parent['archives'].items():
        require(sha(prefix/'lib/gcc-lib/pdp10-dec-none/3.2'/k)==h,'archive drift '+k)
    oldlink=a.link_work.resolve()
    oldreplay=json.loads((M/'PDP6-GCC-DLINK-LH18-REPLAY-20261205-V149.json').read_text())
    require(sha(M/'PDP6-GCC-DLINK-LH18-REPLAY-20261205-V149.json')==parent['replay_sha256'],
            'previous link replay drift')
    work=a.object_work.resolve();work.mkdir(exist_ok=False)
    links=work/'link-fixtures';links.mkdir()
    def link_cell(item):
        name,row=item;src=oldlink/(name+'.s');out=links/(name+'.dobj')
        require(sha(src)==row['source_sha256'],'old link fixture drift '+name)
        require(T['run']([tools/'das','-C','-O',out,src],out.with_suffix('.log')),'link fixture assembly')
        require(sha(out)==row['object_sha256'],'link fixture object drift '+name)
        return name,sha(out)
    with ThreadPoolExecutor(max_workers=8) as pool:
        link_objects=dict(pool.map(link_cell,sorted(oldreplay['fixtures'].items())))
    require(len(link_objects)==201,'link fixture domain')
    fixtures=ROOT/'tests/semantic/regression'
    g3a=json.loads((M/'PDP6-GCC-DAS-OPTIMIZER-INVENTORY-20261205-V143.json').read_text())
    for k,h in g3a['fixture_sha256'].items():require(sha(fixtures/k)==h,'C fixture drift '+k)
    def cell(x):
        d=work/('%s-%s-%d-%s'%(Path(x['fixture']).stem,x['arch'],x['bits'],x['opt']));d.mkdir()
        obj=d/'candidate.dobj'
        cmd=[gcc,'-march='+x['arch'],'-mlong-long-%dbit'%x['bits'],'-'+x['opt'],
             '-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-I'+str(ROOT/'support/include'),
             '-c',fixtures/x['fixture'],'-o',obj]
        with (d/'compile.log').open('w') as log:
            subprocess.run(list(map(str,cmd)),cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,
                           check=True,timeout=60)
        require(sha(obj)==x['object_sha256'],'GCC object drift '+d.name)
        return x
    with ThreadPoolExecutor(max_workers=4) as pool:objects=list(pool.map(cell,parent['gcc_objects']))
    require(len(objects)==72,'GCC object domain')
    markers={'fast':'das fast input and DXR equivalence tests passed',
        'full':'das DXR binary and native self-test passed','optimizer':'DAIMOS SIXBIT filter contract passed',
        'link':'DAS DOBJ/DARC/DLINK integration passed',
        'layout':'7/7 relative layout cases, DOBJ execution and DXR phase transport PASS',
        'phase':'6/6 host phase naming and transport checks PASS',
        'word36':'PASS: 58 DOBJ3 consumer checks and exact linked words',
        'reloc-kinds':'PASS: 53 host DOBJ1 consumer checks'}
    suites={}
    for k,marker in markers.items():
        path=w/(k+'-v150a.log')
        require(marker in path.read_text(),'incomplete suite '+k);suites[k]=sha(path)
    native={}
    for name in ('das','das1','das2'):
        path=w/'native-v150a'/(name+'.dxr')
        img,bss,proc=N['image_info'](path)
        subprocess.run([tools/'dxrcheck','-q',path],check=True)
        native[name]=dict(image=img,bss=bss,process=proc,sha256=sha(path))
    require([native[k]['image'] for k in ('das','das1','das2')]==[378,15735,13799]
            and [native[k]['process'] for k in ('das','das1','das2')]==[1402,17595,15461],'native size drift')
    record=dict(schema='gcc-pdp6-das-dot-g3c2a-v150a',parent_sha256=sha(PARENT),
        tool_sha256=sha(Path(__file__)),source_sha256=sources,dot_replay_sha256=sha(replay),
        previous_replays={name:sha(path) for name,path in zip(names,paths)},
        driver_selection=selected,das2_sha256=r['das2_sha256'],archives=parent['archives'],
        gcc_objects=objects,previous_link_objects=link_objects,suite_sha256=suites,
        native_images=native,native_linker_images=parent['native_linker_images'],
        optimizer_functions=older['optimizer_functions'],rewrite_families=older['rewrite_families'],
        native_build_log_sha256=sha(w/'native-v150a.log'),
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
    print('G3c2a: 242 object cells, 1186 linked images, 201 prior link fixtures, 72 GCC objects, 20 archives PASS')


if __name__=='__main__':main()
