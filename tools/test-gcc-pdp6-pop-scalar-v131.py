#!/usr/bin/env python3
"""Reproduce invalid scalar POP combines and qualify their removal.

Old-compiler cases require the actual bad final pattern and expected
guest failure. New-compiler cases require ordinary scalar loads and
decrements, no general-register POP, and a genuine stack POP guard.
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
FIXTURE=ROOT/'tests/semantic/regression/gcc-pdp6-pop-scalar-decrement-v131.c'
STACK=ROOT/'tests/semantic/regression/gcc-packed-pointer-words-v60c.c'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('old-prefix','prefix','work'):p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args();work=a.work.resolve();work.mkdir(parents=True,exist_ok=False)
    old=a.old_prefix.resolve();new=a.prefix.resolve()
    cc1=lambda prefix:prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    control=json.loads((ROOT/'manifests/PDP6-GCC-CONTROL-EMISSION-20261204-V128.json').read_text())
    if sha(cc1(old))!=control['cc1_sha256']:raise ValueError('wrong old compiler')
    if sha(cc1(old))==sha(cc1(new)):raise ValueError('unchanged compiler')
    support=[ROOT/'support'/n for n in ('crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]
    def run(task):
        mode,bits,arch,opt,case=task;prefix=old if mode=='old' else new
        name='%s-%d-%s-%s-%d'%task;d=work/name;d.mkdir();fixture=STACK if mode=='stack' else FIXTURE;src=d/fixture.name;src.write_bytes(fixture.read_bytes());asm=d/'test-v131.s'
        env=dict(os.environ,PDP10_PREFIX=str(prefix));abi='-mlong-long-%dbit'%bits;r=dict(name=name,status='FAIL',checks=[])
        with (d/'run.log').open('w') as log:
            try:
                subprocess.run([prefix/'bin/pdp10-dec-none-gcc','-march='+arch,abi,'-'+opt,'-DPOP_CASE=%d'%case,'-da','-S',src.name,'-o',asm],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=40)
                dumps=list(d.glob('*.mach'))
                if len(dumps)!=1:raise ValueError('missing final RTL dump')
                text=asm.read_text();rtl=dumps[0].read_text();pops=re.findall(r'(?mi)^\s*pop\s+(0?[0-7]+),',text)
                nons=[ac for ac in pops if int(ac,8)!=0o17]
                r.update(assembly_sha256=sha(asm),rtl_sha256=sha(dumps[0]),general_pop=len(nons),stack_pop=len(pops)-len(nons))
                if mode=='old':
                    pattern='*popsf_combine' if case==2 else '*popsi_combine'
                    if not nons or '{'+pattern+'}' not in rtl:raise ValueError('old bad pattern not reproduced')
                elif nons or 'popsi_combine' in rtl or 'popsf_combine' in rtl:
                    raise ValueError('invalid scalar POP remains')
                if mode=='stack' and not r['stack_pop']:
                    raise ValueError('stack POP guard did not exercise POP 17')
                for emu in ('aap','simh'):
                    expect=case if mode=='old' else 0
                    subprocess.run([prefix/'bin/p10run','--machine','pdp6','--emulator',emu,'--gcc-extra',abi,'--gcc-extra','-march='+arch,'--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','20','--workdir',d/emu,'--name','pop-v131','--expect','__test_exit=%d'%(1 if expect else 0),'--expect','fail_id=%d'%expect,support[0],asm,*support[1:]],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=35)
                    r['checks'].append(emu)
                r['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired,ValueError) as exc:r['error']=str(exc)
        print(name,r['status'],r.get('error',''),flush=True);return r
    tasks=[('old',71,'pdp6','Os',i) for i in (1,2,3)]+list(itertools.product(('new',),(71,72),('base','pdp6'),('O0','O1','O2','Os'),(0,)))+list(itertools.product(('stack',),(71,),('base','pdp6'),('Os',),(0,)))
    with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(run,tasks))
    tools=lambda prefix:{n:sha(prefix/'bin'/n) for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','dlink','p10run','pdp6','pdp6-aap','pdp6-aap-batch-v1')}
    evidence=dict(schema='gcc-pdp6-pop-scalar-v131',old_cc1_sha256=sha(cc1(old)),cc1_sha256=sha(cc1(new)),old_tools_sha256=tools(old),tools_sha256=tools(new),fixture_sha256=sha(FIXTURE),stack_fixture_sha256=sha(STACK),test_sha256=sha(Path(__file__)),support_sha256={p.name:sha(p) for p in support},results=results)
    (work/'results-v131.json').write_text(json.dumps(evidence,indent=2,sort_keys=True)+'\n',encoding='ascii')
    print('%d/%d cells; %d guest checks'%(sum(r['status']=='PASS' for r in results),len(results),sum(len(r['checks']) for r in results)))
    return 0 if all(r['status']=='PASS' for r in results) else 1


if __name__=='__main__':raise SystemExit(main())
