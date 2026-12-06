#!/usr/bin/env python3
"""Bind DARC index repair to actual linked image replays."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess
import struct
import itertools

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-DARC-FRAMING-REBASE-20261205-V162A.json'
FRAMING_PARENT=ROOT/'manifests/PDP6-GCC-DLINK-DXR-LIMITS-REBASE-20261205-V160A.json'
LIMIT_PARENT=ROOT/'manifests/PDP6-GCC-DLINK-UUO-PAIRED-REBASE-20261205-V159.json'
INVENTORY=ROOT/'manifests/PDP6-GCC-RELOCATION-INVENTORY-20261205-V161.json'
PAIR_PARENT=ROOT/'manifests/PDP6-GCC-DLINK-UUO-REFERENCES-REBASE-20261205-V158.json'
PURE_PARENT=ROOT/'manifests/PDP6-GCC-DLINK-ABSOLUTE-MAP-REBASE-20261205-V156.json'
MAP_PARENT=ROOT/'manifests/PDP6-GCC-DLINK-FOLD-ADDEND-REBASE-20261205-V155.json'
FWD=ROOT/'manifests/PDP6-GCC-DAS-FORWARD-ASSIGNMENT-REBASE-20261205-V153.json'
WORD=ROOT/'manifests/PDP6-GCC-DLINK-WORD36-ABSOLUTE-REBASE-20261205-V154.json'
L=runpy.run_path(str(ROOT/'tools/test-dlink-lh18-dxr-v149.py'))
sha,require,run,obj=(L[k] for k in ('sha','require','run','obj'))
O=L['O']
HOST='DAIMOS/tools/host/dlink.c'
NATIVE='DAIMOS/userland/toolchain/dlink.c'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','work','previous-work','replay-work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    root,w,prev=(x.resolve() for x in (a.git_root,a.work,a.previous_work))
    prefix=w/'prefix-v163'
    tools=prefix/'bin'
    link=tools/'dlink'
    parent=json.loads(PARENT.read_text())
    inventory=json.loads(INVENTORY.read_text())
    require(parent['inventory_sha256']==sha(INVENTORY),'inventory ancestry')
    old_work=w.parent/'gcc-task-g3-darc-v162.57Zi9DBY'
    sources=dict(parent['source_sha256'])
    changed={
        HOST:('host-before-v163.c','54543235858bd0a8cc2486238580d0ad81bc55f77e3cc28ff59c614180301639'),
        NATIVE:('native-before-v163.c','98e3501068aee4ffe4a2e4ae6a21bf17ed3662e56b0fcf2dee9f19e2febaccb3'),
    }
    for k,h in sources.items():
        if k not in changed:
            require(sha(root/k)==h,'unrelated source drift '+k)
    for k,(backup,reviewed) in changed.items():
        require(sha(w/backup)==sources[k] and sha(root/k)==reviewed,'source drift '+k)
        sources[k]=reviewed
    companion_tools={}
    for n in ('dlink','darc','p10fold','pdp10-objdump','p10super'):
        rebuild=w/'dlink-rebuild-v163' if n=='dlink' else old_work/(n+'-rebuild-v162a')
        require(sha(rebuild)==sha(tools/n),'host rebuild drift '+n)
        if n!='dlink':
            require(sha(tools/n)==parent['companion_tools'][n],'unchanged companion drift')
        companion_tools[n]=sha(tools/n)
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    gcc=tools/'pdp10-dec-none-gcc'
    selected={k:sha(Path(subprocess.check_output([gcc,'-print-prog-name='+k],
             env=env,text=True).strip())) for k in ('cc1','as','dlink')}
    require(selected==dict(parent['driver_selection'],dlink=sha(link)),'driver selection')
    require(sha(tools/'das2')==parent['das2_sha256'],'phase2 drift')
    for k,h in parent['archives'].items():
        require(sha(prefix/'lib/gcc-lib/pdp10-dec-none/3.2'/k)==h,'archive drift '+k)
    reports={
        'test-dlink-fold-symbol-addend-v155.py':w/'fold-v163/results-v155.json',
        'test-dlink-word36-absolute-v154.py':w/'word36-v163/results-v154.json',
        'test-dlink-lh18-dxr-v149.py':w/'lh-v163/results-v149.json'}
    records=[]
    for script,path in reports.items():
        r=json.loads(path.read_text())
        require(r['tool_sha256']==sha(ROOT/'tools'/script) and
                r['link_sha256']==sha(link),'replay identity '+script)
        for k,h in r['tools_sha256'].items():
            tool=w/'prefix-lh-v163/bin'/k if script.endswith('v149.py') else tools/k
            require(sha(tool)==h,'tool drift '+k)
        for k,h in r['oracle_sha256'].items():
            require(sha(ROOT/'tools'/k)==h,'oracle drift '+k)
        records.append(r)
    fold,word,lh=records
    map_path=w/'absmap-v163/results-v156.json'
    maps=json.loads(map_path.read_text())
    script='test-dlink-absolute-map-v156.py'
    require(maps['tool_sha256']==sha(ROOT/'tools'/script) and
            maps['parent_sha256']==sha(MAP_PARENT) and
            maps['source_sha256']==sources[HOST] and
            maps['old_link_sha256']==json.loads(MAP_PARENT.read_text())['driver_selection']['dlink'] and
            maps['link_sha256']==sha(link) and maps['das_sha256']==sha(tools/'das'),
            'absolute map source/tool identity')
    require(maps['oracle_sha256']==sha(ROOT/'tools/test-dlink-lh18-dxr-v149.py'),
            'absolute map oracle drift')
    require(len(maps['rows'])==240 and all(r['new']==r['old'] for r in maps['rows']) and
            sum('mres_sha256' in r for r in maps['rows'])==20 and
            len(maps['negative'])==17 and
            sum(r['old']['accepted'] for r in maps['negative'])==12 and
            all(not any(r['new'].values()) for r in maps['negative']),
            'absolute map domain')
    reports[script]=map_path
    pure_path=w/'pure-v163/results-v157.json'
    pure=json.loads(pure_path.read_text())
    script='test-dlink-pure-relocation-v157.py'
    T=runpy.run_path(str(ROOT/'tools'/script))
    require(pure['tool_sha256']==sha(ROOT/'tools'/script) and
            pure['parent_sha256']==sha(PURE_PARENT) and
            pure['source_sha256']==sources[HOST] and
            pure['native_source_sha256']==sources[NATIVE] and
            pure['old_link_sha256']==json.loads(PURE_PARENT.read_text())['driver_selection']['dlink'] and
            pure['link_sha256']==sha(link),'PURE source/tool identity')
    sites,targets,ops,bases,modes=(T[k] for k in ('SITES','TARGETS','OPS','BASES','MODES'))
    jobs=list(itertools.product(sites,targets,ops,bases,modes[:2]))
    jobs+=list(itertools.product((64,),targets,ops[:2],bases,modes[2:]))
    require(len(pure['rows'])==len(jobs)==1728,'PURE domain count')
    for row,task in zip(pure['rows'],jobs):
        site,target,op,base,mode=task
        require((row['site'],tuple(row['target']),row['op'],row['base'],row['mode'])==
                (site,target,op,base,mode[0]),'PURE domain drift')
        valid,old_valid,want=T['expected'](*task)
        require(row['valid']==valid and row['new']['accepted']==valid and
                row['old']['accepted']==old_valid,'PURE decision drift')
        d=pure_path.parent/('%d-%d-%d-%o-%o-%s'%(site,*target,op,base,mode[0]))
        require(T['read'](d/'root.dobj')==T['fixture'](site,target,op),'PURE object drift')
        for tag,accept in (('new',valid),('old',old_valid)):
            image=d/(tag+'.dxr')
            require(image.exists()==accept,'PURE file drift')
            if accept:
                require(T['read'](image)==want and sha(image)==row[tag]['sha256'],'PURE image drift')
    require(sum(r['valid'] for r in pure['rows'])==1608 and
            sum(r['old']['accepted']!=r['new']['accepted'] for r in pure['rows'])==20,
            'PURE domain coverage')
    resident=pure['resident']
    require(resident['source_sha256']==sources[NATIVE] and
            resident['old_source_sha256']==json.loads(PURE_PARENT.read_text())['source_sha256'][NATIVE] and
            resident['fixture_sha256']==sha(pure_path.parent/'dlink-pure-relocation-fixture-v157.h') and
            resident['harness_sha256']==sha(ROOT/'misc/tools/dlink-pure-relocation-native-v157.c'),
            'resident PURE identity')
    require(resident['positive_and_negative_per_mode']==208 and
            resident['old_failures_per_mode']==32 and len(resident['rows'])==4 and
            all(r['passed'] for r in resident['rows']),'resident PURE coverage')
    for row in resident['rows']:
        d=pure_path.parent/('resident-'+row['version'])
        mode=row['mode']
        require(row['assembly_sha256']==[sha(d/(mode+'-'+k+'.s'))
                for k in ('dobj','stdlib','dlink-pure-relocation-native-v157')] and
                row['log_sha256']==sha(d/(mode+'-run.log')),'resident artifact drift')
    reports[script]=pure_path
    native_path=w/'native-word36-v163/results-v154.json'
    n=json.loads(native_path.read_text())
    script='test-dlink-word36-absolute-native-v154.py'
    require(n['tool_sha256']==sha(ROOT/'tools'/script) and
            n['source_sha256']==sources[NATIVE] and
            n['dobj_source_sha256']==sources['DAIMOS/userland/toolchain/dobj.c'] and
            n['harness_sha256']==sha(ROOT/'misc/tools/dlink-word36-absolute-native-v154.c') and
            len(n['rows'])==4 and all(r['passed'] for r in n['rows']),'native WORD36 replay')
    for k,h in n['tools_sha256'].items():
        require(sha(tools/k)==h,'native replay tool drift '+k)
    for k,h in n['runtime_sources_sha256'].items():
        require(sha(root/'DAIMOS/userland/libc'/k)==h,'native replay runtime drift '+k)
    reports[script]=native_path
    pair_path=w/'paired-v163/results-v159.json'
    pair=json.loads(pair_path.read_text())
    script='test-dlink-uuo-paired-v159.py'
    T=runpy.run_path(str(ROOT/'tools'/script))
    require(pair['parent_sha256']==sha(PAIR_PARENT) and
            pair['source_sha256']==sources[NATIVE] and
            pair['old_source_sha256']==json.loads(PAIR_PARENT.read_text())['source_sha256'][NATIVE] and
            pair['host_source_sha256']==sources[HOST] and
            pair['tool_sha256']==sha(ROOT/'tools'/script),
            'paired source identity')
    for k,h in pair['tools_sha256'].items():
        require(sha(tools/k)==h,'paired tool drift '+k)
    table=pair['veneer_table']
    require(len(table)==29,'veneer table size')
    for k in ('DAIMOS/userland/libc/syscall.s',
              'DAIMOS/system/kernel/proc/syscall_dispatch_pdp6.s'):
        sources[k]=sha(root/k)
    jobs=[(name,op,ix,'single',provider,base)
          for name,(op,ix) in sorted(table.items())
          for provider,base in itertools.product(('none','object','archive'),(0,0o20))]
    jobs += [('dsys_exit',0o40,1,order,provider,base)
             for order,provider,base in itertools.product(
               ('rh-first','lh-first','unordered-rh','unordered-lh',
                'dobj3-rh-first','dobj3-lh-first',
                'created-dobj3-rh-first','created-dobj3-lh-first'),
               ('none','object','archive'),(0,0o20))]
    require(len(jobs)==222 and len(pair['cases'])==224,'paired domain count')
    for i,(c,j) in enumerate(zip(pair['cases'],jobs)):
        name,op,ix,order,provider,base=j
        require((c['name'],c['order'],c['provider_kind'],c['base'])==
                (name,order,provider,base),'paired domain drift')
        root_words,lib,want,oldhost,oldnative=T['make_case'](*j)
        require(c['root']==root_words and c['provider']==lib and c['expected']==want and
                c['old_host_expected']==oldhost and c['old_expected']==oldnative,
                'paired oracle drift')
        d=pair_path.parent/('case-%03d'%i)
        require(T['read'](d/'root.dobj')==root_words,'paired root drift')
        if provider!='none':
            require(T['read'](d/('lib.darc' if provider=='archive' else 'lib.dobj'))==lib,
                    'paired provider drift')
        for tag,expected in (('new',want),('old',oldhost)):
            out=d/(tag+'.dxr')
            require(out.exists()==bool(expected) and
                    (not expected or T['read'](out)==expected and sha(out)==c[tag+'_sha256']),
                    'paired image drift')
    table_cases=pair['cases'][-2:]
    for c,base in zip(table_cases,(0,0o20)):
        d=pair_path.parent/('table-%o'%base)
        require(c['order']=='table' and c['base']==base and
                T['read'](d/'root.dobj')==c['root'],'table fixture drift')
        for tag in ('new','old'):
            out=d/(tag+'.dxr')
            require(T['read'](out)==c['expected'] and sha(out)==c[tag+'_sha256'],'table image drift')
    paired=[c for c in pair['cases'] if c['order'] not in ('single','table')]
    groups={'opt':table_cases+paired,'noopt':table_cases+[c for c in paired if
        (c['base']!=0 and c['provider_kind']=='archive') or
        (c['order']=='rh-first' and c['base']==0 and c['provider_kind'] in ('none','object'))]}
    require(pair['resident_cases']=={k:len(v) for k,v in groups.items()}=={'opt':50,'noopt':12} and
            pair['old_failures_per_mode']=={k:sum(c['expected']!=c['old_expected'] for c in v)
                                           for k,v in groups.items()}=={'opt':40,'noopt':9},
            'resident paired coverage')
    for mode,cells in groups.items():
        h=pair_path.parent/('fixture-'+mode)/'dlink-uuo-paired-fixture-v159.h'
        require(h.read_text()==T['native_header'](cells) and
                sha(h)==pair['fixture_sha256'][mode],'paired fixture identity')
    harness='dlink-uuo-paired-native-v159'
    require(pair['harness_sha256']==sha(ROOT/'misc/tools'/(harness+'.c')) and
            len(pair['rows'])==4 and all(r['passed'] for r in pair['rows']),'paired build matrix')
    for row in pair['rows']:
        d=pair_path.parent/('resident-'+row['version'])
        mode=row['mode']
        require(row['assembly_sha256']==[sha(d/(mode+'-'+k+'.s'))
                for k in ('dobj','stdlib',harness)] and
                row['log_sha256']==sha(d/(mode+'-run.log')),'paired resident artifacts')
    sources['pdp10-testkit/misc/tools/'+harness+'.c']=pair['harness_sha256']
    reports[script]=pair_path
    limits_path=w/'limits-v163/results-v160.json'
    limits=json.loads(limits_path.read_text())
    script='test-dlink-dxr-limits-v160.py'
    T=runpy.run_path(str(ROOT/'tools'/script))
    require(limits['parent_sha256']==sha(LIMIT_PARENT) and
            limits['tool_sha256']==sha(ROOT/'tools'/script) and
            limits['host_source_sha256']==sources[HOST] and
            limits['native_source_sha256']==sources[NATIVE] and
            limits['old_native_sha256']==json.loads(LIMIT_PARENT.read_text())['source_sha256'][NATIVE] and
            limits['old_link_sha256']==json.loads(LIMIT_PARENT.read_text())['driver_selection']['dlink'] and
            limits['link_sha256']==sha(link),'DXR limits identities')
    jobs=list(itertools.product(T['SHAPES'],T['MODES']))
    require(len(jobs)==len(limits['rows'])==120,'DXR limits domain')
    for row,(shape,mode) in zip(limits['rows'],jobs):
        name,t,d,b,base=shape
        m,flags,mutable=mode
        require((row['shape'],row['text'],row['data'],row['bss'],row['base'],row['mode'])==
                (name,t,d,b,base,m),'DXR limits cell identity')
        folder=limits_path.parent/name
        rootfile=folder/'root.dobj'
        require(sha(rootfile)==row['object_sha256'] and
                T['read'](rootfile)==T['object_words'](1,[T['HALT']]*t,[0]*d,b,[],[]),
                'DXR limits object identity')
        for tag in ('old','new'):
            accept=bool(0<t+d and t+d+b<T['SPACE'] and (not mutable or t+d<=T['MAX']))
            if tag=='new':
                accept=bool(0<t+d and b<=T['BSS'] and base+t+d+b<=T['SPACE']
                            and (not mutable or t+d<=T['MAX']))
            out=folder/(tag+'-'+m+'.dxr')
            mp=folder/(tag+'-'+m+'.map')
            require(row[tag]['accepted']==accept and out.exists()==mp.exists()==accept,
                    'DXR limits decision')
            if accept:
                require(T['read'](out)==T['dxr'](t,d,b,flags,mutable) and
                        sha(out)==row[tag]['sha256'],'DXR limits image identity')
                if tag=='new':
                    subprocess.run([tools/'dxrcheck','-q',out],check=True)
    require(sum(r['old']['accepted']!=r['new']['accepted'] for r in limits['rows'])==30,
            'DXR limits old failures')
    require(len(limits['xip'])==33 and sum(r['new']['accepted'] for r in limits['xip'])==4,
            'XIP domain')
    for row in limits['xip']:
        folder=limits_path.parent/('xip-'+row['name'])
        require(sha(folder/'root.dobj')==row['object_sha256'],'XIP object drift')
        expected=row['name'] in ('one','two','below','at') and row['pure'] and not(
                    row['rt'] or row['mutable'] or row['package'])
        for tag in ('old','new'):
            suffix='%s-%d%d%d%d'%(tag,row['pure'],row['rt'],row['mutable'],row['package'])
            out=folder/(suffix+'.xip')
            require(row[tag]['accepted']==expected and out.exists()==expected and
                    (folder/(suffix+'.map')).exists()==expected and
                    not (folder/(suffix+'.dobj')).exists(),'XIP decision drift')
            if expected:
                require(sha(out)==row[tag]['sha256'] and
                        len(T['read'](out))==0o4000,'XIP image drift')
        require(row['old']==row['new'],'XIP behavior drift')
    harness='dlink-dxr-limits-native-v160'
    require(limits['harness_sha256']==sha(ROOT/'misc/tools'/(harness+'.c')) and
            limits['fixture_sha256']==sha(limits_path.parent/'dlink-dxr-limits-fixture-v160.h'),
            'native limits fixture identity')
    require(len(limits['builds'])==4 and
            {(r['version'],r['mode']) for r in limits['builds']}==
             set(itertools.product(('old','new'),('opt','noopt'))),'native limits build domain')
    for row in limits['builds']:
        d=limits_path.parent/('resident-'+row['version'])
        mode=row['mode']
        require(row['passed'] and row['assembly_sha256']==[sha(d/(mode+'-'+k+'.s'))
                     for k in ('dobj','stdlib',harness)] and
                row['log_sha256']==sha(d/(mode+'-run.log')),'native limits artifacts')
    sources['pdp10-testkit/misc/tools/'+harness+'.c']=limits['harness_sha256']
    for k in ('DAIMOS/system/kernel/proc/exec.h','DAIMOS/system/kernel/proc/exec_load.s',
              'das/dxrcheck.c','das/dxrconvert.c'):
        sources[k]=sha(root/k)
    require('0300000' in (root/'DAIMOS/system/kernel/proc/exec.h').read_text() and
            'EXEC_DXR_MAX_IMAGE_WORDS,0300000' in
            (root/'DAIMOS/system/kernel/proc/exec_load.s').read_text(),'loader extent identity')
    reports[script]=limits_path
    archive_path=w/'framing-v163/results-v162.json'
    archive=json.loads(archive_path.read_text())
    script='test-darc-framing-v162.py'
    T=runpy.run_path(str(ROOT/'tools'/script))
    require(archive['parent_sha256']==sha(FRAMING_PARENT) and
            archive['tool_sha256']==sha(ROOT/'tools'/script) and
            archive['source_sha256']=={k:sources[k] for k in ('DAIMOS/tools/host/dobj.c','DAIMOS/tools/host/dobj.h','DAIMOS/userland/toolchain/dobj.c','DAIMOS/userland/toolchain/dobj.h',NATIVE,'DAIMOS/userland/toolchain/darc.c')},'DARC source identity')
    for k,h in archive['tools_sha256'].items():
        require(sha(tools/k)==h,'DARC tool drift '+k)
    require(len(archive['cases'])==36,'DARC matrix count')
    root_words,variants=T['variants']()
    jobs=[(name,lib,valid,old_valid,base)
          for name,lib,valid,old_valid in variants for base in (0,0o20)]
    for row,(name,lib,valid,old_valid,base) in zip(archive['cases'],jobs):
        want=T['T']['expected']('direct','archive',base,False)
        require((row['name'],row['base'],row['root'],row['provider'])==
                (name,base,root_words,lib) and
                row['expected']==(want if valid else []) and
                row['old_expected']==(want if old_valid else []),'DARC oracle drift')
        d=archive_path.parent/(name+'-%o'%base)
        require(T['read'](d/'root.dobj')==root_words and T['read'](d/'lib.darc')==lib,
                'DARC input drift')
        for tag,accept in (('new',valid),('old',old_valid)):
            out=d/(tag+'.dxr')
            require(out.exists()==accept and
                    (not accept or T['read'](out)==want and sha(out)==row[tag+'_sha256']),
                    'DARC output drift')
    require(sum(bool(r['expected'])!=bool(r['old_expected']) for r in archive['cases'])==22,
            'DARC old failures')
    require([r['name'] for r in archive['writer']]==
            ['length-overflow','offset-overflow','unindexed-tail'],'writer domain')
    for row in archive['writer']:
        d=archive_path.parent/row['name']
        require([sha(f) for f in sorted(d.glob('*.dobj'))]==row['inputs'],'writer inputs')
        for tag in ('old','new'):
            out=d/(tag+'.darc')
            accept=tag=='old' or row['name']=='unindexed-tail'
            require(row[tag]['accepted']==accept and out.exists()==accept and
                    (not accept or sha(out)==row[tag]['sha256']),'writer output')
        if row['name']=='unindexed-tail':
            require(row['old']==row['new'],'writer compatibility')
    harness='dlink-darc-framing-native-v162'
    require(archive['harness_sha256']==sha(ROOT/'misc/tools'/(harness+'.c')) and
            len(archive['builds'])==4,'DARC resident identity')
    for row in archive['builds']:
        d=archive_path.parent/('resident-'+row['version'])
        mode=row['mode']
        require(row['passed'] and row['cases']==(36 if row['version']=='new' else 6) and
                row['assembly_sha256']==[sha(d/(mode+'-'+k+'.s'))
                     for k in ('dobj','stdlib',harness)] and
                row['fixture_sha256']==sha(d/'dlink-darc-framing-fixture-v162.h') and
                row['log_sha256']==sha(d/(mode+'-run.log')),'DARC resident artifacts')
        for n in ('dlink.c','dobj.c','dobj.h'):
            h=sources['DAIMOS/userland/toolchain/'+n] if row['version']=='new' else sha(old_work/('native-before-v162-'+n))
            require(sha(d/n)==h,'resident source identity '+n)
    sources['pdp10-testkit/misc/tools/'+harness+'.c']=archive['harness_sha256']
    reports[script]=archive_path
    index_path=w/'focused-v163/results-v163.json'
    ix=json.loads(index_path.read_text())
    script='test-darc-index-v163.py'
    T=runpy.run_path(str(ROOT/'tools'/script))
    require(ix['parent_sha256']==sha(PARENT) and ix['tool_sha256']==sha(ROOT/'tools'/script) and
            ix['old_native_sha256']==parent['source_sha256'][NATIVE] and
            ix['sources_sha256']=={k:sources[k] for k in (HOST,NATIVE,
               'DAIMOS/tools/host/dobj.c','DAIMOS/userland/toolchain/dobj.c',
               'DAIMOS/userland/toolchain/dobj.h')},'index identity')
    for k,h in ix['tools_sha256'].items():require(sha(tools/k)==h,'index tool drift '+k)
    want=list(T['fixtures']())
    require(len(want)==len(ix['cases'])==12,'index cases')
    for i,(r,c) in enumerate(zip(ix['cases'],want)):
        require({k:r[k] for k in c}==c,'index oracle drift')
        d=index_path.parent/('host-%02d'%i)
        require(T['read'](d/'root.dobj')==c['root'] and T['read'](d/'lib.darc')==c['provider'],'index inputs')
        for tag,key in (('new','expected'),('old','old_expected')):
            out=d/(tag+'.dxr')
            require(out.exists()==bool(c[key]) and (not c[key] or
                 T['read'](out)==c[key] and sha(out)==r[tag+'_sha256']),'index output drift')
    hist=ROOT/'manifests/PDP6-GCC-DLINK-UUO-REFERENCES-REPLAY-20261205-V158.json'
    require(ix['historical_sha256']==sha(hist),'historical index replay drift')
    historic=[c for c in json.loads(hist.read_text())['cases'] if c['base'] or c['form'] in ('direct','address','mixed')]
    groups={'old-index':want,'new-index':want}
    groups.update({'new-uuo-%d'%i:historic[i:i+20] for i in range(0,80,20)})
    harness='dlink-darc-index-native-v163'
    require(ix['harness_sha256']==sha(ROOT/'misc/tools'/(harness+'.c')) and
        {(r['group'],r['mode']) for r in ix['builds']}==
        set(itertools.product(groups,('opt','noopt'))) and len(ix['builds'])==12,
        'index resident domain')
    for r in ix['builds']:
        d=index_path.parent/r['group'];mode=r['mode'];cells=groups[r['group']]
        h=d/'dlink-darc-index-fixture-v163.h'
        require(h.read_text()==T['U']['native_header'](cells) and sha(h)==r['fixture_sha256'],
                'index fixture identity')
        require(sha(d/'dlink.c')==(parent['source_sha256'][NATIVE] if r['group']=='old-index' else sources[NATIVE]),
                'index resident source')
        require(r['passed'] and r['cases']==len(cells)*2 and
            r['assembly_sha256']==[sha(d/(mode+'-'+k+'.s')) for k in ('dobj','stdlib',harness)] and
            r['log_sha256']==sha(d/(mode+'-run.log')),'index resident artifacts')
    sources['pdp10-testkit/misc/tools/'+harness+'.c']=ix['harness_sha256']
    reports[script]=index_path
    writer_path=w/'writer-r3-v163/results-v163.json'
    writer=json.loads(writer_path.read_text())
    script='test-darc-writer-native-v163.py'
    T=runpy.run_path(str(ROOT/'tools'/script))
    harness='darc-writer-native-v163'
    require(writer['parent_sha256']==sha(PARENT) and
        writer['tool_sha256']==sha(ROOT/'tools'/script) and
        writer['harness_sha256']==sha(ROOT/'misc/tools'/(harness+'.c')) and
        writer['source_sha256']==sources['DAIMOS/userland/toolchain/darc.c'] and
        writer['dobj_sha256']==sources['DAIMOS/userland/toolchain/dobj.c'] and
        writer['large_cases']==[list(c) for c in T['LARGE']],'writer identity')
    for k,h in writer['tools_sha256'].items():require(sha(tools/k)==h,'writer tool drift')
    require(len(writer['rows'])==4 and {(r['version'],r['mode']) for r in writer['rows']}==
        set(itertools.product(('old','new'),('opt','noopt'))),'writer domain')
    for r in writer['rows']:
        d=writer_path.parent/r['version'];mode=r['mode'];h=d/'darc-writer-fixture-v163.h'
        require(h.read_text()==T['fixture']() and sha(h)==r['fixture_sha256'],'writer fixture')
        require(r['source_sha256']==sha(d/'darc.c') and r['source_sha256']==(
                sha(old_work/'native-before-v162-darc.c') if r['version']=='old' else writer['source_sha256']),
                'writer resident source')
        require(r['passed'] and (r['small'],r['preflight'])==(8,12) and
            r['assembly_sha256']==[sha(d/(mode+'-'+k+'.s')) for k in ('dobj',harness)] and
            r['log_sha256']==sha(d/(mode+'-run.log')),'writer artifacts')
    sources['pdp10-testkit/misc/tools/'+harness+'.c']=writer['harness_sha256']
    reports[script]=writer_path
    rebuilt_path=old_work/'archive-rebuild-v162a/results-v162a.json'
    rebuilt=json.loads(rebuilt_path.read_text())
    require(rebuilt==parent['archive_rebuild'] and set(rebuilt)==set(parent['archives']),'rebuilt archive domain')
    for i,(k,h) in enumerate(sorted(parent['archives'].items())):
        d=rebuilt_path.parent/('%02d'%i)
        require(sha(d/'new.darc')==h==rebuilt[k]['sha256'] and
                [sha(f) for f in sorted(d.glob('*.dobj'))]==rebuilt[k]['member_sha256'],
                'rebuilt archive drift '+k)
    require(sum(r['members'] for r in rebuilt.values())==263,'rebuilt member count')
    # Freshly replay the v158 host reference matrix. The old resident
    # reference harness is not represented as a new candidate replay.
    old_report=ROOT/'manifests/PDP6-GCC-DLINK-UUO-REFERENCES-REPLAY-20261205-V158.json'
    prior=json.loads(old_report.read_text())
    require(sha(old_report)==json.loads(PAIR_PARENT.read_text())['replays']['test-dlink-uuo-references-v158.py'],
            'prior UUO reference ledger drift')
    require(fold['parent_sha256']==sha(WORD) and
            fold['old_link_sha256']==json.loads(WORD.read_text())['driver_selection']['dlink'] and
            fold['source_sha256']==sources[HOST],'fold source identity')
    require(len(fold['rows'])==336 and
            all(r['new']['correct'] for r in fold['rows']) and
            sum(not r['old']['correct'] for r in fold['rows'])==160 and
            sum('mres_sha256' in r for r in fold['rows'])==56 and
            len(fold['negatives'])==2 and len(fold['executions'])==2 and
            all(r['new']['actual']==r['expected'] and r['old']['actual']!=r['expected']
                for r in fold['executions']),'fold domain')
    for k,h in fold['fixture_sha256'].items():
        require(sha(ROOT/'misc/das'/k)==h,'guest fixture drift')
    for r in (word,lh):
        require(r['host_source_sha256']==sources[HOST] and
                r['native_source_sha256']==sources['DAIMOS/userland/toolchain/dlink.c'],
                'replay source mismatch')
    require(len(word['rows'])==224 and len(word['packages'])==14 and
            all(r['new']['correct'] for r in word['rows']+word['packages']) and
            all(r['actual']==r['expected'] for r in word['executions']),'WORD36 replay')
    require(len(lh['records'])==378 and sum(not r['expected_accepted'] for r in lh['records'])==72 and
            all(r['new']['accepted']==r['expected_accepted'] and
                (not r['expected_accepted'] or r['new']['sha256']==r['oracle_sha256']==r['old']['sha256'])
                for r in lh['records']) and lh['guest']['actual']==lh['guest']['expected'],
            'LH18 replay')

    work = a.replay_work.resolve()
    work.mkdir(exist_ok=False)
    reference=work/'veneer-reference-replay';reference.mkdir()
    prior_tool=runpy.run_path(str(ROOT/'tools/test-dlink-uuo-references-v158.py'))
    ref_records=[]
    for i,c in enumerate(prior['cases']):
        d=reference/('%03d'%i);d.mkdir()
        want=prior_tool['expected'](c['form'],c['provider_kind'],c['base'],c['relax'])
        require(want==c['expected'],'prior reference oracle')
        inputs=[d/'root.dobj'];prior_tool['write'](inputs[0],c['root'])
        if c['has_provider']:
            inputs.append(d/('lib.darc' if c['provider_kind']=='archive' else 'lib.dobj'))
            prior_tool['write'](inputs[-1],c['provider'])
        out=d/'guest.dxr'
        ok=run([link,'-b','%o'%c['base'],*(['--daimos-uuo-relax'] if c['relax'] else []),
                '-o',out,*inputs],d/'link.log')
        require(ok==bool(want) and out.exists()==ok and
                (not ok or prior_tool['read'](out)==want and sha(out)==c['host_sha256']),
                'previous veneer reference drift')
        ref_records.append(dict(case=i,sha256=sha(out) if ok else None))
    require(len(ref_records)==124,'previous veneer reference domain')
    jobs = []
    for kind,dirname,filename,script in (
        ('dot','dot-final-v153','results-v150.json','test-das-dot-section-v150.py'),
        ('forward','focused-final-v153','results-v153.json','test-das-forward-assignment-v153.py')):
        d = prev/dirname
        r = json.loads((d/filename).read_text())
        require(sha(d/filename)==json.loads(FWD.read_text())['replays'][script],'prior replay drift')
        if kind=='dot':
            require(sha(d/'pad.dobj')==r['pad_sha256'],'padding drift')
        else:
            require(obj(d/'provider.dobj')['symbols']==[('external',1,0,0o4000)],'provider drift')
        for row in r['rows']:
            if not row.get('links'):
                continue
            path = d/(row['name']+'-'+row['mode'])
            source = path/'new.dobj'
            require(sha(source)==row['new']['sha256'],'prior object drift')
            for cell in row['links']:
                if kind=='dot':
                    inputs=[d/'pad.dobj',source] if cell['reverse'] else [source,d/'pad.dobj']
                else:
                    inputs=[source]+([d/'provider.dobj'] if any(s[1]==2 for s in obj(source)['symbols']) else [])
                jobs.append((kind,row['name'],row['mode'],cell['base'],inputs,cell['sha256']))
    require(len(jobs)==1398,'prior link count')
    def replay(item):
        i,(kind,name,mode,base,inputs,h)=item
        out=work/('%04d.dxr'%i)
        objects=[obj(x) for x in inputs]
        oracle,_,_=L['expected'](objects,O['definitions'](objects),base)
        require(run([link,'-b','%o'%base,'-o',out,*inputs],out.with_suffix('.log')),'link replay')
        require(O['words'](out)==oracle and sha(out)==h,'image drift '+name)
        return dict(kind=kind,name=name,mode=mode,base=base,
                    input_sha256=[sha(x) for x in inputs],sha256=h)
    with ThreadPoolExecutor(max_workers=8) as pool:
        replayed=list(pool.map(replay,enumerate(jobs)))

    require(replayed==parent['previous_link_replay'],'previous linked image drift')
    fixtures=ROOT/'tests/semantic/regression'
    inv=json.loads((ROOT/'manifests/PDP6-GCC-DAS-OPTIMIZER-INVENTORY-20261205-V143.json').read_text())
    for k,h in inv['fixture_sha256'].items():
        require(sha(fixtures/k)==h,'C fixture drift')
    def compile_cell(x):
        d=work/('%s-%s-%d-%s'%(Path(x['fixture']).stem,x['arch'],x['bits'],x['opt']))
        d.mkdir()
        output=d/'candidate.dobj'
        cmd=[gcc,'-march='+x['arch'],'-mlong-long-%dbit'%x['bits'],'-'+x['opt'],
             '-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),
             '-I'+str(ROOT/'support/include'),'-c',fixtures/x['fixture'],'-o',output]
        with (d/'compile.log').open('w') as log:
            subprocess.run(list(map(str,cmd)),cwd=d,env=env,stdout=log,
                           stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(output)==x['object_sha256'],'GCC object drift '+d.name)
        return x
    with ThreadPoolExecutor(max_workers=4) as pool:
        compiled=list(pool.map(compile_cell,parent['gcc_objects']))
    require(len(compiled)==72,'GCC object count')

    markers={
        'fold-contract':'p10fold/dlink exact fold contract: PASS',
        'xip':'PASS v218: XIP eligibility rejects bad origin, permissions, calls and data',
        'local':'daimos-p10fold-local-section-v1141: PASS',
        'dobj1-reloc-kinds-v61q':'PASS: 53 host DOBJ1 consumer checks',
        'dobj2-global-address-v56h':'PASS DOBJ2:',
        'dobj3-word36-v65f':'PASS: 58 DOBJ3 consumer checks',
        'das-word36-v65g':'PASS: WORD36 exact records',
        'gcc-relocated-tools-v48':'PASS relocated assembler, linker, cc1',
        'link':'DAS DOBJ/DARC/DLINK integration passed',
        'archives-base':'40/40 archive configurations PASS (both); 20 negative links rejected',
        'archives-pdp6':'40/40 archive configurations PASS (both); 20 negative links rejected'}
    suites={}
    for k,marker in markers.items():
        path=w/(k+'-v163.log')
        require(marker in path.read_text(),'suite incomplete '+k)
        suites[k]=sha(path)
    native=w/'native-v163/userland/dlink.dxr'
    require(sha(native)==sha(w/'native-repeat-v163/userland/dlink.dxr'),'native rebuild drift')
    subprocess.run([tools/'dxrcheck','-q',native],check=True)
    _,size,text=struct.unpack('<QQQ',native.read_bytes()[:24])
    image=dict(text=text>>18,image=size>>18,bss=size&0o77777,sha256=sha(native))
    require((image['image'],image['bss'])==(7210,2803),'resident size drift')
    resident_tools={}
    for name in ('darc','objdump'):
        path=w/'native-v163/userland'/(name+'.dxr')
        require(sha(path)==sha(w/'native-repeat-v163/userland'/(name+'.dxr')),'resident rebuild drift '+name)
        subprocess.run([tools/'dxrcheck','-q',path],check=True)
        _,sz,tx=struct.unpack('<QQQ',path.read_bytes()[:24])
        resident_tools[name]=dict(image=sz>>18,bss=sz&0o77777,sha256=sha(path))
    require((resident_tools['darc']['image'],resident_tools['darc']['bss'])==(3208,557) and
            (resident_tools['objdump']['image'],resident_tools['objdump']['bss'])==(3610,45),'resident tool size')
    sources['pdp10-testkit/misc/tools/dlink-pure-relocation-native-v157.c']=resident['harness_sha256']
    sources['pdp10-testkit/misc/tools/p10fold-link-test.c']=sha(ROOT/'misc/tools/p10fold-link-test.c')
    sources['pdp10-testkit/misc/tools/p10fold-link-test.sh']=sha(ROOT/'misc/tools/p10fold-link-test.sh')
    report=dict(schema='gcc-pdp6-darc-index-g3c3d2b-v163',
        parent_sha256=sha(PARENT),inventory_sha256=sha(INVENTORY),tool_sha256=sha(Path(__file__)),source_sha256=sources,
        companion_tools=companion_tools,resident_tools=resident_tools,archive_rebuild=rebuilt,
        driver_selection=selected,das2_sha256=parent['das2_sha256'],
        archives=parent['archives'],gcc_objects=compiled,
        previous_link_objects=parent['previous_link_objects'],
        previous_link_replay=replayed,previous_veneer_reference_replay=ref_records,
        previous_replays=parent['replays'],
        replays={script:sha(path) for script,path in reports.items()},
        suite_sha256=suites,native_images=parent['native_images'],
        native_linker_images=dict(old=parent['native_linker_images']['new'],new=image),
        native_build_log_sha256=sha(w/'native-v163.log'),
        optimizer_functions=parent['optimizer_functions'],rewrite_families=parent['rewrite_families'],
        native_size_optimization_deferred=True,native_guest_qualified=False,
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True)
        f.write('\n')
    print('G3c3d2b: 12 host, 48 resident index, 320 prior resident UUO, 40 resident writer cases; 1398 images, 72 GCC objects, 20 archive hashes PASS')


if __name__=='__main__':
    main()
