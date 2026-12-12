#!/usr/bin/env python3
"""Focused G5 regression for the nine roadmap requirements.
Reuse the existing independent DOBJ/DXR replay and AAP/SIMH guest checks.
Every profile is attempted, and guest fail_id is a requirement bitmask.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT/'manifests'
C = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
G = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
sha, require = C['sha'], C['require']
SOURCE = ROOT/'tests/semantic/regression/gcc-pdp6-g5-control-v581.c'
REQUIREMENTS = ['char compare','short compare','int switch','char switch',
                'short switch','nested switch','packed-field side effect',
                'char pointer loop','short pointer loop']


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a = p.parse_args()
    w = a.work
    w.mkdir()
    prefix = a.prefix.resolve()
    bin = prefix/'bin'
    lib = prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    parent = M/'PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json'
    require(sha(parent)=='e14c16ca7660a7f74e2dce038b1317cec7ff52f73849eaf5bd61d15586a096d4','V572')
    dep = json.loads(parent.read_text())
    for base,files in ((prefix,dep['installed_files']),(ROOT.parent/'pdp10-gcc',dep['source_sha256'])):
        for n,h in files.items():
            require(sha(base/n)==h,'identity '+n)
    env = dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):
        env.pop(k,None)
    require(Path(subprocess.check_output([bin/'pdp10-dec-none-gcc','-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==(lib/'cc1').resolve(),'driver cc1')
    inputs = [SOURCE,Path(__file__),C['CRT'],ROOT/'support/abort-v1.s',
              ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py',
              ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py']
    sources = {str(f.relative_to(ROOT)):sha(f) for f in inputs}
    tools = {n:sha(bin/n) for n in ('das','dlink','dxrconvert','pdp6','pdp6-aap-batch-v1')}
    crt,abort = w/'crt.dobj',w/'abort.dobj'
    for f,src in ((crt,C['CRT']),(abort,ROOT/'support/abort-v1.s')):
        C['L']['run']([bin/'das','-F','-C','-O',f,src],w/(f.stem+'.log'),env)
    def task(profile):
        arch,bits,opt = profile
        d = w/('%s-%d-%s'%profile)
        d.mkdir()
        r = dict(profile=d.name,status='FAIL',arch=arch,bits=bits,opt=opt)
        try:
            asm,obj = d/'test.s',d/'test.dobj'
            C['L']['run']([bin/'pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,
                '-std=c99','-'+opt,'-fno-builtin','-fno-common','-ffreestanding','-S',SOURCE,'-o',asm],d/'compile.log',env)
            C['L']['run']([bin/'das','-F','-C','-O',obj,asm],d/'assemble.log',env)
            raw = 'raw72/' if bits==72 else ''
            names = (raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
            C['L']['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr',
                           '-M',d/'guest.map',crt,obj,abort,*[lib/n for n in names]],d/'link.log',env)
            addr,link = C['replay']([crt,obj,abort],{n:C['O']['archive'](lib/n) for n in names},d,(),False)
            r.update(assembly_sha256=sha(asm),object_sha256=sha(obj),**link)
            r.update(G['guest'](bin,d,addr,env,(0,0),False))
            r.update(status='PASS',requirements=REQUIREMENTS)
        except Exception as e:
            r['error']=str(e)
            for name in ('compile.log','assemble.log','link.log','aap.log','simh.log'):
                f=d/name
                if f.exists():r[name]=f.read_text(errors='replace')[-1500:]
        print(d.name,r['status'],r.get('error',''),flush=True)
        return r
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows=list(pool.map(task,itertools.product(('base','pdp6'),(71,72),('O0','O1','O2','Os'))))
    for n,h in sources.items():require(sha(ROOT/n)==h,'source drift '+n)
    for n,h in tools.items():require(sha(bin/n)==h,'tool drift '+n)
    report=dict(schema='gcc-pdp6-g5-control-v581',parent_sha256=sha(parent),
                compiler_sha256=dep['compiler_sha256'],source_commit=dep['source_commit'],
                work=str(w),source_sha256=sources,tool_sha256=tools,requirements=REQUIREMENTS,
                rows=rows,profiles=len(rows),passed=sum(r['status']=='PASS' for r in rows),
                scope='G5 integer control-flow regression, base/pdp6, 71/72, O0/O1/O2/Os, AAP/SIMH. Current -march selects floating mode; no floating operation in fixture.',
                source_complete=False,full_phase_g_complete=False,release_ready=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('G5',report['passed'],'/',len(rows),flush=True)

if __name__=='__main__':main()
