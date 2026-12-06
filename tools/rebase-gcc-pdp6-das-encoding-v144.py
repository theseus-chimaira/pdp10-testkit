#!/usr/bin/env python3
"""Bind G3b1 encoder/profile replay and native image sizes to G3a."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
REG=ROOT/'tests/semantic/regression'
PARENT=M/'PDP6-GCC-DAS-OPTIMIZER-INVENTORY-20261205-V143.json'
ENC=runpy.run_path(str(ROOT/'tools/test-das-base-encoding-v144.py'))
G3A=runpy.run_path(str(ROOT/'tools/inventory-gcc-pdp6-das-optimizer-v143.py'))
NATIVE=runpy.run_path(str(ROOT/'misc/das/check-das-native-chain.py'))
sha,require=ENC['sha'],ENC['require']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','old-prefix','prefix','work','object-work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    root=a.git_root.resolve();w=a.work.resolve()
    old=a.old_prefix.resolve();new=a.prefix.resolve()
    parent=json.loads(PARENT.read_text())
    source=root/'das/das.c'
    before=(w/'das-before-v144.c').read_text();after=source.read_text()
    require(sha(w/'das-before-v144.c')==parent['source_sha256']['das/das.c'],'old DAS drift')
    # No change outside the shared encoder, its caller and two table flags.
    # G3a helper bodies stay exactly identical.
    of,nf=G3A['functions'](before),G3A['functions'](after)
    require(of==nf and len(nf)==48,'optimizer helper drift')
    require(all(hashlib.sha256(v.encode()).hexdigest()==parent['optimizer_functions'][k]['sha256']
                for k,v in nf.items()),'stale G3a helper ledger')
    start='static int parse_instruction_word('
    end='/* Explicit WORD36'
    ob=before[before.index(start):before.index(end)]
    nb=after[after.index('/* Keep the strict DAIMOS profile at the shared mnemonic encoder.'):after.index(end)]
    os2=G3A['body'](before,'pass2_stmt');ns2=G3A['body'](after,'pass2_stmt')
    restored=after.replace(nb,ob,1).replace(ns2,os2,1)
    restored=restored.replace('DAS_W(0011050241133), /* ADJBP */','DAS_W(0011050240133), /* ADJBP */',1)
    restored=restored.replace('DAS_W(0011052341105), /* ADJSP */','DAS_W(0011052340105), /* ADJSP */',1)
    require(restored==before,'unexpected source delta')
    for k,h in parent['source_sha256'].items():
        if k!='das/das.c':
            require(sha(root/k)==h,'unreviewed tool drift '+k)
    er=w/'encoding-r3-v144/results-v144.json';gr=w/'g3a-replay-v144/results-v143.json'
    r=json.loads(er.read_text());g=json.loads(gr.read_text())
    require(r['parent_sha256']==sha(PARENT) and r['source_sha256']==sha(source)
            and r['old_source_sha256']==sha(w/'das-before-v144.c'),'encoder replay source drift')
    require(r['tool_sha256']==sha(ROOT/'tools/test-das-base-encoding-v144.py'),'encoder test drift')
    require(r['rows']==ENC['inventory'](before)==ENC['inventory'](after) and len(r['rows'])==457,
            'mnemonic inventory drift')
    require(r['unrestricted_word_checks']==8226 and r['strict_candidate_checks']==r['strict_baseline_checks']==2742,
            'encoding replay count')
    require({(x['name'],x['context']) for x in r['results']}==
            set(itertools.product((x['name'] for x in r['rows']),ENC['CONTEXTS'])) and len(r['results'])==1371,
            'encoding replay domain')
    names={x['name']:x for x in r['rows']}
    for x in r['results']:
        for k,v in x['strict'].items():
            rule=names[x['name']]
            require(v['new']==(rule['base'] or (k=='-K' and rule['kind']=='io')),'strict policy mismatch')
            require(not (v['new'] and not v['old']),'unexpected relaxed profile')
    rejected=sum(v['old'] and not v['new'] for x in r['results'] for v in x['strict'].values())
    require(rejected==520 and len(r['controls'])==342 and
            sum(x['version']=='new' and not x['accepted'] for x in r['controls'])==27,'strict control counts')
    require(g['das_sha256']==r['das_sha256'] and g['das2_sha256']==r['das2_sha256']
            and g['fixture_sha256']==sha(ROOT/'misc/das/dxr-signed-immediate-opaque-skip-v143.s')
            and g['tool_sha256']==sha(ROOT/'tools/test-das-signed-immediate-opaque-skip-v143.py'),'G3a replay drift')
    require(len(g['results'])==10 and len(g['expected'])==23 and
            all(not x['mismatches'] for x in g['results'] if x['version']=='new'),'G3a regression')
    for k,h in g['tools_sha256'].items():require(sha(new/'bin'/k)==h,'guest tool drift '+k)
    selection={}
    arcroot=lambda p:p/'lib/gcc-lib/pdp10-dec-none/3.2'
    for k,h in parent['archives'].items():
        require(sha(arcroot(old)/k)==h==sha(arcroot(new)/k),'archive drift '+k)
    for tag,prefix in (('old',old),('new',new)):
        env=dict(os.environ,PDP10_PREFIX=str(prefix))
        gcc=prefix/'bin/pdp10-dec-none-gcc'
        c=Path(subprocess.check_output([gcc,'-print-prog-name=cc1'],text=True,env=env).strip())
        asm=Path(subprocess.check_output([gcc,'-print-prog-name=as'],text=True,env=env).strip())
        require(sha(c)==parent['driver_selection']['new']['cc1_sha256'],'cc1 drift '+tag)
        require(sha(asm)==sha(prefix/'bin/das')==r[('old_' if tag=='old' else '')+'das_sha256'],'wrong DAS '+tag)
        require(sha(prefix/'bin/das2')==r[('old_' if tag=='old' else '')+'das2_sha256'],'wrong DAS2 '+tag)
        selection[tag]=dict(cc1_sha256=sha(c),das_sha256=sha(asm),das2_sha256=sha(prefix/'bin/das2'))
    expected=parent['gcc_objects'];work=a.object_work.resolve();work.mkdir(exist_ok=False)
    for k,h in parent['fixture_sha256'].items():require(sha(REG/k)==h,'fixture drift '+k)
    def cell(x):
        d=work/('%s-%s-%d-%s'%(Path(x['fixture']).stem,x['arch'],x['bits'],x['opt']));d.mkdir()
        obj=d/'candidate.dobj'
        cmd=[new/'bin/pdp10-dec-none-gcc','-march='+x['arch'],'-mlong-long-%dbit'%x['bits'],'-'+x['opt'],
             '-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-I'+str(ROOT/'support/include'),
             '-c',REG/x['fixture'],'-o',obj]
        with (d/'compile.log').open('w') as log:
            subprocess.run([str(x) for x in cmd],cwd=d,env=dict(os.environ,PDP10_PREFIX=str(new)),
                           stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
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
        path=w/(k+'-v144.log')
        require(marker in path.read_text(),'suite incomplete '+k)
        suite_hash[k]=sha(path)
    native={}
    for version in ('old','new'):
        for name in ('das','das1','das2'):
            path=w/('native-'+version+'-v144')/(name+'.dxr')
            img,bss,proc=NATIVE['image_info'](path)
            subprocess.run([str(new/'bin/dxrcheck'),'-q',str(path)],check=True,timeout=30)
            native[version+'-'+name]=dict(image=img,bss=bss,process=proc,sha256=sha(path))
    require(native['old-das']['process']==native['new-das']['process']==1402 and
            native['old-das1']['process']==native['new-das1']['process']==16715 and
            native['old-das2']['process']==15047 and native['new-das2']['process']==15044,
            'native size drift')
    sources=dict(parent['source_sha256'],**{'das/das.c':sha(source)})
    for k in ('das/DAS.SIXMD','das/das_native1.c','das/das_native2.c','das/das_native_driver.c',
              'pdp6/emu/apr.c','sims/PDP10/kx10_cpu.c'):
        sources[k]=sha(root/k)
    record=dict(schema='gcc-pdp6-das-encoding-g3b1-v144',parent_sha256=sha(PARENT),
        source_sha256=sources,tool_sha256=sha(Path(__file__)),encoding_replay_sha256=sha(er),
        g3a_replay_sha256=sha(gr),selection=selection,archives=parent['archives'],
        optimizer_functions=parent['optimizer_functions'],rewrite_families=parent['rewrite_families'],
        gcc_objects=objects,suite_sha256=suite_hash,native_images=native,
        native_build_tool_sha256={k:sha(new/'bin'/k) for k in ('kcc','dlink')},
        native_build_log_sha256={v:sha(w/('native-'+v+'-v144.log')) for v in ('old','new')},
        strict_old_acceptance_rejections=rejected,canonical_field_control_rejections=27,
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(record,f,sort_keys=True,indent=2);f.write('\n')
    print('G3b1: 457 spellings, 520 old strict acceptances rejected, 72 GCC objects unchanged, native DAS2 saves 3 words')


if __name__=='__main__':main()
