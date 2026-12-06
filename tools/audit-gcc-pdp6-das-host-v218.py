#!/usr/bin/env python3
"""Requalify changed DAS host source by exact retained object/provenance replay.

The native overlay and native DOBJ3 writer are separate acceptance
boundaries. This audit does not install or rebuild the compiler.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-emitted-price-v208.py'))
T=V['V'];sha,require=V['sha'],V['require']
PARENT=M/'PDP6-GCC-PRICE-LEDGER-FINAL-20261206-V217.json'
OLD=M/'PDP6-GCC-EMITTED-PRICE-FINAL-20261206-V208.json'
G3=M/'PDP6-GCC-RELOCATION-INVENTORY-FINAL-20261205-V163.json'
G4=M/'PDP6-GCC-RUNTIME-FINAL-20261205-V171A.json'
NEW={'das/Makefile':'7608232fc1e221f40977f55bf28af4e5d2e900a2b3a5d651bf267af303e75b3c',
     'das/das.c':'8adeca5cfa0f33c3fe77a04c63bb8c1d0880492ea33f6ceb1d59950a73486454',
     'das/das_native_runtime.h':'a18817bec417e68802a25a9feb54c98cf17b81e3c0b921b16ed7c3b1d481692b'}


def instrument(s):
    # The original zero-fill anchor now ends inside a native stage
    # guard. Temporarily remove that exact line for the old instrumenter
    # and restore it immediately at the same function boundary.
    a='        count--;\n    }\n    return 0;\n}\n#endif /* native stage */\n\n\n#if defined(DAS_NATIVE) && !defined(DAS_NATIVE_PHASE1_ONLY)'
    b=a.replace('\n#endif /* native stage */','')
    require(s.count(a)==1,'zero-fill guard anchor')
    s=T['instrument'](s.replace(a,b))
    a='    audit_kind = saved_kind;\n    return 0;\n}\n\n\n#if defined(DAS_NATIVE) && !defined(DAS_NATIVE_PHASE1_ONLY)'
    require(s.count(a)==1,'instrumented zero-fill guard anchor')
    return s.replace(a,a.replace('\n}\n','\n}\n#endif /* native stage */\n'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','candidate-prefix','artifact-root','snapshot','build-root','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=4);a=p.parse_args();root=ROOT.parent
    prior=V['read'](PARENT);old=V['read'](OLD);ar=a.artifact_root;w=a.work;w.mkdir()
    require(sha(PARENT)=='19e5226a89049b7c55db308b6d307841fc62d7931303a3e06f7c29eee8516a33','v217 anchor')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'v217 manifest')
    for n,h in prior['source_sha256'].items():
        if n in NEW:
            require(sha(a.snapshot/prior['retained_source_drift'][n]['snapshot'])==h,'old source drift '+n)
            require(sha(a.build_root/'old-v218'/Path(n).name)==h,'old build source '+n)
            require(sha(a.build_root/'new-v218'/Path(n).name)==NEW[n],'new build source '+n)
        require(sha(root/n)==NEW.get(n,h),'current source drift '+n)
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    require(sha(lib/'cc1')==prior['driver_selection']['cc1'],'cc1 drift')
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive drift '+n)
    for n,h in prior['tools_sha256'].items():require(sha(a.prefix/'bin'/n)==h,'tool drift '+n)
    oldbin=a.build_root/'old-v218';newbin=a.build_root/'new-v218'
    for n in ('das','das2'):require(sha(oldbin/n)==prior['tools_sha256'][n],'baseline binary mismatch '+n)
    require(sha(newbin/'das2')==sha(oldbin/'das2'),'DAS2 drift')
    trace_src=newbin/'trace-v218.c';require(trace_src.read_text()==instrument((newbin/'das.c').read_text()),'instrumentation drift')
    trace=newbin/'trace-v218';env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    ledger=M/'PDP6-GCC-EMITTED-PRICE-20261206-V208.json.gz';require(sha(ledger)==old['manifests'][ledger.name],'v208 ledger')
    raw=gzip.decompress(ledger.read_bytes());require(hashlib.sha256(raw).hexdigest()==old['emitted_uncompressed_sha256'],'v208 data');j=json.loads(raw);del raw
    paths={}
    for r in V['read'](M/V['MAIN'])['rows']:
        ver=r['artifact_origin'];n='%s%d-%s-%s-%s'%('' if ver.endswith('-extra') else 'candidate-',r['bits'],r['arch'],r['opt'],Path(r['fixture']).stem)
        paths.setdefault((r['assembly_sha256'],r['object_sha256']),ar/V['ORIGINS'][ver]/n/'oracle.s')
    for n,base,tag in V['EXTRA']:
        for r in V['read'](M/n)['rows']:
            ident=('%s-'%r['kind'] if 'kind' in r else '')+'%d-%s-%s'%(r['bits'],r['arch'],r['opt'])
            paths.setdefault((r['assembly_sha256'],r['object_sha256']),ar/base/ident/'oracle.s')
    for n in ('crt0-upstream-v1.s','abort-v1.s'):
        src=ROOT/'support'/n;matches=[r for r in j['traced_objects'] if r['assembly_sha256']==sha(src)]
        require(len(matches)==1,'startup identity');paths[(matches[0]['assembly_sha256'],matches[0]['object_sha256'])]=src
    refs={(r['assembly_sha256'],r['object_sha256']):r for r in j['traced_objects']}
    require(set(paths)==set(refs) and len(paths)==669,'compiler replay set')
    jobs=[]
    for key,src in sorted(paths.items()):jobs.append(('compiler',key,src,['-F','-C'],refs[key]['trace_sha256']))
    g4=V['read'](G4);runtime=M/V['RUNTIME'];require(sha(runtime)==j['runtime_manifest_sha256']==g4['evidence_sha256']['words'],'runtime provenance')
    build=M/'PDP6-GCC-RUNTIME-BUILD-20261205-V164.json';require(sha(build)==g4['evidence_sha256']['build'],'runtime build provenance')
    builddir=ar/'gcc-task-g4-runtime-v164.eYyFQiu5/rebuild-r2-v164'
    rt={(r['archive'],r['offset']):r for r in V['read'](runtime)['rows']}
    for archive,r in sorted(V['read'](build)['archives'].items()):
        for m in r['members']:
            raw=archive.startswith('raw72/');key=Path(m['member'])
            if 'recipe' in m:src=builddir/'libgcc-members'/key.parent/key.stem/'member.s'
            else:src=builddir/('native' if not raw or m['member'] in T['T']['CORE'] else 'raw')/(m['member']+'.s')
            q=rt[archive,m['offset']];require(q['assembly_sha256']==m['assembly_sha256'] and q['object_sha256']==m['object_sha256'],'runtime member identity')
            jobs.append(('runtime',(m['assembly_sha256'],m['object_sha256']),src,m['assembler_flags'],q['trace_sha256']))
    require(len(jobs)==932,'runtime replay set')
    g3=V['read'](G3);link_manifest=M/'PDP6-GCC-DLINK-LH18-REPLAY-20261205-V149.json';fixtures=V['read'](link_manifest)['fixtures']
    require(len(g3['fixture_objects'])==len(fixtures)==201,'G3 fixture domain')
    for r in g3['fixture_objects']:
        n=r['fixture'];q=fixtures[n];require(q['object_sha256']==r['sha256'],'G3 object identity')
        jobs.append(('g3',(q['source_sha256'],q['object_sha256']),ar/'gcc-task-g3-reloc-v149.xMuYerb0/lh-replay-r3-v149'/(n+'.s'),['-C'],None))
    def run(item):
        i,(group,key,src,flags,th)=item;require(sha(src)==key[0],'source artifact '+str(src))
        d=w/('%04d'%i);d.mkdir();out=d/'candidate.dobj';log=d/'candidate.log'
        with log.open('wb') as f:subprocess.run([newbin/'das',*(['-B'] if th else []),*flags,'-O',out,src],env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(out)==key[1],'real assembler object mismatch '+str(src))
        if th:
            with log.open('wb') as f:subprocess.run([trace,'-B',*flags,'-O',out,src],env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
            require(sha(out)==key[1] and sha(log)==th,'trace or object mismatch '+str(src))
        return dict(group=group,assembly_sha256=key[0],object_sha256=key[1],flags=flags,trace_sha256=th)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:rows=list(pool.map(run,enumerate(jobs)))
    counts=Counter(r['group'] for r in rows);require(counts=={'compiler':669,'runtime':263,'g3':201},'replay counts')
    # Verify the actual private driver, not just a manually invoked DAS.
    candidate=a.candidate_prefix;new_tools=dict(prior['tools_sha256'],das=sha(newbin/'das'))
    for n,h in new_tools.items():require(sha(candidate/'bin'/n)==h,'candidate tool drift '+n)
    new_lib=candidate/'lib/gcc-lib/pdp10-dec-none/3.2'
    for n,h in prior['archive_sha256'].items():require(sha(new_lib/n)==h,'candidate archive drift '+n)
    require(sha(new_lib/'cc1')==prior['driver_selection']['cc1'],'candidate cc1 drift')
    profiles=[]
    for arch in ('base','pdp6'):
        for bits in (71,72):
            args=[candidate/'bin/pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits]
            cenv=dict(env,PDP10_PREFIX=str(candidate))
            def selected(option):
                path=Path(subprocess.check_output([*args,option],env=cenv,text=True).strip()).resolve()
                require(path.is_relative_to(candidate.resolve()),'driver escaped private prefix '+str(path))
                return sha(path)
            sel={k:selected('-print-prog-name='+k) for k in ('as','cc1','dlink')}
            arc=('pdp6/' if arch=='pdp6' else '')+('raw72/' if bits==72 else '')+'libgcc.a'
            require(sel=={'as':new_tools['das'],'cc1':prior['driver_selection']['cc1'],'dlink':new_tools['dlink']},'driver selection')
            require(selected('-print-libgcc-file-name')==prior['archive_sha256'][arc],'driver archive selection')
            profiles.append(dict(arch=arch,bits=bits,tools=sel,libgcc=arc,archive_sha256=prior['archive_sha256'][arc]))
    def compile_cell(item):
        i,row=item;cfg=row['configuration'];src=ROOT/'tests/semantic/regression'/cfg['fixture'];h=sha(src)
        n='pdp10-testkit/tests/semantic/regression/'+cfg['fixture']
        if n in prior['source_sha256']:require(h==prior['source_sha256'][n],'fixture source drift')
        dest=w/('driver-%03d'%i);dest.mkdir();out={}
        for k,prefix in (('old',a.prefix),('new',candidate)):
            obj=dest/(k+'.dobj');log=dest/(k+'.log')
            cmd=[prefix/'bin/pdp10-dec-none-gcc','-march='+cfg['arch'],'-mlong-long-%dbit'%cfg['bits'],'-'+cfg['opt'],
                 '-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-I'+str(ROOT/'support/include'),'-c',src,'-o',obj]
            with log.open('wb') as f:subprocess.run(cmd,cwd=dest,env=dict(env,PDP10_PREFIX=str(prefix)),stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
            out[k]=sha(obj)
        require(out['old']==out['new'],'actual GCC driver object drift '+str(cfg))
        return dict(configuration=cfg,source_sha256=h,object_sha256=out['new'],historical_g3_object_equal=out['new']==row['sha256'])
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:driver_rows=list(pool.map(compile_cell,enumerate(g3['gcc_objects'])))
    require(len(driver_rows)==72,'G3 driver cell count')
    # The complete fast suite includes the corrected native parser fixture.
    fast=a.build_root/'fast-final-v218.log';require('suite das: 16 executed, 16 passed, 0 failed' in fast.read_text(),'DAS fast suite')
    test=ROOT/'misc/das/das-native-relmap-spill-v1.c'
    for k in ('old','new'):require('DAS native disk-backed relocation bitmap: PASS' in (a.build_root/('relmap-'+k+'-final-v218.log')).read_text(),'native mock comparison')
    for n,h in prior['source_sha256'].items():require(sha(root/n)==NEW.get(n,h),'publication drift '+n)
    report=dict(schema='gcc-pdp6-das-host-v218',parent_sha256=sha(PARENT),g3_sha256=sha(G3),g4_sha256=sha(G4),link_manifest_sha256=sha(link_manifest),source_sha256={**prior['source_sha256'],**NEW},retained_source_sha256=prior['source_sha256'],old_tools_sha256=prior['tools_sha256'],new_das_sha256=sha(newbin/'das'),das2_sha256=sha(newbin/'das2'),archive_sha256=prior['archive_sha256'],cc1_sha256=prior['driver_selection']['cc1'],trace_source_sha256=sha(trace_src),trace_binary_sha256=sha(trace),script_sha256=sha(Path(__file__)),rows=rows,counts=dict(counts),new_tools_sha256=new_tools,driver_profiles=profiles,driver_rows=driver_rows,fast_suite_sha256=sha(fast),native_mock_fixture_sha256=sha(test),native_mock_logs_sha256={k:sha(a.build_root/('relmap-'+k+'-final-v218.log')) for k in ('old','new')},current_host_object_replay_complete=True,native_das_requalified=False,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',dict(counts),'real assembler and provenance replay;',len(driver_rows),'driver object pairs;',len(profiles),'profiles;',sum(r['historical_g3_object_equal'] for r in driver_rows),'historical G3 object matches')


if __name__=='__main__':main()
