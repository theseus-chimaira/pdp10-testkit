#!/usr/bin/env python3
"""Matched-control footprint and nominal AAP timing for v69 prototypes.

Use the same 54-bit-representable signed inputs for both precisions.
Compare the full 62-bit result against the selected portable libgcc
member as well. Include callee-save and call/return, no physical timing
claim; report linked resident words and independently assembled helper
words (including literal pools).
"""
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location('rounded_v69',Path(__file__).with_name('test-pdp6-df-rounded-v69.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
MODEL='33c65aac396d2b00949e34906201e53764a90eca5f1edbf8d2542101bd367593'


def cases(p):
    n=1<<53; hi=(1<<54)-1
    pairs=[((n,129,0),(n,129,0)),((n+1,129,0),(n+3,129,1)),
           ((hi,129,0),(hi,129,0)),((hi,150,1),(n+1,110,1)),
           ((n+3,90,1),(hi,140,0)),((n+12345,128,0),(hi-123,128,0)),
           ((3*n//2,129,0),(n+456789,129,1)),((n+87654321,170,1),(n+1234,140,1)),
           ((n+123456789,129,0),(n+987654321,129,0)),((hi-1,129,1),(hi-2,129,0)),
           ((n+1,129,1),(hi,129,1)),((n+0x100000,129,0),(n+0x300000,129,0))]
    return [tuple((a<<(p-54),e,s) for a,e,s in pair) for pair in pairs]


def run(prefix,work,source,labels,want):
    run_dir=work/'run'; cmd=[prefix/'bin/p10run','--machine','pdp6','--emulator','aap','--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','40','--workdir',run_dir,'--name','guest']
    for label,v in zip(labels,want):
        cmd+=['--expect','%s=%012o'%(label,v)]
    env=dict(os.environ,P10PERF_AAP_V2='1')
    cp=subprocess.run([*cmd,source],env=env,capture_output=True,text=True,timeout=60)
    (work/'run-v70.log').write_text(cp.stdout+cp.stderr)
    if cp.returncode:
        raise RuntimeError(cp.stdout+cp.stderr)
    report=(run_dir/'guest.report.txt').read_text(); assert 'result=PASS' in report and 'termination=HALT' in report
    found=re.findall(r'^P10PERF_V2 ([0-9a-f]{64}) (\d+) (\d+)$',report,re.M); assert len(found)==1 and found[0][0]==MODEL and 'P10PERF_INVALID' not in report
    return tuple(map(int,found[0][1:]))


def main():
    prefix=Path(os.environ['PDP10_PREFIX']); tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='pdp6-df-profile-v70.',dir=tmp));print('Evidence:',work,flush=True)
    for op in ('mul','div'):
        for p in (54,62):
            ksrc=work/('%s-%d-kernel-v70.s'%(op,p)); kobj=ksrc.with_suffix('.dobj')
            ksrc.write_text('\n'.join(m.kernel(op,p))+'\n',encoding='ascii')
            subprocess.run([prefix/'bin/pdp10-dec-none-as','-c','-o',kobj,ksrc],check=True)
            head=subprocess.check_output([prefix/'bin/pdp10-objdump','-h',kobj],text=True).strip(); print(op,p,head,flush=True)
            vs=cases(p); results={}
            for kind in (('native','control','portable') if p==62 else ('native','control')):
                sub=work/('%s-%d-%s'%(op,p,kind));sub.mkdir(); src,labels,want=m.fixture(sub,op,p,vs)
                if kind!='native':
                    body=src.read_text(); a=body.index('.text\n.globl proto\nproto:');b=body.index('\n.data\n',a)
                    before=body[:a]; after=body[b:]; code=[]
                    if kind=='portable':
                        before=before.replace('pushj 017,proto','pushj 017,__%sdf3'%op)
                    else:
                        for i,(a1,b1) in enumerate(vs):
                            h,l=m.expected(op,a1,b1,p); name='control%d'%i
                            before=before.replace('pushj 017,proto','pushj 017,'+name,1)
                            code += [name+':',' move 1,[0%012o]'%h,' move 2,[0%012o]'%l,' popj 017,0']
                    src.write_text(before+'\n'.join(code)+after,encoding='ascii')
                results[kind]=run(prefix,sub,src,labels,want)
            # Matched-control difference plus its 3 instruction body and
            # the common direct PUSHJ, same convention as v42/v43.
            for kind in ('native','portable'):
                if kind in results:
                    n,t=results[kind]; cn,ct=results['control']; nc=len(vs)
                    ticks=t-ct+nc*(2*8471+10240+6670); ins=n-cn+4*nc
                    print(op,p,kind,'calls',nc,'instructions',ins,'ticks',ticks,'average',ticks//nc,flush=True)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
