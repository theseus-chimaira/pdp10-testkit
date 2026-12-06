#!/usr/bin/env python3
"""Run the multiword-member address regression and adjacent v61d guards."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
TESTS=('gcc-multiword-member-offset-v72.c','gcc-null-member-offset-v61d.c')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--jobs',type=int,default=4)
    ap.add_argument('--new-only',action='store_true')
    args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve(); gcc=prefix/'bin/pdp10-dec-none-gcc'
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp'); tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-multiword-member-v72.',dir=tmp));print('Evidence:',work,flush=True)
    targets=(('pdp6','base','aap'),('pdp6','pdp6','aap'),('pdp6','pdp6','simh'),('ka10','ka10','simh'),('ki10','ki10','simh'),('ks10','ks10','simh'))
    tasks=[(test,machine,arch,backend,bits,opt) for test in (TESTS[:1] if args.new_only else TESTS)
           for machine,arch,backend in targets for bits in (71,72) for opt in ('0','1','2','s')]
    def run(task):
        test,machine,arch,backend,bits,opt=task
        sub=work/('%s-%s-%s-%d-O%s'%(Path(test).stem,arch,backend,bits,opt));sub.mkdir()
        asm=sub/'guest-v72.s';abi='-mlong-long-%dbit'%bits;env=dict(os.environ,PDP10_PREFIX=str(prefix))
        with (sub/'compile-v72.log').open('w') as log:
            p=subprocess.run([gcc,'-march='+arch,abi,'-O'+opt,'-S',ROOT/'tests/semantic/regression'/test,'-o',asm],env=env,stdout=log,stderr=subprocess.STDOUT,timeout=60)
        if p.returncode:
            print('FAIL compile',task,sub,flush=True);return False
        with (sub/'run-v72.log').open('w') as log:
            p=subprocess.run([prefix/'bin/p10run','--machine',machine,'--emulator',backend,'--mode','deposit','--exec-mode','step','--step-limit','100000','--timeout','40','--gcc-extra',abi,'--workdir',sub/'run','--name','guest','--expect','__test_exit=0','--expect','fail_id=0',ROOT/'support/crt0-upstream-v1.s',asm],env=env,stdout=log,stderr=subprocess.STDOUT,timeout=60)
        if p.returncode:
            print('FAIL guest',task,sub,flush=True);return False
        return True
    with ThreadPoolExecutor(max_workers=args.jobs) as ex: results=list(ex.map(run,tasks))
    for test in TESTS:
        group=[ok for task,ok in zip(tasks,results) if task[0]==test]
        if group:print(test, sum(group),'/',len(group),'PASS',flush=True)
    return int(not all(results))


if __name__=='__main__':
    raise SystemExit(main())
