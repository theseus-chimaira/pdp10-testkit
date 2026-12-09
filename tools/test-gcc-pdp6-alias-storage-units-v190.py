#!/usr/bin/env python3
"""Exercise the local-array dead-store regression with independent TUs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--gcc',type=Path)
    p.add_argument('--jobs',type=int,default=4)
    p.add_argument('--baseline',action='store_true')
    p.add_argument('--all-profiles',action='store_true')
    a=p.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX'])
    gcc=a.gcc or prefix/'bin/pdp10-dec-none-gcc'
    tmp=Path(os.environ.get('TMPDIR') or str(Path.home()/'tmp'));tmp.mkdir(parents=True,exist_ok=True)
    w=Path(tempfile.mkdtemp(prefix='gcc-alias-storage-v190.',dir=tmp));print('Evidence:',w,flush=True)
    sources=[ROOT/'tests/semantic/regression'/('gcc-pdp6-alias-storage-units'+s+'-v190.c') for s in ('','-peer')]
    opts=('0','1','2','s')
    profiles=[(bits,arch) for bits in (71,72) for arch in ('base','pdp6')] if a.all_profiles else [(71,'pdp6')]
    if a.baseline and a.all_profiles:
        p.error('--baseline covers the originally reproduced native71 PDP-6 cells')
    for bits,arch in profiles:
        for opt in opts:
            for i,s in enumerate(sources):
                subprocess.run([gcc,'-std=gnu99','-march='+arch,'-mlong-long-%dbit'%bits,'-O'+opt,'-S',s,'-o',w/('%d-%s-O%s-%d.s'%(bits,arch,opt,i))],check=True)
    def run(job):
        bits,arch,opt,emu=job;d=w/('%d-%s-O%s-%s'%job);d.mkdir()
        mode='step' if emu=='aap' else 'go'
        expected='011' if a.baseline and opt in ('1','s') else '0'
        cmd=[prefix/'bin/p10run','--machine','pdp6','--emulator',emu,'--mode','deposit','--exec-mode',mode,'--step-limit','15000000','--timeout','120','--gcc-extra','-mlong-long-%dbit'%bits,'--workdir',d/'run','--name','alias_v190','--expect','__test_exit='+expected,ROOT/'support/crt0-upstream-v1.s',w/('%d-%s-O%s-0.s'%(bits,arch,opt)),w/('%d-%s-O%s-1.s'%(bits,arch,opt))]
        with (d/'run.log').open('w') as log:
            rc=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT).returncode
        return job,rc==0
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        result=list(ex.map(run,[(bits,arch,opt,emu) for bits,arch in profiles for opt in opts for emu in ('simh','aap')]))
    for job,ok in result: print(*job,'PASS' if ok else 'FAIL')
    return int(not all(ok for _,ok in result))

if __name__=='__main__':raise SystemExit(main())
