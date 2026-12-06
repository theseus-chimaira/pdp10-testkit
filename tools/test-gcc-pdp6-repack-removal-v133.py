#!/usr/bin/env python3
"""Compare old/new assembly and execute retained aggregate-copy oracles.

If the old assembly differs, execute both versions independently. The
test is a bounded regression, not a proof of universal rewrite absence.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
FIXTURES=(('gcc-native-block-subobject-v60s',False),
          ('nested_struct_byte_copy_deep_more',True),
          ('gcc_struct_local_copy_min',True),('struct_array_call',True),
          ('gcc-native-register-record-v59b',False),
          ('gcc-pdp6-blt-crossover-v59',False),
          ('gcc-pdp6-aggregate-copy-v133',False))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('old-prefix','prefix','work'):p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args();work=a.work.resolve();work.mkdir(parents=True,exist_ok=False)
    prefixes={'before':a.old_prefix.resolve(),'after':a.prefix.resolve()}
    cc1=lambda p:p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    prior=json.loads((ROOT/'manifests/PDP6-GCC-POP-REBASE-20261204-V131.json').read_text())
    if sha(cc1(prefixes['before']))!=prior['cc1_sha256'] or sha(cc1(prefixes['after']))==prior['cc1_sha256']:raise ValueError('wrong compiler pair')
    support=[ROOT/'support'/n for n in ('crt0.s','crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]
    def run(task):
        (name,owns),bits,arch,opt=task;d=work/('%s-%d-%s-%s'%(name,bits,arch,opt));d.mkdir()
        fixture=ROOT/'tests/semantic/regression'/(name+'.c');abi='-mlong-long-%dbit'%bits;result=dict(name=d.name,fixture=name,source_sha256=sha(fixture),status='FAIL',checks=[],assembly={})
        with (d/'run.log').open('w') as log:
            try:
                for stage,prefix in prefixes.items():
                    s=d/stage;s.mkdir();src=s/fixture.name;src.write_bytes(fixture.read_bytes());asm=s/'test-v133.s'
                    env=dict(os.environ,PDP10_PREFIX=str(prefix));gcc=prefix/'bin/pdp10-dec-none-gcc'
                    subprocess.run([gcc,'-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-march='+arch,abi,'-'+opt,'-S',src.name,'-o',asm],cwd=s,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=40)
                    result['assembly'][stage]=dict(sha256=sha(asm),blt=len(re.findall(r'(?mi)^\s*blt\s',asm.read_text())))
                result['identical']=result['assembly']['before']==result['assembly']['after']
                for stage in ('after',) if result['identical'] else ('before','after'):
                    prefix=prefixes[stage];env=dict(os.environ,PDP10_PREFIX=str(prefix));s=d/stage
                    for emu in ('aap','simh'):
                        subprocess.run([prefix/'bin/p10run','--machine','pdp6','--emulator',emu,'--gcc-extra',abi,'--gcc-extra','-march='+arch,'--mode','deposit','--exec-mode','step','--step-limit','10000000','--timeout','30','--workdir',s/emu,'--name','repack-v133','--expect','__test_exit=0','--expect','fail_id=0',support[0 if owns else 1],s/'test-v133.s',*support[2:]],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=45)
                        result['checks'].append(dict(stage=stage,emulator=emu,status='PASS'))
                result['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired,ValueError) as exc:result['error']=str(exc)
        print(d.name,result['status'],'same' if result.get('identical') else 'different',flush=True);return result
    tasks=list(itertools.product(FIXTURES,(71,72),('base','pdp6'),('O0','O2','Os')))
    with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(run,tasks))
    tools={stage:{p.name:sha(p) for p in [cc1(prefix)]+[prefix/'bin'/n for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','dlink','p10run','pdp6','pdp6-aap','pdp6-aap-batch-v1')]} for stage,prefix in prefixes.items()}
    evidence=dict(schema='gcc-pdp6-repack-removal-v133',tool_sha256=tools,test_sha256=sha(Path(__file__)),support_sha256={p.name:sha(p) for p in support},results=results)
    with (work/'results-v133.json').open('x',encoding='ascii') as f:json.dump(evidence,f,indent=2,sort_keys=True);f.write('\n')
    print('%d/%d cells; %d identical assembly; %d guest checks'%(sum(r['status']=='PASS' for r in results),len(results),sum(r.get('identical',False) for r in results),sum(len(r['checks']) for r in results)),flush=True)
    return 0 if all(r['status']=='PASS' for r in results) else 1


if __name__=='__main__':raise SystemExit(main())
