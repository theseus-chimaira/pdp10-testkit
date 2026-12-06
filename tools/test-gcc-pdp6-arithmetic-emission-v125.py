#!/usr/bin/env python3
"""Focused Task G arithmetic guard replay; no cross-CPU sweep.

Reuse the existing independent host-integer oracles and run the actual
staged compiler with both PDP-6 architecture profiles and integer ABIs.
Keep the generated assembly, guest logs and exact tool/source identities.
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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--prefix',type=Path,required=True)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=4)
    args=ap.parse_args();prefix=args.prefix.resolve();work=args.work.resolve()
    work.mkdir(parents=True,exist_ok=False)
    env=dict(os.environ,PDP10_PREFIX=str(prefix));gcc=prefix/'bin/pdp10-dec-none-gcc';runner=prefix/'bin/p10run'
    cc1=Path(subprocess.check_output([gcc,'-print-prog-name=cc1'],text=True,env=env).strip())
    manifest=json.loads((ROOT/'manifests/PDP6-GCC-EMISSION-20261204-V123.json').read_text())
    if sha(cc1)!=manifest['cc1_sha256']:
        raise ValueError('not the V123 staged compiler')
    if sha(prefix/'bin/pdp10-dec-none-as')!=manifest['assembler_sha256']:
        raise ValueError('not the V123 staged assembler')
    fixtures=[];sources=[]
    for name in ('gcc-wide-carry-v60v','gcc-wide-shift-rotate-v1'):
        p=ROOT/'tests/semantic/regression'/(name+'.c')
        fixtures.append((name,71,p,ROOT/'support/crt0-upstream-v1.s'));sources.append(p)
    for name,tool in (('arith72-v35','test-gcc-arith72-v35.py'),('shift72-v24','test-gcc-shift72-v24.py')):
        gen=HERE/tool;src=work/(name+'-v125.c');src.write_text(runpy.run_path(str(gen))['source'](),encoding='ascii')
        fixtures.append((name,72,src,ROOT/'support/crt0.s'));sources.append(gen)
    support=[ROOT/'support'/x for x in ('crt0-upstream-v1.s','crt0.s','exit-v1.s','abort-v1.s')]
    def run(task):
        (name,bits,src,crt),arch,emu=task
        key='%s-%s-%s-O2'%(name,arch,emu);d=work/key;d.mkdir();asm=d/'test-v125.s';abi='-mlong-long-%dbit'%bits
        result=dict(name=key,bits=bits,arch=arch,emulator=emu,source_sha256=sha(src))
        with (d/'run-v125.log').open('w') as log:
            try:
                subprocess.run([gcc,'-march='+arch,abi,'-O2','-S',src,'-o',asm],env=env,stdout=log,stderr=subprocess.STDOUT,timeout=40,check=True)
                result['assembly_sha256']=sha(asm)
                subprocess.run([runner,'--machine','pdp6','--emulator',emu,'--gcc-extra',abi,'--gcc-extra','-march='+arch,
                                '--mode','deposit','--exec-mode','step','--step-limit','10000000','--timeout','45',
                                '--workdir',d/'run','--name','guest-v125','--expect','__test_exit=0','--expect','fail_id=0',
                                crt,asm,ROOT/'support/exit-v1.s',ROOT/'support/abort-v1.s'],env=env,stdout=log,stderr=subprocess.STDOUT,timeout=60,check=True)
                result['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as exc:
                result['status']='FAIL';result['error']=type(exc).__name__
        print(key,result['status'],flush=True)
        return result
    tasks=list(itertools.product(fixtures,('base','pdp6'),('aap','simh')))
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results=list(pool.map(run,tasks))
    tools=[cc1,gcc,runner,prefix/'bin/pdp10-dec-none-as',prefix/'bin/pdp6',prefix/'bin/pdp6-aap',prefix/'bin/pdp6-aap-batch-v1']
    evidence=dict(schema='gcc-pdp6-arithmetic-replay-v125',tool_sha256={p.name:sha(p) for p in tools},source_sha256={str(p.relative_to(ROOT)):sha(p) for p in sources+support+[Path(__file__).resolve()]},results=results)
    with (work/'results-v125.json').open('x',encoding='ascii') as f:json.dump(evidence,f,indent=2,sort_keys=True);f.write('\n')
    count=sum(x['status']=='PASS' for x in results);print('%d/%d focused guest cells PASS'%(count,len(results)),flush=True)
    return 0 if count==len(results) else 1


if __name__=='__main__':raise SystemExit(main())
