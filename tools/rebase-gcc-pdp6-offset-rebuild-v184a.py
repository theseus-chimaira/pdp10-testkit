#!/usr/bin/env python3
"""Reconcile unchanged bounded compiler objects after direct-store pricing."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-REBUILD-FIELD-REBASE-20261205-V183A.json'
MD=ROOT/'manifests/PDP6-GCC-MD-INVENTORY-20261205-V183A.json'
CHANGED='pdp10-gcc/gcc/config/pdp10/pdp10.c'
SOURCE='b6f63a414694a4b7d9472879d6733145bb060a1e3532ef0d3858216d5c0816fa'
CC1='30de84413d6b80f235f20dee629b58d4729c22d84cf5b7e6cbc1c7b88bfe3b55'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','build-gcc','old-source','md','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--audit',action='store_true')
    a=p.parse_args()
    root,prefix,build,work=(x.resolve() for x in
                          (a.git_root,a.prefix,a.build_gcc,a.work))
    if not a.audit:work.mkdir()
    prior=json.loads(PARENT.read_text())
    oldmd=json.loads(MD.read_text());md=json.loads(a.md.read_text())
    require(sha(a.old_source)==prior['source_sha256'][CHANGED],'old source')
    sources=dict(prior['source_sha256']);sources[CHANGED]=SOURCE
    for k,h in sources.items():require(sha(root/k)==h,'source drift '+k)
    require(set(md)==set(oldmd) and
            {k for k in md if md[k]!=oldmd[k]}=={'cc1_sha256','source_sha256'},
            'MD/profile drift')
    require(md['cc1_sha256']==CC1 and
            md['source_sha256']==dict(oldmd['source_sha256'],**{
                'gcc/config/pdp10/pdp10.c':SOURCE}),'MD source binding')
    bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH'):env.pop(k,None)
    env['TMPDIR']=os.environ.get('TMPDIR') or str(Path.home()/'tmp')
    selected={k:sha(Path(subprocess.check_output([bin/'pdp10-dec-none-gcc',
              '-print-prog-name='+k],env=env,text=True).strip()))
              for k in ('cc1','as','dlink')}
    require(selected==dict(prior['driver_selection'],cc1=CC1),'driver drift')
    require(sha(build/'cc1')==CC1,'build compiler drift')
    for k,h in prior['tools_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
    for k,h in prior['archive_sha256'].items():require(sha(lib/k)==h,'archive drift '+k)
    for k,h in prior['generated'].items():require(sha(build/k)==h,'generated drift '+k)
    def cell(row):
        x=row['configuration']
        d=work/('%s-%s-%d-%s'%(Path(x['fixture']).stem,x['arch'],x['bits'],x['opt']))
        obj=d/'candidate.dobj'
        if not a.audit:
            d.mkdir()
            cmd=[bin/'pdp10-dec-none-gcc','-march='+x['arch'],
                 '-mlong-long-%dbit'%x['bits'],'-'+x['opt'],
                 *['-I'+str(ROOT/'support'/n) for n in ('gcc','common','include')],
                 '-c',ROOT/'tests/semantic/regression'/x['fixture'],'-o',obj]
            with (d/'compile.log').open('wb') as log:
                subprocess.run(list(map(str,cmd)),cwd=d,env=env,stdout=log,
                               stderr=subprocess.STDOUT,check=True,timeout=60)
        require(sha(obj)==row['object_sha256'],'changed object '+d.name)
        return dict(configuration=x,object_sha256=sha(obj))
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows=list(pool.map(cell,prior['gcc_objects']))
    require(len(rows)==72,'object domain')
    sources[str(Path(__file__).resolve().relative_to(root))]=sha(Path(__file__))
    report=dict(schema='gcc-pdp6-offset-rebuild-rebase-v184a',
        parent_sha256=sha(PARENT),md_sha256=sha(a.md),source_sha256=sources,
        tools_sha256=prior['tools_sha256'],driver_selection=selected,
        generated=prior['generated'],archive_sha256=prior['archive_sha256'],
        gcc_objects=rows,gcc_summary=prior['gcc_summary'],
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('72 compiler objects identical; MD/profile and generated tables unchanged')

if __name__=='__main__':main()
