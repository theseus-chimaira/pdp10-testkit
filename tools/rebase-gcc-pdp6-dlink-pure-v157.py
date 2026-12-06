#!/usr/bin/env python3
"""Bind PURE relocation repair to actual linked image replays."""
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
PARENT=ROOT/'manifests/PDP6-GCC-DLINK-ABSOLUTE-MAP-REBASE-20261205-V156.json'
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
    prefix=w/'prefix-v157'
    tools=prefix/'bin'
    link=tools/'dlink'
    parent=json.loads(PARENT.read_text())
    sources=dict(parent['source_sha256'])
    for k,h in sources.items():
        if k not in (HOST,NATIVE):
            require(sha(root/k)==h,'unrelated source drift '+k)
    for k,backup,reviewed in (
        (HOST,'dlink-host-before-v157.c','29aa448148ecf47268f138adc2211452cdc06b2057d8e82f2d81615b92523cfd'),
        (NATIVE,'dlink-native-before-v157.c','b1dd094cfa8c5dc216e62efc16d768266af7c4001e22c9f9da0a950a981f6410')):
        require(sha(w/backup)==sources[k] and sha(root/k)==reviewed,'source drift '+k)
        sources[k]=reviewed
    require(sha(w/'dlink-rebuild-v157')==sha(link),'host rebuild drift')
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    gcc=tools/'pdp10-dec-none-gcc'
    selected={k:sha(Path(subprocess.check_output([gcc,'-print-prog-name='+k],
             env=env,text=True).strip())) for k in ('cc1','as','dlink')}
    require(selected==dict(parent['driver_selection'],dlink=sha(link)),'driver selection')
    require(sha(tools/'das2')==parent['das2_sha256'],'phase2 drift')
    for k,h in parent['archives'].items():
        require(sha(prefix/'lib/gcc-lib/pdp10-dec-none/3.2'/k)==h,'archive drift '+k)
    reports={
        'test-dlink-fold-symbol-addend-v155.py':w/'fold-v157/results-v155.json',
        'test-dlink-word36-absolute-v154.py':w/'word36-v157/results-v154.json',
        'test-dlink-lh18-dxr-v149.py':w/'lh-v157/results-v149.json'}
    records=[]
    for script,path in reports.items():
        r=json.loads(path.read_text())
        require(r['tool_sha256']==sha(ROOT/'tools'/script) and
                r['link_sha256']==sha(link),'replay identity '+script)
        for k,h in r['tools_sha256'].items():
            tool=w/'prefix-lh-v157/bin'/k if script.endswith('v149.py') else tools/k
            require(sha(tool)==h,'tool drift '+k)
        for k,h in r['oracle_sha256'].items():
            require(sha(ROOT/'tools'/k)==h,'oracle drift '+k)
        records.append(r)
    fold,word,lh=records
    map_path=w/'absmap-v157/results-v156.json'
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
    pure_path=w/'focused-r2-v157/results-v157.json'
    pure=json.loads(pure_path.read_text())
    script='test-dlink-pure-relocation-v157.py'
    T=runpy.run_path(str(ROOT/'tools'/script))
    require(pure['tool_sha256']==sha(ROOT/'tools'/script) and
            pure['parent_sha256']==sha(PARENT) and
            pure['source_sha256']==sources[HOST] and
            pure['native_source_sha256']==sources[NATIVE] and
            pure['old_link_sha256']==parent['driver_selection']['dlink'] and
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
            resident['old_source_sha256']==parent['source_sha256'][NATIVE] and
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
    native_path=w/'native-word36-v157/results-v154.json'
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
        path=w/(k+'-v157.log')
        require(marker in path.read_text(),'suite incomplete '+k)
        suites[k]=sha(path)
    native=w/'native-v157/userland/dlink.dxr'
    require(sha(native)==sha(w/'native-repeat-v157/userland/dlink.dxr'),'native rebuild drift')
    subprocess.run([tools/'dxrcheck','-q',native],check=True)
    _,size,text=struct.unpack('<QQQ',native.read_bytes()[:24])
    image=dict(text=text>>18,image=size>>18,bss=size&0o77777,sha256=sha(native))
    require((image['image'],image['bss'])==(6788,2803),'resident size drift')
    require('1000:\t000000123456' in (w/'old-pure-v157.log').read_text(),
            'old PURE guest reproduction')
    for k in ('probe-v157.s','probe-v157.dobj','old-v157.dxr','old-pure-v157.log',
              'old-pure-v157.simh','old-pure-v157.ini'):
        suites[k]=sha(w/k)
    sources['pdp10-testkit/misc/tools/dlink-pure-relocation-native-v157.c']=resident['harness_sha256']
    sources['pdp10-testkit/misc/tools/p10fold-link-test.c']=sha(ROOT/'misc/tools/p10fold-link-test.c')
    sources['pdp10-testkit/misc/tools/p10fold-link-test.sh']=sha(ROOT/'misc/tools/p10fold-link-test.sh')
    report=dict(schema='gcc-pdp6-dlink-pure-g3c3c2a-v157',
        parent_sha256=sha(PARENT),tool_sha256=sha(Path(__file__)),source_sha256=sources,
        driver_selection=selected,das2_sha256=parent['das2_sha256'],
        archives=parent['archives'],gcc_objects=compiled,
        previous_link_objects=parent['previous_link_objects'],
        previous_link_replay=replayed,
        previous_replays=parent['replays'],
        replays={script:sha(path) for script,path in reports.items()},
        suite_sha256=suites,native_images=parent['native_images'],
        native_linker_images=dict(old=parent['native_linker_images']['new'],new=image),
        native_build_log_sha256=sha(w/'native-v157.log'),
        optimizer_functions=parent['optimizer_functions'],rewrite_families=parent['rewrite_families'],
        native_size_optimization_deferred=True,native_guest_qualified=False,
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True)
        f.write('\n')
    print('G3c3c2a: 1728 host PURE/policy cases, 416 resident candidate cases, 1398 prior images, 72 GCC objects, 20 archive hashes PASS')


if __name__=='__main__':
    main()
