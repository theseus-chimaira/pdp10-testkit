#!/usr/bin/env python3
"""Matched native/portable archive footprint, stack writes and AAP V2 ticks.

Use the same twelve inputs and call-inclusive control convention as v70.
The stack is filled with a nonzero sentinel; report its highest changed
word, a lower bound on high water (a write of the sentinel is invisible).
No guest instrumentation executes inside the timed interval.
"""
import argparse
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
profile=runpy.run_path(str(ROOT/'tools/test-pdp6-df-profile-v70.py'))
m=profile['m']; MODEL=profile['MODEL']; SENTINEL=0o123456765432


def fixture(work,op,kind):
    vs=profile['cases'](62);src,labels,want=m.fixture(work,op,62,vs)
    body=src.read_text();a=body.index('.text\n.globl proto\nproto:');b=body.index('\n.data\n',a)
    before=body[:a];after=body[b:];code=[]
    if kind=='control':
        for i,(x,y) in enumerate(vs):
            h,l=m.expected(op,x,y,62);name='control%d'%i
            before=before.replace('pushj 017,proto','pushj 017,'+name,1)
            code += [name+':',' move 1,[0%012o]'%h,' move 2,[0%012o]'%l,' popj 017,0']
    else:
        before=before.replace('pushj 017,proto','pushj 017,__'+op+'df3')
    before=before.replace('0777760,,stack-1','0777600,,stack-1')
    assert after.endswith('stack: .word 0\n'+'.word 0\n'*15)
    stacklabels=['stack%d'%i for i in range(128)]
    after=after[:after.rindex('stack: .word 0')]+'stack:\n'+'\n'.join('.globl '+n+'\n'+n+': .word 0%012o'%SENTINEL for n in stacklabels)+'\n'
    src.write_text(before+'\n'.join(code)+after,encoding='ascii')
    return src,labels,want,stacklabels,len(vs)


def run(prefix,work,op,kind,bits,fixture_fn=fixture):
    src,labels,want,stacklabels,n=fixture_fn(work,op,kind);run_dir=work/'run';abi='-mlong-long-%dbit'%bits
    cmd=[prefix/'bin/p10run','--machine','pdp6','--emulator','aap','--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','40','--gcc-extra',abi,'--workdir',run_dir,'--name','guest']
    for label,v in zip(labels,want):cmd+=['--expect','%s=%012o'%(label,v)]
    for label in stacklabels:cmd+=['--examine',label]
    cmd+=['--gcc-extra','-march='+('base' if kind=='portable' else 'pdp6')]
    env=dict(os.environ,PDP10_PREFIX=str(prefix),P10PERF_AAP_V2='1')
    cp=subprocess.run([*cmd,src],env=env,capture_output=True,text=True,timeout=60);(work/'run-v87.log').write_text(cp.stdout+cp.stderr)
    assert cp.returncode==0,(work,cp.stdout,cp.stderr)
    report=(run_dir/'guest.report.txt').read_text();assert 'result=PASS' in report and 'termination=HALT' in report
    found=re.findall(r'^P10PERF_V2 ([0-9a-f]{64}) (\d+) (\d+)$',report,re.M);assert len(found)==1 and found[0][0]==MODEL and 'P10PERF_INVALID' not in report
    words={int(i):int(v,8) for i,v in re.findall(r'^P10RUN_WORD_V1 (\d+) [0-7]+ ([0-7]+)$',report,re.M)}
    assert len(words)==len(labels)+len(stacklabels), (len(words),len(labels))
    high=max((i+1 for i in range(128) if words[len(labels)+i]!=SENTINEL),default=0)
    return (*map(int,found[0][1:]),high,n)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--baseline-prefix',type=Path);args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve();baseline=(args.baseline_prefix or prefix).resolve();tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-native-profile-v87.',dir=tmp));print('Evidence:',work,flush=True)
    for bits in (71,72):
        for op in ('mul','div'):
            results={}
            for kind,p in (('native',prefix),('portable',baseline),('control',prefix)):
                sub=work/('%d-%s-%s'%(bits,op,kind));sub.mkdir();results[kind]=run(p,sub,op,kind,bits)
            ci,ct,ch,n=results['control']
            for kind in ('native','portable'):
                i,t,h,n2=results[kind];assert n==n2
                ticks=t-ct+n*(2*8471+10240+6670);ins=i-ci+4*n
                print(bits,op,kind,'calls',n,'instructions',ins,'ticks',ticks,'average',ticks//n,'stack words written',h,flush=True)
    return 0


if __name__=='__main__':raise SystemExit(main())
