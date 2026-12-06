#!/usr/bin/env python3
"""Replay dynamic allocation and sibling-call stack guards on v131.

Require actual runtime stack-adjust or sibling-call RTL. These are
positive supported-C cases, not a signed raw ADJSP domain test.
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
FIXTURES=(('vla','gcc-nested-vla-record-argument-v1.c'),('sibling','gcc-split-sibcall-v60u.c'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prefix',type=Path,required=True);p.add_argument('--work',type=Path,required=True)
    a=p.parse_args();prefix=a.prefix.resolve();work=a.work.resolve();work.mkdir(parents=True,exist_ok=False)
    cc1=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';prior=json.loads((ROOT/'manifests/PDP6-GCC-POP-REBASE-20261204-V131.json').read_text())
    if sha(cc1)!=prior['cc1_sha256']:raise ValueError('not v131 compiler')
    env=dict(os.environ,PDP10_PREFIX=str(prefix));gcc=prefix/'bin/pdp10-dec-none-gcc';runner=prefix/'bin/p10run'
    support=[ROOT/'support'/n for n in ('crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]
    def run(task):
        (kind,filename),bits,arch,opt=task;name='%s-%d-%s-%s'%(kind,bits,arch,opt);d=work/name;d.mkdir()
        fixture=ROOT/'tests/semantic/regression'/filename;src=d/filename;src.write_bytes(fixture.read_bytes());asm=d/'stack-v132.s'
        abi='-mlong-long-%dbit'%bits;result=dict(name=name,fixture=filename,source_sha256=sha(fixture),status='FAIL',checks=[])
        with (d/'run.log').open('w') as log:
            try:
                subprocess.run([gcc,'-march='+arch,abi,'-'+opt,'-da','-S',src.name,'-o',asm],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=40)
                dumps=list(d.glob('*.mach'))
                if len(dumps)!=1:raise ValueError('missing final machine RTL')
                rtl=dumps[0].read_text();counts=dict(dynamic_adjust=rtl.count('{ADJSP_noKL10up_reg}'),constant_adjust=rtl.count('{ADJSP_noKL10up_const}'),sibling_call=len(re.findall(r'(?m)^\(call_insn/j\b',rtl)))
                if kind=='vla' and not counts['dynamic_adjust']:raise ValueError('runtime stack adjustment not selected')
                if kind=='sibling' and opt=='O2' and not counts['sibling_call']:raise ValueError('O2 sibling call not selected')
                result.update(counts=counts,rtl_sha256=sha(dumps[0]),assembly_sha256=sha(asm))
                for emu in ('aap','simh'):
                    subprocess.run([runner,'--machine','pdp6','--emulator',emu,'--gcc-extra',abi,'--gcc-extra','-march='+arch,
                                    '--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','20','--workdir',d/emu,
                                    '--name','stack-v132','--expect','__test_exit=0','--expect','fail_id=0',support[0],asm,*support[1:]],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=35)
                    result['checks'].append(emu)
                result['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired,ValueError) as exc:result['error']=str(exc)
        print(name,result['status'],result.get('error',''),flush=True);return result
    tasks=list(itertools.product(FIXTURES,(71,72),('base','pdp6'),('O2','Os')))
    with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(run,tasks))
    tools=[cc1]+[prefix/'bin'/n for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','dlink','p10run','pdp6','pdp6-aap','pdp6-aap-batch-v1')]
    native=prefix/'lib/libc.a';raw=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/raw72/freestanding/libp10c-v2.a'
    evidence=dict(schema='gcc-pdp6-stack-lowering-v132',tool_sha256={p.name:sha(p) for p in tools},test_sha256=sha(Path(__file__)),support_sha256={p.name:sha(p) for p in support},libc_sha256={'native71':sha(native),'raw72':sha(raw)},results=results)
    with (work/'results-v132.json').open('x',encoding='ascii') as f:json.dump(evidence,f,indent=2,sort_keys=True);f.write('\n')
    print('%d/%d configurations; %d guest checks'%(sum(r['status']=='PASS' for r in results),len(results),sum(len(r['checks']) for r in results)),flush=True)
    return 0 if all(r['status']=='PASS' for r in results) else 1


if __name__=='__main__':raise SystemExit(main())
