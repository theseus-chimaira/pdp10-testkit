#!/usr/bin/env python3
"""Source-bound WORD36 checkpoint and unchanged-link replay."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT/'manifests/PDP6-GCC-DAS-FORWARD-ASSIGNMENT-REBASE-20261205-V153.json'
L = runpy.run_path(str(ROOT/'tools/test-dlink-lh18-dxr-v149.py'))
sha, require, run, obj = (L[k] for k in ('sha','require','run','obj'))
O = L['O']


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','work','previous-work','replay-work','output'):
        p.add_argument('--'+n, type=Path, required=True)
    a = p.parse_args()
    root, w, prev = (x.resolve() for x in (a.git_root,a.work,a.previous_work))
    prefix = w/'prefix-v154'
    tools = prefix/'bin'
    link = tools/'dlink'
    parent = json.loads(PARENT.read_text())
    changed = {
        'DAIMOS/tools/host/dlink.c': ('dlink-host-before-v154.c',
            'c172cd2ee567c1cc70437916d10da44cb7598d713c42db18856ed56fbbc4a735'),
        'DAIMOS/userland/toolchain/dlink.c': ('dlink-native-before-v154.c',
            '9cc68fb131cd7f100b2c273ba5e647b617e20989376ffb1f0f5d64c631de28bf')}
    sources = {}
    for k,h in parent['source_sha256'].items():
        if k in changed:
            backup, reviewed = changed[k]
            require(sha(w/backup)==h and sha(root/k)==reviewed, 'linker source drift '+k)
            sources[k] = reviewed
        else:
            require(sha(root/k)==h, 'unrelated source drift '+k)
            sources[k] = h
    for k in ('userland/manual/DLINK.SIXMD','userland/Makefile',
              'userland/libc/stdlib.c','userland/libc/memcpy.s',
              'userland/libc/memset-v1.s','userland/libc/u.c','userland/libc/u.h'):
        sources['DAIMOS/'+k] = sha(root/'DAIMOS'/k)
    env = dict(os.environ,PDP10_PREFIX=str(prefix))
    gcc = tools/'pdp10-dec-none-gcc'
    selected = {k:sha(Path(subprocess.check_output([gcc,'-print-prog-name='+k],
                     env=env,text=True).strip())) for k in ('cc1','as','dlink')}
    require(selected=={**parent['driver_selection'],'dlink':sha(link)}, 'driver mismatch')
    for k,h in parent['archives'].items():
        require(sha(prefix/'lib/gcc-lib/pdp10-dec-none/3.2'/k)==h,'archive mismatch '+k)
    reports = [
        ('test-dlink-word36-absolute-v154.py',w/'focused-final-v154/results-v154.json'),
        ('test-dlink-word36-absolute-native-v154.py',w/'native-fixture-final-v154/results-v154.json'),
        ('test-dlink-lh18-dxr-v149.py',w/'lh-replay-v154/results-v149.json')]
    records = []
    for script,path in reports:
        r = json.loads(path.read_text())
        require(r['tool_sha256']==sha(ROOT/'tools'/script),'test drift '+script)
        for k,h in r['tools_sha256'].items():
            tool = w/'prefix-lh-replay-v154/bin'/k if script.endswith('v149.py') else tools/k
            require(sha(tool)==h,'tool drift '+k)
        for k,h in r.get('oracle_sha256',{}).items():
            require(sha(ROOT/'tools'/k)==h,'oracle drift '+k)
        records.append(r)
    host,native,lh = records
    require(host['parent_sha256']==native['parent_sha256']==sha(PARENT),
            'focused parent drift')
    require(host['old_link_sha256']==parent['driver_selection']['dlink'] and
            host['link_sha256']==lh['link_sha256']==sha(link),'linker drift')
    for rec in (host,lh):
        for k in ('host','native'):
            path = 'DAIMOS/tools/host/dlink.c' if k=='host' else 'DAIMOS/userland/toolchain/dlink.c'
            require(rec[k+'_source_sha256']==sources[path],'source drift')
    require(native['source_sha256']==sources['DAIMOS/userland/toolchain/dlink.c'] and
            native['old_source_sha256']==parent['source_sha256']['DAIMOS/userland/toolchain/dlink.c'],
            'resident source drift')
    require(native['harness_sha256']==sha(ROOT/'misc/tools/dlink-word36-absolute-native-v154.c')
            and native['fixture_sha256']==sha(reports[1][1].parent/'dlink-word36-absolute-fixture-v154.h')
            and native['crt_sha256']==sha(ROOT/'misc/kcc-regression/semantic-crt0.s'),
            'resident harness drift')
    for k,h in native['runtime_sources_sha256'].items():
        require(h==sources['DAIMOS/userland/libc/'+k],'resident libc drift')
    require(len(host['rows'])==224 and len(host['packages'])==14 and
            all(r['new']['correct'] for r in host['rows']+host['packages']) and
            sum(not r['old']['correct'] for r in host['rows']+host['packages'])==136 and
            len(host['negative'])==4 and len(host['executions'])==4 and
            all(r['actual']==r['expected'] for r in host['executions']) and
            host['fixture_sha256']==sha(ROOT/'misc/das/dxr-word36-absolute-v154.s'),
            'host domain')
    require(len(native['rows'])==4 and all(r['passed'] for r in native['rows']) and
            (native['positive_per_new_mode'],native['negative_per_mode'],
             native['old_failures_per_mode'])==(56,10,32),'resident domain')
    require(len(lh['records'])==378 and sum(not r['expected_accepted'] for r in lh['records'])==72 and
            all(r['new']['accepted']==r['expected_accepted'] for r in lh['records']) and
            lh['guest']['actual']==lh['guest']['expected'],'halfword domain')

    work = a.replay_work.resolve()
    work.mkdir(exist_ok=False)
    jobs = []
    for kind,dirname,filename,script in (
        ('dot','dot-final-v153','results-v150.json','test-das-dot-section-v150.py'),
        ('forward','focused-final-v153','results-v153.json','test-das-forward-assignment-v153.py')):
        d = prev/dirname
        r = json.loads((d/filename).read_text())
        require(sha(d/filename)==parent['replays'][script],'prior replay drift')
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
    suites={}
    for name,marker in (
        ('dobj3','PASS: 58 DOBJ3 consumer checks'),('das-word36','PASS: WORD36 exact records'),
        ('dobj1','PASS: 53 host DOBJ1 consumer checks'),('dobj2','PASS DOBJ2:'),
        ('link','DAS DOBJ/DARC/DLINK integration passed'),
        ('driver','PASS relocated assembler, linker, cc1'),
        ('archives-base','40/40 archive configurations PASS (both); 20 negative links rejected'),
        ('archives-pdp6','40/40 archive configurations PASS (both); 20 negative links rejected')):
        path=w/(name+'-v154.log')
        require(marker in path.read_text(),'suite incomplete '+name)
        suites[name]=sha(path)
    image=w/'native-build-v154/userland/dlink.dxr'
    subprocess.run([tools/'dxrcheck','-q',image],check=True)
    _,s,m=struct.unpack('<QQQ',image.read_bytes()[:24])
    resident=dict(text=m>>18,image=s>>18,bss=s&0o77777,sha256=sha(image))
    require((resident['image'],resident['bss'])==(6760,2803),'resident image drift')
    report=dict(schema='gcc-pdp6-dlink-word36-g3c3a-v154',parent_sha256=sha(PARENT),
                tool_sha256=sha(Path(__file__)),source_sha256=sources,driver_selection=selected,
                archives=parent['archives'],gcc_objects=compiled,
                previous_link_objects=parent['previous_link_objects'],
                previous_link_object_evidence='unchanged DAS; retained v153 hashes',
                previous_link_replay=replayed,previous_replays=parent['replays'],
                replays={script:sha(path) for script,path in reports},suite_sha256=suites,
                native_linker_images={'old':parent['native_linker_images']['new'],'new':resident},
                native_build_log_sha256=sha(w/'native-build-v154.log'),
                native_images=parent['native_images'],das2_sha256=parent['das2_sha256'],
                optimizer_functions=parent['optimizer_functions'],rewrite_families=parent['rewrite_families'],
                native_size_optimization_deferred=True,native_linker_mock_qualified=True,
                native_guest_qualified=False,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True)
        f.write('\n')
    print('G3c3a: 1398 prior images, 72 GCC objects, 20 archive hashes PASS')


if __name__=='__main__':
    main()
