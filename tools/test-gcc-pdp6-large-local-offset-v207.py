#!/usr/bin/env python3
"""Qualify the signed RH18 spelling at the positive half-range boundary."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-SC-ROOT-SCALAR-FINAL-20261206-V206.json'
FIXTURE=ROOT/'tests/semantic/regression/gcc-pdp6-large-local-offset-v207.c'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C,O,sha,require,L,guest=(V[k] for k in ('C','O','sha','require','L','guest'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','startup-work','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    prior=json.loads(PARENT.read_text())
    for n,h in prior['source_sha256'].items():require(sha(ROOT.parent/n)==h,'source drift '+n)
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'parent report identity '+n)
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';bin=a.prefix/'bin'
    require(sha(lib/'cc1')==prior['driver_selection']['cc1'],'cc1 identity')
    for n,h in prior['tools_sha256'].items():require(sha(bin/n)==h,'tool drift '+n)
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive drift '+n)
    a.work.mkdir()
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),
             TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','P10_AAP_INTERLEAVE_V1'):
        env.pop(n,None)
    crt,abort=a.work/'crt.dobj',a.work/'abort.dobj'
    for obj,src in ((crt,C['CRT']),(abort,ROOT/'support/abort-v1.s')):
        L['run']([bin/'das','-F','-C','-O',obj,src],obj.with_suffix('.log'),env)
        require(sha(obj)==sha(a.startup_work/obj.name),'startup identity')
    def task(job):
        bits,arch,opt=job
        d=a.work/('%d-%s-%s'%job);d.mkdir()
        f=d/'oracle.c';f.write_bytes(FIXTURE.read_bytes())
        cmd=[bin/'pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,
             '-std=c99','-fno-builtin','-fno-common','-ffreestanding','-S',
             f,'-o',d/'oracle.s']
        L['run'](cmd,d/'compile.log',env)
        L['run']([bin/'das','-F','-C','-O',d/'oracle.dobj',d/'oracle.s'],d/'assemble.log',env)
        objs=[crt,d/'oracle.dobj',abort]
        raw='raw72/' if bits==72 else ''
        keys=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
        L['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr',
                  '-M',d/'guest.map',*objs,*[lib/n for n in keys]],d/'link.log',env)
        addr,link=C['replay'](objs,{n:O['archive'](lib/n) for n in keys},d,(),False)
        require(addr['data']+131080<=0o1000000,'object extent')
        logs=guest(bin,d,addr,env,(0,0),False)
        print('PASS',d.name,flush=True)
        return dict(bits=bits,arch=arch,opt=opt,input_sha256=sha(f),
                    assembly_sha256=sha(d/'oracle.s'),object_sha256=sha(d/'oracle.dobj'),
                    data_address=addr['data'],**link,**logs)
    jobs=[(b,arch,opt) for b in (71,72) for arch in ('base','pdp6') for opt in ('O0','O1','O2','Os')]
    # Large initialized image: bound host memory by two workers.
    with ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(task,jobs))
    for n,h in prior['source_sha256'].items():require(sha(ROOT.parent/n)==h,'publication drift '+n)
    report=dict(schema='gcc-pdp6-large-local-offset-v207',parent_sha256=sha(PARENT),
                cc1_sha256=sha(lib/'cc1'),script_sha256=sha(Path(__file__)),
                fixture_sha256=sha(FIXTURE),rows=rows,guest_runs=2*len(rows),
                word_offsets=[131071,131072,131073],compiler_changed=False,
                source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 16 links, 32 guest runs')


if __name__=='__main__':main()
