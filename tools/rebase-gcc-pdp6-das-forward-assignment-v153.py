#!/usr/bin/env python3
"""Bind G3c2c2 repair to retained source and actual GCC/link fixture replay."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT/'manifests'
PARENT = M/'PDP6-GCC-DAS-DIRECT-RH18-REBASE-20261205-V152.json'
T = runpy.run_path(str(ROOT/'tools/test-dlink-lh18-dxr-v149.py'))
G = runpy.run_path(str(ROOT/'tools/inventory-gcc-pdp6-das-optimizer-v143.py'))
N = runpy.run_path(str(ROOT/'misc/das/check-das-native-chain.py'))
sha, require = T['sha'], T['require']
# Source review is intentionally bounded to this version.
REVIEWED_DAS = '2679ab2d71c740b4975e6e99213a4ffd50b671c2a1c26372209f100a764dcd5b'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','work','link-work','object-work','output'):
        p.add_argument('--'+n, type=Path, required=True)
    a = p.parse_args()
    root, w = a.git_root.resolve(), a.work.resolve()
    prefix = w/'prefix-v153'
    tools = prefix/'bin'
    parent = json.loads(PARENT.read_text())
    source, backup = root/'das/das.c', w/'das-before-v153.c'
    require(sha(backup)==parent['source_sha256']['das/das.c'], 'parent source drift')
    require(sha(source)==REVIEWED_DAS,'unreviewed candidate source')
    before, after = backup.read_text(), source.read_text()
    require(G['functions'](before)==G['functions'](after), 'optimizer drift')
    require(G['body'](before,'parse_octal_field')==G['body'](after,'parse_octal_field'),
            'operand scanner drift')
    sources = dict(parent['source_sha256'])
    for k,h in sources.items():
        if k not in ('das/das.c','das/DAS.SIXMD'):
            require(sha(root/k)==h, 'unrelated source drift '+k)
    sources['das/das.c'] = sha(source)
    sources['das/DAS.SIXMD'] = sha(root/'das/DAS.SIXMD')
    paths = [
        ('test-das-forward-assignment-v153.py','focused-final-v153/results-v153.json'),
        ('test-das-direct-rh18-v152.py','direct-final-v153/results-v152.json'),
        ('test-das-reloc-addend-v151.py','addend-final-v153/results-v151.json'),
        ('test-das-dot-section-v150.py','dot-final-v153/results-v150.json'),
        ('test-das-signed-immediate-opaque-skip-v143.py','optimizer-v153/results-v143.json'),
        ('test-das-operands-v145b.py','operand-v153/results-v145b.json'),
        ('test-das-mnemonic-resolution-v146b.py','mnemonic-v153/results-v146b.json'),
        ('test-das-quoted-literal-v147e.py','quoted-v153/results-v147e.json'),
        ('test-das-mixed-literal-v148c.py','mixed-v153/results-v148c.json')]
    records = []
    for script, path in paths:
        r = json.loads((w/path).read_text())
        require(r['tool_sha256']==sha(ROOT/'tools'/script)
                and r['das_sha256']==sha(tools/'das'), 'replay drift '+script)
        if 'das2_sha256' in r:
            require(r['das2_sha256']==sha(tools/'das2'), 'phase2 drift '+script)
        if 'source_sha256' in r:
            require(r['source_sha256']==sha(source), 'source drift '+script)
        for k,h in r.get('tools_sha256',{}).items():
            require(sha(tools/k)==h,'tool mismatch '+k)
        for k,h in r.get('oracle_sha256',{}).items():
            require(sha(ROOT/'tools'/k)==h,'oracle drift '+k)
        records.append(r)
    fwd, direct, r, dot, opt, operands, mnemonic, quote, mixed = records
    require(fwd['parent_sha256']==sha(PARENT) and
            fwd['old_das_sha256']==parent['driver_selection']['as'] and
            fwd['link_sha256']==sha(tools/'dlink'), 'forward parent drift')
    require(len(fwd['rows'])==288 and
            sum(len(x.get('links',[])) for x in fwd['rows'])==212 and
            all(x['new']['correct'] for x in fwd['rows']) and
            sum(not x['old']['correct'] for x in fwd['rows'])==174 and
            len(fwd['executions'])==5 and len(fwd['expected_guest'])==3 and
            all(x['actual']==fwd['expected_guest'] for x in fwd['executions']) and
            fwd['fixture_sha256']==sha(ROOT/'misc/das/dxr-forward-assignment-v153.s'),
            'forward domain')
    direct_parent=M/'PDP6-GCC-DAS-RELOC-REBASE-20261205-V151.json'
    require(direct['parent_sha256']==sha(direct_parent) and
            direct['old_das_sha256']==json.loads(direct_parent.read_text())['driver_selection']['as'],
            'direct parent drift')
    require(len(direct['rows'])==315 and len(direct['controls'])==9 and
            all(x['new']['correct'] for x in direct['rows']) and
            sum(not x['old']['correct'] for x in direct['rows'])==90, 'direct domain')
    old_add=json.loads((M/'PDP6-GCC-DAS-DOT-REBASE-20261205-V150A.json').read_text())
    require(r['parent_sha256']==sha(M/'PDP6-GCC-DAS-DOT-REBASE-20261205-V150A.json')
            and r['old_das_sha256']==old_add['driver_selection']['as']
            and r['link_sha256']==sha(tools/'dlink'), 'addend parent drift')
    cells=r['rows']+r['alias_rows']
    require(len(r['rows'])==348 and len(r['alias_rows'])==26
            and all(x['new']['correct'] for x in cells)
            and sum(not x['old']['correct'] for x in cells)==116,'focused domain')
    require(len(dot['rows'])==242 and all(x['new']['correct'] for x in dot['rows'])
            and sum(len(x['links']) for x in dot['rows'])==1186
            and all(x['new']['actual']==x['expected'] for x in dot['executions']),
            'dot replay')
    require(len(opt['results'])==10 and all(not x['mismatches'] for x in opt['results']
            if x['version']=='new'),'optimizer replay')
    require(sum(x['words'] for x in operands['matrices'])==4495
            and all(not x['new'] for x in operands['negative'])
            and all(not x['mismatches'] for x in operands['executions']
                    if x['version']=='new'),'operand replay')
    require(len(mnemonic['rows'])==457 and all(not x['new'] for x in mnemonic['negatives'])
            and all(x['actual']==mnemonic['expected'] for x in mnemonic['executions']),
            'mnemonic replay')
    for rec,n in ((quote,170),(mixed,180)):
        require(len(rec['results'])==n and all(x['new']['correct'] for x in rec['results'])
                and all(x['actual']==rec['expected'] for x in rec['executions']),
                'literal replay')
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    gcc=tools/'pdp10-dec-none-gcc'
    selected={}
    for k in ('cc1','as','dlink'):
        selected[k]=sha(Path(subprocess.check_output([gcc,'-print-prog-name='+k],
                                                    env=env,text=True).strip()))
    require(selected=={**parent['driver_selection'],'as':sha(tools/'das')},'driver drift')
    for k,h in parent['archives'].items():
        require(sha(prefix/'lib/gcc-lib/pdp10-dec-none/3.2'/k)==h,'archive drift '+k)
    work=a.object_work.resolve()
    work.mkdir(exist_ok=False)
    links=work/'link-fixtures'
    links.mkdir()
    prior=json.loads((M/'PDP6-GCC-DLINK-LH18-REPLAY-20261205-V149.json').read_text())
    def link_cell(item):
        name,row=item
        src=a.link_work.resolve()/(name+'.s')
        out=links/(name+'.dobj')
        require(sha(src)==row['source_sha256'],'fixture drift '+name)
        require(T['run']([tools/'das','-C','-O',out,src],out.with_suffix('.log')),
                'link fixture assembly '+name)
        require(sha(out)==parent['previous_link_objects'][name]==row['object_sha256'],
                'link fixture object drift '+name)
        return name,sha(out)
    with ThreadPoolExecutor(max_workers=8) as pool:
        link_objects=dict(pool.map(link_cell,sorted(prior['fixtures'].items())))
    require(len(link_objects)==201,'link fixture domain')
    fixtures=ROOT/'tests/semantic/regression'
    g3a=json.loads((M/'PDP6-GCC-DAS-OPTIMIZER-INVENTORY-20261205-V143.json').read_text())
    for k,h in g3a['fixture_sha256'].items():
        require(sha(fixtures/k)==h,'C fixture drift '+k)
    def cell(x):
        d=work/('%s-%s-%d-%s'%(Path(x['fixture']).stem,x['arch'],x['bits'],x['opt']))
        d.mkdir()
        obj=d/'candidate.dobj'
        cmd=[gcc,'-march='+x['arch'],'-mlong-long-%dbit'%x['bits'],'-'+x['opt'],
             '-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),
             '-I'+str(ROOT/'support/include'),'-c',fixtures/x['fixture'],'-o',obj]
        with (d/'compile.log').open('w') as log:
            subprocess.run(list(map(str,cmd)),cwd=d,env=env,stdout=log,
                           stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(obj)==x['object_sha256'],'GCC object drift '+d.name)
        return x
    with ThreadPoolExecutor(max_workers=4) as pool:
        objects=list(pool.map(cell,parent['gcc_objects']))
    require(len(objects)==72,'GCC object domain')
    suites={}
    for name, marker in (('fast','das fast input and DXR equivalence tests passed'),
                         ('full','das DXR binary and native self-test passed'),
                         ('link','DAS DOBJ/DARC/DLINK integration passed')):
        path=w/(name+'-v153.log')
        require(marker in path.read_text(),'suite incomplete '+name)
        suites[name]=sha(path)
    native={}
    for name in ('das','das1','das2'):
        path=w/'native-v153'/(name+'.dxr')
        img,bss,proc=N['image_info'](path)
        subprocess.run([tools/'dxrcheck','-q',path],check=True)
        native[name]=dict(image=img,bss=bss,process=proc,sha256=sha(path))
    report=dict(schema='gcc-pdp6-das-forward-assignment-g3c2c2-v153', parent_sha256=sha(PARENT),
        tool_sha256=sha(Path(__file__)), source_sha256=sources,
        replays={script:sha(w/path) for script,path in paths},
        driver_selection=selected,das2_sha256=sha(tools/'das2'),
        archives=parent['archives'],gcc_objects=objects,previous_link_objects=link_objects,
        suite_sha256=suites,native_images=native,
        native_linker_images=parent['native_linker_images'],
        optimizer_functions=parent['optimizer_functions'],
        rewrite_families=parent['rewrite_families'],
        native_build_log_sha256=sha(w/'native-v153.log'),
        native_size_optimization_deferred=True,
        native_guest_qualified=False,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,sort_keys=True,indent=2)
        f.write('\n')
    print('G3c2c2: 288 forward cells, 212 link images, 30 guest checks; 201 link fixtures, 72 GCC objects, 20 archive hashes PASS')


if __name__=='__main__':
    main()
