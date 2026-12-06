#!/usr/bin/env python3
"""Additional v128 C reachability replay, both integer ABIs.

Reuse the packed16 witness and check the packed32 constant-pointer
path. Require that the raw signed dynamic emitter is actually present.
The original v128 native71 packed16 replay is not repeated here.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prefix',type=Path,required=True)
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--jobs',type=int,default=4)
    a=p.parse_args();prefix=a.prefix.resolve();work=a.work.resolve();work.mkdir(parents=True,exist_ok=False)
    env=dict(os.environ,PDP10_PREFIX=str(prefix));gcc=prefix/'bin/pdp10-dec-none-gcc';runner=prefix/'bin/p10run'
    cc1=Path(subprocess.check_output([gcc,'-print-prog-name=cc1'],text=True,env=env).strip())
    fixtures=[ROOT/'tests/semantic/regression'/n for n in ('gcc-packed-logical-adjbp-signed-v128.c','gcc-packed-logical-adjbp-exact32-v128.c')]
    support=[ROOT/'support'/n for n in ('crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]
    def run(task):
        src,bits,arch,emu,opt=task;name='%s-%d-%s-%s-%s'%(src.stem,bits,arch,emu,opt)
        d=work/name;d.mkdir();asm=d/'test-v128.s';abi='-mlong-long-%dbit'%bits;result=dict(name=name,status='FAIL')
        with (d/'run.log').open('w') as log:
            try:
                subprocess.run([gcc,'-march='+arch,abi,'-'+opt,'-S',src,'-o',asm],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=30)
                if 'jumpg 0,.+30' not in asm.read_text():raise ValueError('missing raw signed adjustment')
                result['assembly_sha256']=sha(asm)
                subprocess.run([runner,'--machine','pdp6','--emulator',emu,'--gcc-extra',abi,'--gcc-extra','-march='+arch,
                                '--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','20','--workdir',d/'run',
                                '--name','signed-adjust-v128','--expect','__test_exit=0','--expect','fail_id=0',support[0],asm,*support[1:]],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=35)
                result['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired,ValueError) as exc:result['error']=str(exc)
        print(name,result['status'],flush=True);return result
    tasks=[t for t in itertools.product(fixtures,(71,72),('base','pdp6'),('aap','simh'),('O0','O2','Os')) if not(t[0]==fixtures[0] and t[1]==71)]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:results=list(pool.map(run,tasks))
    tools=[cc1]+[prefix/'bin'/n for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','dlink','p10run','pdp6','pdp6-aap','pdp6-aap-batch-v1')]
    evidence=dict(schema='gcc-pdp6-signed-adjbp-abi-v128',tool_sha256={p.name:sha(p) for p in tools},source_sha256={str(p.relative_to(ROOT)):sha(p) for p in fixtures+support+[Path(__file__).resolve()]},results=results)
    with (work/'results-v128.json').open('x',encoding='ascii') as f:json.dump(evidence,f,indent=2,sort_keys=True);f.write('\n')
    count=sum(x['status']=='PASS' for x in results);print('%d/%d additional cells PASS'%(count,len(results)),flush=True)
    return 0 if count==len(results) else 1


if __name__=='__main__':raise SystemExit(main())
