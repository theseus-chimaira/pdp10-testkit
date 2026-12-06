#!/usr/bin/env python3
"""Retain both v200b and v201a injected results only for identical assemblies."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / 'manifests/PDP6-GCC-PACKED-ELEMENT-FINAL-20261206-V204C.json'
WIDE = ROOT / 'manifests/PDP6-GCC-PACKED-WIDE-FINAL-20261206-V203A.json'
PREV = ROOT / 'manifests/PDP6-GCC-PACKED-SCALAR-FINAL-20261206-V202A.json'
MID = ROOT / 'manifests/PDP6-GCC-PACKED-SYMBOL-FINAL-20261206-V201A.json'
PARENT_CHECK = ROOT / 'manifests/PDP6-GCC-PACKED-ELEMENT-INJECTION-RECHECK-20261206-V204C.json'
OLDER = ROOT / 'manifests/PDP6-GCC-PACKED-SPLIT-FINAL-20261206-V200B.json'
SPLIT = ROOT / 'manifests/PDP6-GCC-PACKED-SPLIT-INJECTION-20261206-V200B.json'
SYMBOL = ROOT / 'manifests/PDP6-GCC-PACKED-SYMBOL-INJECTION-20261206-V201A.json'
RETAINED = ROOT / 'manifests/PDP6-GCC-PACKED-SYMBOL-SPLIT-RECHECK-20261206-V201A.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('prefix', 'semantic', 'split-work', 'symbol-work', 'work', 'output'):
        p.add_argument('--' + n, type=Path, required=True)
    a = p.parse_args()
    prior = json.loads(PARENT.read_text())
    mid=json.loads(MID.read_text())
    older=json.loads(OLDER.read_text())
    parent_check=json.loads(PARENT_CHECK.read_text())
    split=json.loads(SPLIT.read_text())
    symbol=json.loads(SYMBOL.read_text())
    kept=json.loads(RETAINED.read_text())
    sem=json.loads(a.semantic.read_text())
    require(prior['parent_sha256']==sha(WIDE) and json.loads(WIDE.read_text())['parent_sha256']==sha(PREV) and json.loads(PREV.read_text())['parent_sha256']==sha(MID) and mid['parent_sha256']==sha(OLDER),'parent chain')
    require(sha(PARENT_CHECK)==prior['manifests'][PARENT_CHECK.name] and
            parent_check['cc1_sha256']==prior['driver_selection']['cc1'] and
            parent_check['injection_sha256']=={'split':sha(SPLIT),'symbol':sha(SYMBOL)},'parent injection recheck')
    require(sha(SPLIT)==older['manifests'][SPLIT.name]
            and sha(SYMBOL)==mid['manifests'][SYMBOL.name]
            and sha(RETAINED)==mid['manifests'][RETAINED.name],'injection identities')
    require(kept['injection_sha256']==sha(SPLIT)
            and kept['cc1_sha256']==mid['driver_selection']['cc1'],'retained binding')
    require(sem['parent_sha256']==sha(PARENT),'semantic parent')
    require(split['cc1_sha256']['candidate']==older['driver_selection']['cc1']
            and symbol['cc1_sha256']['candidate']==mid['driver_selection']['cc1']
            and sem['cc1_sha256']['old']==prior['driver_selection']['cc1'],'old compiler identities')
    cc1 = a.prefix / 'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    gcc = a.prefix / 'bin/pdp10-dec-none-gcc'
    require(sha(cc1) == sem['cc1_sha256']['candidate'], 'new compiler identity')
    gdb = Path(shutil.which('gdb')).resolve()
    require(sha(gdb) == split['gdb_sha256'] == symbol['gdb_sha256'], 'GDB identity')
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
    jobs=[(tag,row) for tag,report in (('split',split),('symbol',symbol))
          for row in report['rows'] if row['version']=='candidate']
    require(len(jobs)==24,'injection domain')
    retained_rows={r['configuration']:r for r in kept['rows']}
    parent_rows={r['configuration']:r for r in parent_check['rows']}
    def test(job):
        tag,row=job
        bits,arch,opt=(row[k] for k in ('bits','arch','opt'))
        name='candidate-%d-%s-%s'%(bits,arch,opt)
        origin=(a.split_work if tag=='split' else a.symbol_work)/name
        d=a.work/(tag+'-'+name)
        if tag=='split':
            require(retained_rows[name]['prior_artifacts']==row['artifacts'],'retained row drift')
        require(parent_rows[tag+'-'+name]['prior_artifacts']==row['artifacts'],'parent row drift')
        expected=24 if tag=='split' else 48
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
        require('exited normally' in trace and ('INJECT_DONE %d'%expected) in trace
                and trace.count('\nINJECT ')==expected,'new injection witness')
        with (d/'compile.log').open('wb') as log:
            subprocess.run([gcc,'-march='+arch,'-mlong-long-%dbit'%bits,
                            '-std=c99','-'+opt,'-fno-builtin','-fno-common',
                            '-ffreestanding','-S','oracle.c','-o','oracle.s'],
                           cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,
                           check=True,timeout=60)
        for n in ('probe.s','oracle.s'):
            require(sha(d/n)==row['artifacts'][n],'changed injection '+name+' '+n)
        print('PASS retained '+name,flush=True)
        return dict(configuration=tag+'-'+name,origin_injection_sha256=sha(SPLIT if tag=='split' else SYMBOL),
                    prior_artifacts=row['artifacts'],
                    gdb_log_sha256=sha(d/'gdb.log'),
                    assembly_sha256={n:sha(d/n) for n in ('probe.s','oracle.s')},
                    retained_guest_runs=2)

    with ThreadPoolExecutor(max_workers=4) as pool:
        result=list(pool.map(test,jobs))
    require(sha(cc1)==sem['cc1_sha256']['candidate'],'new compiler drift')
    report=dict(schema='gcc-pdp6-injection-recheck-v205',
                semantic_sha256=sha(a.semantic),parent_sha256=sha(PARENT),
                injection_sha256={'split':sha(SPLIT),'symbol':sha(SYMBOL)},cc1_sha256=sha(cc1),
                script_sha256=sha(Path(__file__)),rows=result,
                retained_guest_runs=2*len(result))
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True)
        f.write('\n')
    print('PASS 24 injection configurations, 48 retained guest runs')


if __name__=='__main__':
    main()
