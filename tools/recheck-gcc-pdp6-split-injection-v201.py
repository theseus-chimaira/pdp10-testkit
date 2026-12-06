#!/usr/bin/env python3
"""Retain v200b injected execution evidence only for identical assemblies."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / 'manifests/PDP6-GCC-PACKED-SPLIT-FINAL-20261206-V200B.json'
INJECTION = ROOT / 'manifests/PDP6-GCC-PACKED-SPLIT-INJECTION-20261206-V200B.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('prefix', 'semantic', 'old-work', 'work', 'output'):
        p.add_argument('--' + n, type=Path, required=True)
    a = p.parse_args()
    prior = json.loads(PARENT.read_text())
    old = json.loads(INJECTION.read_text())
    sem = json.loads(a.semantic.read_text())
    require(sha(INJECTION) == prior['manifests'][INJECTION.name], 'injection identity')
    require(sem['parent_sha256'] == sha(PARENT), 'semantic parent')
    require(old['cc1_sha256']['candidate'] == sem['cc1_sha256']['old']
            == prior['driver_selection']['cc1'], 'old compiler identity')
    cc1 = a.prefix / 'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    gcc = a.prefix / 'bin/pdp10-dec-none-gcc'
    require(sha(cc1) == sem['cc1_sha256']['candidate'], 'new compiler identity')
    gdb = Path(shutil.which('gdb')).resolve()
    require(sha(gdb) == old['gdb_sha256'], 'GDB identity')
    for n,h in prior['tools_sha256'].items():
        require(sha(a.prefix/'bin'/n)==h, 'tool drift '+n)
    for n,h in prior['archive_sha256'].items():
        require(sha(cc1.parent/n)==h, 'archive drift '+n)
    for n,h in sem['source_sha256'].items():
        require(sha(ROOT.parent/n)==h, 'source drift '+n)
    env = dict(os.environ, PDP10_PREFIX=str(a.prefix),
               TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):
        env.pop(n,None)
    a.work.mkdir()
    rows = [r for r in old['rows'] if r['version']=='candidate']
    require(len(rows)==12,'old injection domain')

    def test(row):
        bits,arch,opt = (row[k] for k in ('bits','arch','opt'))
        name = 'candidate-%d-%s-%s'%(bits,arch,opt)
        origin = a.old_work/name
        d = a.work/name
        d.mkdir()
        for n,h in row['artifacts'].items():
            require(sha(origin/n)==h,'old injection artifact drift '+n)
        for n in ('image','map','aap_log','simh_log'):
            f = {'image':'guest.dxr','map':'guest.map',
                 'aap_log':'aap.log','simh_log':'simh.log'}[n]
            require(sha(origin/f)==row[n+'_sha256'],'old guest artifact '+f)
        for n in ('probe.c','oracle.c','inject.gdb'):
            shutil.copyfile(origin/n,d/n)
        with (d/'gdb.log').open('wb') as log:
            subprocess.run([gdb,'-nx','-batch','-x','inject.gdb',cc1],
                           cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,
                           check=True,timeout=90)
        trace = (d/'gdb.log').read_text()
        require('exited normally' in trace and 'INJECT_DONE 24' in trace
                and trace.count('\nINJECT ')==24,'new injection witness')
        with (d/'compile.log').open('wb') as log:
            subprocess.run([gcc,'-march='+arch,'-mlong-long-%dbit'%bits,
                            '-std=c99','-'+opt,'-fno-builtin','-fno-common',
                            '-ffreestanding','-S','oracle.c','-o','oracle.s'],
                           cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,
                           check=True,timeout=60)
        for n in ('probe.s','oracle.s'):
            require(sha(d/n)==row['artifacts'][n],'changed injection '+name+' '+n)
        print('PASS retained '+name,flush=True)
        return dict(configuration=name,origin_injection_sha256=sha(INJECTION),
                    prior_artifacts=row['artifacts'],
                    gdb_log_sha256=sha(d/'gdb.log'),
                    assembly_sha256={n:sha(d/n) for n in ('probe.s','oracle.s')},
                    retained_guest_runs=2)

    with ThreadPoolExecutor(max_workers=4) as pool:
        result=list(pool.map(test,rows))
    require(sha(cc1)==sem['cc1_sha256']['candidate'],'new compiler drift')
    report=dict(schema='gcc-pdp6-split-injection-recheck-v201',
                semantic_sha256=sha(a.semantic),parent_sha256=sha(PARENT),
                injection_sha256=sha(INJECTION),cc1_sha256=sha(cc1),
                script_sha256=sha(Path(__file__)),rows=result,
                retained_guest_runs=2*len(result))
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True)
        f.write('\n')
    print('PASS 12 injection configurations, 24 retained guest runs')


if __name__=='__main__':
    main()
