#!/usr/bin/env python3
"""Bind resident veneer-reference repair and unchanged host qualification."""
import argparse
import itertools
import json
import os
from pathlib import Path
import runpy
import struct
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-DLINK-PURE-REBASE-20261205-V157.json'
T=runpy.run_path(str(ROOT/'tools/test-dlink-uuo-references-v158.py'))
sha,require=T['sha'],T['require']
NATIVE='DAIMOS/userland/toolchain/dlink.c'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','work','previous-work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    root,w,prev=(x.resolve() for x in (a.git_root,a.work,a.previous_work))
    prefix=w/'prefix-v158'
    tools=prefix/'bin'
    parent=json.loads(PARENT.read_text())
    sources=dict(parent['source_sha256'])
    for k,h in sources.items():
        if k!=NATIVE:
            require(sha(root/k)==h,'unrelated source drift '+k)
    require(sha(w/'dlink-native-before-v158.c')==sources[NATIVE],'parent source drift')
    sources[NATIVE]=sha(root/NATIVE)
    require(sources[NATIVE]=='14cc09add5402ce46838d1d18da67dbbe2256356558fb932f6f127d15259aa22',
            'unreviewed resident candidate')
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    gcc=tools/'pdp10-dec-none-gcc'
    selected={k:sha(Path(subprocess.check_output([gcc,'-print-prog-name='+k],
             env=env,text=True).strip())) for k in ('cc1','as','dlink')}
    require(selected==parent['driver_selection'],'host driver drift')
    require(sha(tools/'das2')==parent['das2_sha256'],'phase2 drift')
    for k,h in parent['archives'].items():
        require(sha(prefix/'lib/gcc-lib/pdp10-dec-none/3.2'/k)==h,'archive drift '+k)
    path=w/'focused-v158/results-v158.json'
    r=json.loads(path.read_text())
    script='test-dlink-uuo-references-v158.py'
    require(r['parent_sha256']==sha(PARENT) and r['tool_sha256']==sha(ROOT/'tools'/script) and
            r['source_sha256']==sources[NATIVE] and
            r['old_source_sha256']==parent['source_sha256'][NATIVE] and
            r['host_source_sha256']==sources['DAIMOS/tools/host/dlink.c'],'report identity')
    for k,h in r['tools_sha256'].items():
        require(sha(tools/k)==h,'tool drift '+k)
    harness='dlink-uuo-references-native-v158'
    require(r['harness_sha256']==sha(ROOT/'misc/tools'/(harness+'.c')) and
            r['fixture_sha256']==sha(path.parent/'dlink-uuo-references-fixture-v158.h'),
            'fixture drift')
    jobs=[j for j in itertools.product(T['FORMS'],('none','object','archive'),(0,0o20),(False,True))
          if j[0]!='defined' or j[1]=='none']
    require(len(jobs)==len(r['cases'])==124,'host domain')
    resident=[]
    for c,j in zip(r['cases'],jobs):
        form,provider,base,relax=j
        require((c['form'],c['provider_kind'],c['base'],c['relax'])==j,'case identity')
        want=T['expected'](*j)
        require(c['expected']==want and c['old_expected']==T['expected'](*j,old=True),
                'oracle drift')
        root_words,lib=T['fixtures'](form,provider)
        d=path.parent/('%s-%s-%o-%d'%j)
        require(T['read'](d/'root.dobj')==root_words and c['root']==root_words,'root drift')
        if provider!='none':
            require(T['read'](d/('lib.darc' if provider=='archive' else 'lib.dobj'))==lib,
                    'provider drift')
        out=d/'host.dxr'
        require(out.exists()==bool(want) and
                (not want or T['read'](out)==want and sha(out)==c['host_sha256']),'host image drift')
        if base or form in ('direct','address','mixed'):
            resident.append(c)
    require(len(resident)==r['resident_cases']==80 and
            sum(c['expected']!=c['old_expected'] for c in resident)==r['old_failures_per_mode']==13,
            'resident domain')
    require((path.parent/'dlink-uuo-references-fixture-v158.h').read_text()==T['native_header'](resident),
            'resident fixture oracle drift')

    def check_builds(report,directory,harness,rows):
        require(len(rows)==4 and
                {(x['version'],x['mode']) for x in rows}==set(itertools.product(('old','new'),('opt','noopt'))),
                'build matrix')
        for row in rows:
            d=directory/('resident-'+row['version']) if (directory/('resident-'+row['version'])).exists() else directory/row['version']
            mode=row['mode']
            require(row['passed'] and row['assembly_sha256']==[sha(d/(mode+'-'+k+'.s'))
                     for k in ('dobj','stdlib',harness)] and
                    row['log_sha256']==sha(d/(mode+'-run.log')),'resident build artifacts')
    check_builds(r,path.parent,harness,r['rows'])
    pure_path=w/'pure-v158/results-v157.json'
    pure=json.loads(pure_path.read_text())
    prior_pure=prev/'focused-r2-v157/results-v157.json'
    require(sha(prior_pure)==parent['replays']['test-dlink-pure-relocation-v157.py'] and
            pure['rows']==json.loads(prior_pure.read_text())['rows'] and
            pure['native_source_sha256']==sources[NATIVE] and pure['link_sha256']==selected['dlink'] and
            pure['tool_sha256']==sha(ROOT/'tools/test-dlink-pure-relocation-v157.py'),
            'PURE replay identity')
    check_builds(pure,pure_path.parent,'dlink-pure-relocation-native-v157',pure['resident']['rows'])
    word_path=w/'native-word36-v158/results-v154.json'
    word=json.loads(word_path.read_text())
    require(word['source_sha256']==sources[NATIVE] and
            word['tool_sha256']==sha(ROOT/'tools/test-dlink-word36-absolute-native-v154.py') and
            word['dobj_source_sha256']==sources['DAIMOS/userland/toolchain/dobj.c'],
            'WORD36 replay identity')
    for k,h in word['tools_sha256'].items():
        require(sha(tools/k)==h,'WORD36 tool drift '+k)
    for k,h in word['runtime_sources_sha256'].items():
        require(sha(root/'DAIMOS/userland/libc'/k)==h,'runtime drift '+k)
    check_builds(word,word_path.parent,'dlink-word36-absolute-native-v154',word['rows'])
    native=w/'native-v158/userland/dlink.dxr'
    require(sha(native)==sha(w/'native-repeat-v158/userland/dlink.dxr'),'native rebuild drift')
    subprocess.run([tools/'dxrcheck','-q',native],check=True)
    _,size,text=struct.unpack('<QQQ',native.read_bytes()[:24])
    image=dict(text=text>>18,image=size>>18,bss=size&0o77777,sha256=sha(native))
    require((image['image'],image['bss'])==(6886,2803),'resident size drift')
    sources['pdp10-testkit/misc/tools/'+harness+'.c']=r['harness_sha256']
    report=dict(parent)
    report.update(schema='gcc-pdp6-dlink-uuo-g3c3c2b1-v158',parent_sha256=sha(PARENT),
        tool_sha256=sha(Path(__file__)),source_sha256=sources,driver_selection=selected,
        previous_replays=parent['replays'],
        replays=dict(parent['replays'],**{script:sha(path),
                'test-dlink-pure-relocation-v157.py':sha(pure_path),
                'test-dlink-word36-absolute-native-v154.py':sha(word_path)}),
        native_linker_images=dict(old=parent['native_linker_images']['new'],new=image),
        native_build_log_sha256=sha(w/'native-v158.log'),
        inherited_host_qualification=True,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True)
        f.write('\n')
    print('G3c3c2b1: 124 host cells, 320 resident candidate cells, PURE/WORD36 replays PASS')


if __name__=='__main__':
    main()
