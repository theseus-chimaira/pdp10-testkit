#!/usr/bin/env python3
"""Focused replay of existing packed-field and pointer oracles on v128."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
# Fixtures defining __test_exit must use the matching startup, not the
# upstream startup which owns that symbol itself.
FIXTURES=(('gcc-pdp6-packed-convert-v27','crt0.s',True),
          ('pdp10-packed-byvalue-field-extract-v26','crt0.s',False),
          ('gcc-indexed-bitfield-words-v59z','crt0-upstream-v1.s',True),
          ('gcc-packed-pointer-words-v60c','crt0-upstream-v1.s',True),
          ('pdp10-short16-pointer-scaling-v18','crt0.s',False))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prefix',type=Path,required=True)
    p.add_argument('--work',type=Path,required=True)
    a=p.parse_args();prefix=a.prefix.resolve();work=a.work.resolve();work.mkdir(parents=True,exist_ok=False)
    env=dict(os.environ,PDP10_PREFIX=str(prefix));gcc=prefix/'bin/pdp10-dec-none-gcc';runner=prefix/'bin/p10run'
    cc1=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    parent=json.loads((ROOT/'manifests/PDP6-GCC-CONTROL-EMISSION-20261204-V128.json').read_text())
    if sha(cc1)!=parent['cc1_sha256']:raise ValueError('not v128 compiler')
    def run(task):
        (name,crt,fail),arch,opt=task;d=work/('%s-%s-%s'%(name,arch,opt));d.mkdir()
        src=ROOT/'tests/semantic/regression'/(name+'.c');asm=d/'test-v130.s';abi='-mlong-long-71bit'
        r=dict(name=d.name,fixture=name,source_sha256=sha(src),status='FAIL',checks=[])
        with (d/'run.log').open('w') as log:
            try:
                subprocess.run([gcc,'-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-march='+arch,abi,'-'+opt,'-S',src,'-o',asm],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=40)
                r['assembly_sha256']=sha(asm)
                for emu in ('aap','simh'):
                    cmd=[runner,'--machine','pdp6','--emulator',emu,'--gcc-extra','-march='+arch,'--gcc-extra',abi,'--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','30','--workdir',d/emu,'--name','move-v130','--expect','__test_exit=0']
                    if fail:cmd+=['--expect','fail_id=0']
                    subprocess.run(cmd+[ROOT/'support'/crt,asm,ROOT/'support/exit-v1.s',ROOT/'support/abort-v1.s'],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=45)
                    r['checks'].append(emu)
                r['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as exc:r['error']=str(exc)
        print(d.name,r['status'],flush=True);return r
    tasks=list(itertools.product(FIXTURES,('base','pdp6'),('O0','O2','Os')))
    with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(run,tasks))
    tools=[cc1]+[prefix/'bin'/n for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','dlink','p10run','pdp6','pdp6-aap','pdp6-aap-batch-v1')]
    support=[ROOT/'support'/n for n in ('crt0.s','crt0-upstream-v1.s','exit-v1.s','abort-v1.s','gcc/insns.h','common/raw72.h')]
    evidence=dict(schema='gcc-pdp6-movement-replay-v130',test_sha256=sha(Path(__file__)),tool_sha256={p.name:sha(p) for p in tools},support_sha256={str(p.relative_to(ROOT)):sha(p) for p in support},abi='native71',results=results)
    (work/'results-v130.json').write_text(json.dumps(evidence,indent=2,sort_keys=True)+'\n',encoding='ascii')
    count=sum(r['status']=='PASS' for r in results);print('%d/%d compiler cells; %d guest checks'%(count,len(results),sum(len(r['checks']) for r in results)),flush=True)
    return 0 if count==len(results) else 1


if __name__=='__main__':raise SystemExit(main())
