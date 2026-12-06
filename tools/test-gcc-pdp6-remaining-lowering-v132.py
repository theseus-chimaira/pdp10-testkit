#!/usr/bin/env python3
"""Bounded replay of arithmetic, FP, frame/call and block guards on v131.

Reuses existing physical-word and independent integer oracles. These
tests are not assertions of execution coverage of each MD constructor.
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

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent

# Fixture, applicable ABIs, owned __test_exit, observable fail_id.
FIXTURES=(('gcc-wide-carry-v60v',(71,),False,True),
          ('gcc-wide-shift-rotate-v1',(71,),False,True),
          ('gcc-pdp6-price-divide-v2',(71,72),True,True),
          ('gcc-unsigned-divisor-one-v59x',(71,72),False,True),
          ('gcc-pdp6-wide-memory-v11',(71,),True,True),
          ('gcc-float-canonical-conversions-v45b',(71,72),False,False),
          ('gcc-pdp6-blt-crossover-v59',(71,72),False,True),
          ('gcc-split-sibcall-v60u',(71,72),False,True),
          ('gcc-addressed-stack-parm-v60m',(71,72),False,True))
GENERATORS=(('arith72-v35','test-gcc-arith72-v35.py'),('shift72-v24','test-gcc-shift72-v24.py'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prefix',type=Path,required=True);p.add_argument('--work',type=Path,required=True)
    p.add_argument('--jobs',type=int,default=4)
    a=p.parse_args();prefix=a.prefix.resolve();work=a.work.resolve();work.mkdir(parents=True,exist_ok=False)
    env=dict(os.environ,PDP10_PREFIX=str(prefix));gcc=prefix/'bin/pdp10-dec-none-gcc';runner=prefix/'bin/p10run'
    cc1=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';parent=json.loads((ROOT/'manifests/PDP6-GCC-POP-REBASE-20261204-V131.json').read_text())
    if sha(cc1)!=parent['cc1_sha256']:raise ValueError('not v131 compiler')
    cases=[];sources=[]
    for name,bits,owns,fail in FIXTURES:
        src=ROOT/'tests/semantic/regression'/(name+'.c');sources.append(src)
        cases.extend((name,b,src,owns,fail) for b in bits)
    for name,tool in GENERATORS:
        gen=HERE/tool;src=work/(name+'-v132.c');src.write_text(runpy.run_path(str(gen))['source'](),encoding='ascii');sources.append(gen)
        cases.append((name,72,src,True,True))
    support=[ROOT/'support'/n for n in ('crt0.s','crt0-upstream-v1.s','exit-v1.s','abort-v1.s','gcc/insns.h','common/raw72.h')]
    def run(task):
        (name,bits,src,owns,fail),arch,opt=task;d=work/('%s-%d-%s-%s'%(name,bits,arch,opt));d.mkdir();asm=d/'test-v132.s';abi='-mlong-long-%dbit'%bits
        r=dict(name=d.name,fixture=name,bits=bits,arch=arch,opt=opt,source_sha256=sha(src),status='FAIL',checks=[])
        with (d/'run.log').open('w') as log:
            try:
                subprocess.run([gcc,'-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-march='+arch,abi,'-'+opt,'-S',src,'-o',asm],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=40)
                r['assembly_sha256']=sha(asm)
                for emu in ('aap','simh'):
                    cmd=[runner,'--machine','pdp6','--emulator',emu,'--gcc-extra','-march='+arch,'--gcc-extra',abi,'--mode','deposit','--exec-mode','step','--step-limit','10000000','--timeout','45','--workdir',d/emu,'--name','lower-v132','--expect','__test_exit=0']
                    if fail:cmd+=['--expect','fail_id=0']
                    subprocess.run(cmd+[support[0 if owns else 1],asm,support[2],support[3]],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
                    r['checks'].append(emu)
                r['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as exc:r['error']=str(exc)
        print(d.name,r['status'],flush=True);return r
    tasks=list(itertools.product(cases,('base','pdp6'),('O2','Os')))
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:results=list(pool.map(run,tasks))
    tools=[cc1]+[prefix/'bin'/n for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','dlink','p10run','pdp6','pdp6-aap','pdp6-aap-batch-v1')]
    evidence=dict(schema='gcc-pdp6-remaining-lowering-replay-v132',tool_sha256={p.name:sha(p) for p in tools},source_sha256={str(p.relative_to(ROOT)):sha(p) for p in sources+support+[Path(__file__).resolve()]},results=results)
    (work/'results-v132.json').write_text(json.dumps(evidence,indent=2,sort_keys=True)+'\n',encoding='ascii')
    count=sum(r['status']=='PASS' for r in results);print('%d/%d compiler cells; %d guest checks'%(count,len(results),sum(len(r['checks']) for r in results)),flush=True)
    return 0 if count==len(results) else 1


if __name__=='__main__':raise SystemExit(main())
