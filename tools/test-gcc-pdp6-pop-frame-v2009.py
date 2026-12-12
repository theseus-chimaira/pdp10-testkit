#!/usr/bin/env python3
"""Verify true compiler-generated POP frame restores, independently of
the scalar POP negative controls. Check the full 36-bit SP, callee-saved
ACs, return value, and actual frame PUSH/POP selection on both models.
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

ROOT = Path('/home/theseus/git/pdp10-testkit')
FIXTURE = ROOT/'tests/semantic/regression/gcc-pdp6-pop-frame-v132.c'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def caller():
    # AC10..16 are callee-saved. AC17 has a genuine pushdown pointer,
    # including a nonzero left-half count. Use independent full-word
    # sentinel values, rather than asking the compiler to check itself.
    acs = range(0o10,0o17)
    vals = {ac:0o123456700000+ac*0o10101 for ac in acs}
    lines = ['.text','.global main','.global clobber_v132','main:',
             ' move 0,17',' movem 0,saved_sp_v132']
    for ac in acs:
        lines += [' move %o,[0%o]'%(ac,vals[ac])]
    for n in range(1,5):
        lines += [' movei 1,%o'%n,' movem 1,fail_id',' pushj 17,frame%d_v132'%n,
                  ' caie 1,%o'%((1<<n)-1),' jrst failed_v132',
                  ' came 17,saved_sp_v132',' jrst failed_v132']
        for ac in acs:
            lines += [' came %o,[0%o]'%(ac,vals[ac]),' jrst failed_v132']
    lines += [' setzm fail_id',' setz 1,',' popj 17,','failed_v132:',
              ' movei 1,1',' movem 1,__test_exit',' jrst 4,0','clobber_v132:']
    for ac in range(8):
        lines += [' move %o,[0%o]'%(ac,0o765432100000+ac)]
    lines += [' popj 17,','.bss','.global fail_id','fail_id:','.block 1','saved_sp_v132:','.block 1']
    return '\n'.join(lines)+'\n'


def inspect(asm,rtl,opt,frame_pointer):
    results={}
    for n in range(1,5):
        m=re.search(r'(?m)^frame%d_v132:\s*\n(.*?)(?=^\s*\.globl\s+frame|\Z)'%n,asm,re.S)
        if m is None:raise ValueError('missing frame%d'%n)
        text=m[1]
        regs={op:[int(x,8) for x in re.findall(r'(?mi)^\s*'+op+r'\s+0?17,\s*(0?[0-7]+)\s*(?:;[^\n]*)?$',text)] for op in ('push','pop')}
        if regs['push']!=list(reversed(regs['pop'])):raise ValueError('unbalanced frame save/restore order')
        if any(ac not in range(0o10,0o17) for ac in regs['pop']):raise ValueError('not callee-saved AC')
        if opt=='Os' and not frame_pointer and len(regs['pop'])!=(n if n<=3 else 0):raise ValueError('size-mode frame selection changed')
        if opt in ('O1','O2') and not frame_pointer and len(regs['pop'])!=(n if n<=(2 if opt=='O2' else 1) else 0):raise ValueError('speed-mode frame selection changed')
        results[str(n)]=dict(push=regs['push'],pop=regs['pop'],blt=len(re.findall(r'(?mi)^\s*blt\s',text)))
    pops=re.findall(r'(?mi)^\s*pop\s+(0?[0-7]+),',asm)
    if any(int(ac,8)!=0o17 for ac in pops):raise ValueError('general-register POP remains')
    if rtl.count('{POP}')!=len(pops):raise ValueError('actual frame POP RTL/assembly mismatch')
    return results


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prefix',type=Path,required=True);p.add_argument('--work',type=Path,required=True)
    a=p.parse_args();prefix=a.prefix.resolve();work=a.work.resolve();work.mkdir(parents=True,exist_ok=False)
    cc1=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';prior=json.loads((ROOT/'manifests/PDP6-GCC-POP-REBASE-20261204-V131.json').read_text())
    if sha(cc1)!='8f70da334b47677c8a3b8978d8f4afc81b6e91f201f09e16ee0fd539a3c916d4':raise ValueError('not V2005 compiler')
    env=dict(os.environ,PDP10_PREFIX=str(prefix));gcc=prefix/'bin/pdp10-dec-none-gcc';runner=prefix/'bin/p10run'
    guard=work/'frame-caller-v132.s';guard.write_text(caller(),encoding='ascii')
    startup=ROOT/'support/crt0-upstream-v1.s'
    def run(task):
        bits,arch,opt,fp=task;name='%d-%s-%s-%s'%(bits,arch,opt,'fp' if fp else 'default');d=work/name;d.mkdir();src=d/FIXTURE.name;src.write_bytes(FIXTURE.read_bytes());asm=d/'frames-v132.s'
        abi='-mlong-long-%dbit'%bits;result=dict(name=name,status='FAIL',checks=[])
        with (d/'run.log').open('w') as log:
            try:
                flags=[gcc,'-march='+arch,abi,'-'+opt,'-da','-S',src.name,'-o',asm]
                if fp:flags.append('-fno-omit-frame-pointer')
                subprocess.run(flags,cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=40)
                dumps=list(d.glob('*.mach'))
                if len(dumps)!=1:raise ValueError('missing final RTL dump')
                result.update(frames=inspect(asm.read_text(),dumps[0].read_text(),opt,fp),assembly_sha256=sha(asm),rtl_sha256=sha(dumps[0]))
                for emu in ('aap','simh'):
                    subprocess.run([runner,'--machine','pdp6','--emulator',emu,'--gcc-extra',abi,'--gcc-extra','-march='+arch,
                                    '--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','20','--workdir',d/emu,
                                    '--name','frames-v132','--expect','__test_exit=0','--expect','fail_id=0',startup,guard,asm],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=35)
                    result['checks'].append(emu)
                result['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired,ValueError) as exc:result['error']=str(exc)
        print(name,result['status'],result.get('error',''),flush=True);return result
    tasks=list(itertools.product((71,72),('base','pdp6'),('O0','O1','O2','Os'),(False,)))+list(itertools.product((71,72),('base','pdp6'),('Os',),(True,)))
    with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(run,tasks))
    tools=[cc1]+[prefix/'bin'/n for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','dlink','p10run','pdp6','pdp6-aap','pdp6-aap-batch-v1')]
    evidence=dict(schema='gcc-pdp6-pop-frame-v2009',tool_sha256={p.name:sha(p) for p in tools},source_sha256=sha(FIXTURE),caller_sha256=sha(guard),startup_sha256=sha(startup),test_sha256=sha(Path(__file__)),results=results)
    with (work/'results-v2009.json').open('x',encoding='ascii') as f:json.dump(evidence,f,indent=2,sort_keys=True);f.write('\n')
    print('%d/%d configurations; %d guest checks'%(sum(r['status']=='PASS' for r in results),len(results),sum(len(r['checks']) for r in results)),flush=True)
    return 0 if all(r['status']=='PASS' for r in results) else 1


if __name__=='__main__':raise SystemExit(main())
