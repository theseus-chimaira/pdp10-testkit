#!/usr/bin/env python3
"""Rebuild the 20 runtime archives and requalify G3 on v258/retained V8 DAS.

Preserve all original member recipes and dependency hashes. Retain the exact qualified host DAS binaries and source snapshots.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-SCALAR-PRECISION-REPAIR-FINAL-20261207-V258.json'
RUNTIME=M/'PDP6-GCC-RUNTIME-BUILD-REBASE-20261206-V196A.json'
PREVIOUS=M/'PDP6-GCC-RUNTIME-RECHECK-20261206-V221.json'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-runtime-build-v196a.py'))
sha,require,run=V['sha'],V['require'],V['run']


def load(p):return json.loads(p.read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','origin-build','candidate-build','kcc-runtime','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=6);a=p.parse_args();root=ROOT.parent
    prefix,origin,build,w=(x.resolve() for x in (a.prefix,a.origin_build,a.candidate_build,a.work))
    prior=load(PARENT);require(sha(PARENT)=='7c698a25790285daf384b758f88da22253c6e0b57712e107af36f45c847bb9f3','v258 anchor')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'parent manifest '+n)
    sources=dict(prior['source_sha256'])
    def source_check():
        drift={}
        for n,h in sources.items():
            c=sha(root/n)
            if c==h:continue
            require(n in prior['retained_source_drift'],'new source drift '+n)
            d=prior['retained_source_drift'][n]
            require(d['retained_sha256']==h,'retained source '+n)
            if 'snapshot' in d:require(sha(Path(d['snapshot']))==h,'snapshot '+n)
            else:
                import hashlib
                repo,rel=n.split('/',1)
                require(hashlib.sha256(subprocess.check_output(['git','-C',root/repo,'show',d['commit']+':'+rel])).hexdigest()==h,'committed source '+n)
            drift[n]=dict(d,current_sha256=c)
        return drift
    drift=source_check()
    old=load(RUNTIME);previous=load(PREVIOUS)
    base=load(M/'PDP6-GCC-PACKED-VOLATILE-PAIR-FINAL-20261206-V196A.json')
    require(sha(RUNTIME)==base['manifests'][RUNTIME.name],'runtime recipe binding')
    p205=load(M/'PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V221.json')
    require(sha(PREVIOUS)==p205['manifests'][PREVIOUS.name],'G3 parent binding')
    for n,h in old['source_sha256'].items():
        current=sha(root/n)
        if current!=h:require(base['source_sha256'].get(n)==h and (sources.get(n)==current or n in drift),'unbound recipe source '+n)
    baseline=dict(prior);generated=prior['generated']
    require(len(generated)==9 and set(previous['generated'])<=set(generated),'generated domain')
    require({n for n,h in previous['generated'].items() if generated[n]!=h}<={'insn-output.c','insn-recog.c','insn-attrtab.c','insn-extract.c'},'generated historical delta')
    for n,h in generated.items():require(sha(build/n)==h,'generated drift '+n)
    before=M/'PDP6-GCC-XORDISI-REPAIR-FINAL-20261207-V252.json'
    require(sha(before)==prior['manifest_sha256'][before.name],'v252 compiler anchor')
    oldgen=load(before)['generated']
    require(set(oldgen)==set(generated) and {n for n in generated if generated[n]!=oldgen[n]}=={'insn-output.c','insn-recog.c','insn-extract.c'},'precision generated delta')
    kcc_anchor=M/'PDP6-GCC-CARRY-REPAIR-FINAL-20261207-V248.json'
    require(sha(kcc_anchor)==prior['manifest_sha256'][kcc_anchor.name],'KCC anchor')
    bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2';gcc=bin/'pdp10-dec-none-gcc'
    env=dict(os.environ,PDP10_PREFIX=str(prefix),PATH=str(bin)+':'+os.environ['PATH'],TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'),P10_CORE_GCC=str(gcc),P10_CORE_KCC=str(a.kcc_runtime),PDP10_DAS=str(bin/'das'),PDP10_DARC=str(bin/'darc'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(n,None)
    require(sha(a.kcc_runtime)==load(kcc_anchor)['kcc_observed_sha256'],'explicit runtime KCC identity')
    require(not (bin/'kcc').exists(),'KCC isolation')
    newtools={n:h for n,h in prior['tools_sha256'].items() if n!='kcc'}
    for n,h in newtools.items():require(sha(bin/n)==h,'tool drift '+n)
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'installed archive drift '+n)
    profiles=[]
    for arch in ('base','pdp6'):
        for bits in (71,72):
            args=[gcc,'-march='+arch,'-mlong-long-%dbit'%bits]
            def selected_path(option):
                f=Path(subprocess.check_output([*args,option],env=env,text=True).strip()).resolve();require(f.is_relative_to(prefix),'escaped driver '+str(f));return sha(f)
            sel={n:selected_path('-print-prog-name='+n) for n in ('as','cc1','dlink')}
            require(sel==prior['driver_selection'],'driver selection')
            arc=('pdp6/' if arch=='pdp6' else '')+('raw72/' if bits==72 else '')+'libgcc.a'
            require(selected_path('-print-libgcc-file-name')==prior['archive_sha256'][arc],'archive selection')
            profiles.append(dict(arch=arch,bits=bits,tools=sel,archive=arc))
    selected=profiles[0]['tools']
    require(sha(build/'cc1')==selected['cc1'],'candidate build identity')
    require(sha(origin/'cc1')==old['original_build']['cc1_sha256'],'origin compiler identity')
    require(sha(origin/'libgcc.mk')==old['original_build']['makefile_sha256'],'original recipe identity')
    w.mkdir()
    common = root / 'kcc/runtime/libc'
    local = root / 'pdp10-gcc/gcc/config/pdp10/freestanding'
    native, raw = w / 'native', w / 'raw'
    native.mkdir(); raw.mkdir()
    recipes = [
        (common / 'build-core-v3.sh', [native]),
        (local / 'build-stdio-archive-v1.sh', [local, native / 'libp10stdio-v1.a', native / 'p10stdio-format-v1.s']),
        (local / 'build-stdio-archive-v2.sh', [common, native / 'libp10stdio-v2.a', native / 'libp10stdio-daimos-v1.a', native]),
        (local / 'build-stdio-archive-v3.sh', [common, native / 'libp10stdio-v3.a', native / 'p10stdio-format-v3.s']),
        (local / 'build-math-archive-v1.sh', [common, native]),
        (local / 'build-raw72-libc-v39.sh', [native, raw]),
        (local / 'build-raw72-optional-v46.sh', [common, raw])]
    for i, (script, args) in enumerate(recipes):
        run(['sh', script, *args], root, env, w / ('optional-%d.log' % i))
    require(sha(native/'kcc-libc-string-v1.s')==sha(Path.home()/'tmp/gcc-runtime-v234.IREa1Idt/runtime-v234/native/kcc-libc-string-v1.s'),'KCC module output changed')
    hashes = {}
    def archive_identity(key, output):
        h = sha(output)
        require(h == old['archives'][key]['sha256'] == baseline['archive_sha256'][key],
                'changed archive ' + key)
        hashes[key] = h
    for folder, keys, lead in ((native, V['OPTIONAL'], ''), (raw, V['RAW'], 'raw72/')):
        for name in keys:
            archive_identity(lead + 'freestanding/' + name, folder / name)
    print('16 optional archives byte-identical', flush=True)
    libjobs = [(key, m) for key, entry in old['archives'].items()
               if 'freestanding/' not in key for m in entry['members']]
    require(len(libjobs) == 220, 'libgcc recipe domain')
    def member(job):
        key, m = job
        d = w / 'libgcc' / key / Path(m['member']).stem
        d.mkdir(parents=True)
        for name, h in m['dependencies'].items():
            kind, rel = name.split(':', 1)
            path = {'source': root, 'prefix': prefix, 'generated': origin}[kind] / rel
            require(sha(path) == h, 'build dependency drift ' + name)
        cmd = [gcc] + [x.replace('$GIT', str(root)).replace('$PREFIX', str(prefix)) for x in m['recipe']]
        output = d / 'member.dobj'
        run(cmd + ['-o', output], origin, env, d / 'compile.log')
        require(sha(output) == m['object_sha256'], 'changed member ' + key + ':' + m['member'])
        return key, output
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        compiled = list(pool.map(member, libjobs))
    for key in sorted({k for k, _ in compiled}):
        output = w / 'archives' / key
        output.parent.mkdir(parents=True, exist_ok=True)
        run([bin / 'darc', '-o', output, *[x for k, x in compiled if k == key]],
            root, env, output.with_suffix('.log'))
        archive_identity(key, output)
    require(len(hashes) == 20, 'archive coverage')
    print('220 libgcc members and four archives byte-identical', flush=True)
    # Changed compiler objects must be decoded, independently linked and
    # run, not simply accepted because their source-level test passed.
    G = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
    C,O,L,guest = (G[k] for k in ('C','O','L','guest'))
    I = runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-relocation-inventory-v163.py'))
    g3_base = json.loads((M/'PDP6-GCC-RELOCATION-INVENTORY-FINAL-20261205-V163.json').read_text())
    old_qualified = {tuple(r['configuration'][k] for k in ('fixture','arch','bits','opt')):r
                     for r in g3_base['gcc_objects']}
    g3parent = w/'g3'
    g3parent.mkdir()
    crt,abort = g3parent/'crt.dobj',g3parent/'abort.dobj'
    for f,src in ((crt,C['CRT']),(abort,ROOT/'support/abort-v1.s')):
        L['run']([bin/'das','-F','-C','-O',f,src],f.with_suffix('.log'),env)
    arcs = {n:O['archive'](lib/n) for n in hashes}
    def g3(row):
        x = row['configuration']
        d = g3parent / ('%s-%s-%d-%s' % (Path(x['fixture']).stem, x['arch'], x['bits'], x['opt']))
        d.mkdir()
        obj = d / 'candidate.dobj'
        cmd = [gcc, '-march=' + x['arch'], '-mlong-long-%dbit' % x['bits'], '-' + x['opt'],
               *['-I' + str(ROOT / 'support' / n) for n in ('gcc', 'common', 'include')],
               '-c', ROOT / 'tests/semantic/regression' / x['fixture'], '-o', obj]
        run(cmd, d, env, d / 'compile.log')
        data=I['summarize'](O['words'](obj))
        old=old_qualified[tuple(x[k] for k in ('fixture','arch','bits','opt'))]
        require(data['abi']==x['bits'],'G3 ABI '+d.name)
        require({(e['name'],e['section']) for e in data['exports']}==
                {(e['name'],e['section']) for e in old['exports']},'G3 exports '+d.name)
        require(data['imports']==old['imports'],'G3 imports '+d.name)
        require(set(data['forms'])<=set(g3_base['summaries']['gcc']['forms']),'new G3 relocation form')
        same=sha(obj)==row['object_sha256']
        evidence=None
        if not same:
            raw='raw72/' if x['bits']==72 else ''
            names=(raw+'freestanding/libp10c-v2.a',
                   ('pdp6/' if x['arch']=='pdp6' else '')+raw+'libgcc.a')
            objs=[crt,obj,abort]
            L['run']([bin/'dlink','--integer-abi=%d'%x['bits'],'-b','1000',
                      '-o',d/'guest.dxr','-M',d/'guest.map',*objs,*[lib/n for n in names]],
                      d/'link.log',env)
            addr,link=C['replay'](objs,{n:arcs[n] for n in names},d,(),False)
            logs=guest(bin,d,addr,env,(0,0),False)
            evidence=dict(**link,**logs)
        return dict(configuration=x,object_sha256=sha(obj),object=data,
                    identical=same,evidence=evidence)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        rows = list(pool.map(g3, previous['gcc_objects']))
    require(len(rows) == 72, 'G3 object coverage')
    changed=sum(not row['identical'] for row in rows)
    print('G3: %d changed and replayed; %d identical'%(changed,72-changed),flush=True)
    require(source_check()==drift,'source change during rebuild')
    for n,h in newtools.items():require(sha(bin/n)==h,'publication tool drift '+n)
    require(sha(lib/'cc1')==selected['cc1'],'compiler drift')
    require(sha(a.kcc_runtime)==load(kcc_anchor)['kcc_observed_sha256'],'KCC drift')
    result=dict(kcc_runtime_sha256=sha(a.kcc_runtime),kcc_requalified=False,schema='gcc-pdp6-runtime-recheck-v259',retained_source_drift=drift,parent_sha256=sha(PARENT),runtime_baseline_sha256=sha(RUNTIME),object_baseline_sha256=sha(PREVIOUS),source_sha256=sources,tools_sha256=newtools,driver_selection=selected,driver_profiles=profiles,archive_sha256=hashes,archive_members=sum(len(x['members']) for x in old['archives'].values()),generated=generated,gcc_objects=rows,changed_g3_objects=changed,g3_guest_runs=2*changed,gcc_summary=I['aggregate']([row['object'] for row in rows]),script_sha256=sha(Path(__file__)),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 20 archives / 263 members; 72 G3 objects',flush=True)


if __name__=='__main__':main()
