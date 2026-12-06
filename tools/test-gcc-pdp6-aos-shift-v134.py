#!/usr/bin/env python3
"""Qualify the clamp repair and unsigned host shift-mask arithmetic.

Run the full clamp matrix, existing live-result update guards, and
independent physical-word wide-shift oracles on the private candidate.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('old-prefix','prefix','work'):p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args();prefix=a.prefix.resolve();old=a.old_prefix.resolve();work=a.work.resolve();work.mkdir(parents=True,exist_ok=False)
    cc1=lambda p:p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    prior=json.loads((ROOT/'manifests/PDP6-GCC-REPACK-REBASE-20261204-V133.json').read_text())
    if sha(cc1(old))!=prior['cc1_sha256'] or sha(cc1(old))==sha(cc1(prefix)):raise ValueError('wrong compiler pair')
    support=[ROOT/'support'/n for n in ('crt0.s','crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]
    reg=ROOT/'tests/semantic/regression';generator=ROOT/'tools/test-gcc-shift72-v24.py';raw=work/'shift72-v134.c';raw.write_text(runpy.run_path(str(generator))['source'](),encoding='ascii')
    cases=[('clamp',reg/'gcc-pdp6-aos-clamp-v134.c',b,False) for b in (71,72)]+[('preinc',reg/'gcc-pdp6-preinc-v9.c',b,True) for b in (71,72)]+[('shift71',reg/'gcc-wide-shift-rotate-v1.c',71,False),('shift72',raw,72,True)]
    def run(task):
        (name,src,bits,owns),arch,opt=task;d=work/('%s-%d-%s-%s'%(name,bits,arch,opt));d.mkdir();asm=d/'test-v134.s';abi='-mlong-long-%dbit'%bits;env=dict(os.environ,PDP10_PREFIX=str(prefix));r=dict(name=d.name,fixture=name,source_sha256=sha(src),status='FAIL',checks=[])
        with (d/'run.log').open('w') as log:
            try:
                for tag,pfx,out in (('after',prefix,asm),('before',old,d/'before-v134.s')):
                    subprocess.run([pfx/'bin/pdp10-dec-none-gcc','-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-march='+arch,abi,'-'+opt,'-S',src,'-o',out],env=dict(os.environ,PDP10_PREFIX=str(pfx)),stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
                    r[tag+'_sha256']=sha(out)
                r['identical']=r['before_sha256']==r['after_sha256'];r['aos_sos']=len(re.findall(r'(?mi)^\s*(?:aos|sos)[a-z]*\s',asm.read_text()))
                for emu in ('aap','simh'):
                    subprocess.run([prefix/'bin/p10run','--machine','pdp6','--emulator',emu,'--gcc-extra',abi,'--gcc-extra','-march='+arch,'--mode','deposit','--exec-mode','step','--step-limit','10000000','--timeout','45','--workdir',d/emu,'--name','aos-shift-v134','--expect','__test_exit=0','--expect','fail_id=0',support[0 if owns else 1],asm,*support[2:]],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
                    r['checks'].append(emu)
                r['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired,ValueError) as exc:r['error']=str(exc)
        print(d.name,r['status'],'same' if r.get('identical') else 'different',flush=True);return r
    tasks=list(itertools.product(cases,('base','pdp6'),('O0','O1','O2','Os')))
    with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(run,tasks))
    tools={tag:{p.name:sha(p) for p in [cc1(pfx)]+[pfx/'bin'/n for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','dlink','p10run','pdp6','pdp6-aap','pdp6-aap-batch-v1')]} for tag,pfx in (('before',old),('after',prefix))}
    evidence=dict(schema='gcc-pdp6-aos-shift-v134',tool_sha256=tools,test_sha256=sha(Path(__file__)),generator_sha256=sha(generator),support_sha256={p.name:sha(p) for p in support},results=results)
    with (work/'results-v134.json').open('x',encoding='ascii') as f:json.dump(evidence,f,indent=2,sort_keys=True);f.write('\n')
    print('%d/%d cells; %d guest checks'%(sum(r['status']=='PASS' for r in results),len(results),sum(len(r['checks']) for r in results)),flush=True)
    return 0 if all(r['status']=='PASS' for r in results) else 1


if __name__=='__main__':raise SystemExit(main())
