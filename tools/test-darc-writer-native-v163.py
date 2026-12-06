#!/usr/bin/env python3
"""Resident writer preflight and complete small-output regression."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
T=runpy.run_path(str(ROOT/'tools/test-darc-framing-v162.py'))
U=T['T']
sha,require=T['sha'],T['require']
obj,symbol,HALT,RET=T['object_words'],T['symbol'],T['HALT'],T['RET']
H=0o777777
LARGE=[(H,0,1),(H+1,0,0),(H-7,1,1),(H-6,1,1),(H-5,1,0),(H,2,1)]
PARENT=ROOT/'manifests/PDP6-GCC-DARC-FRAMING-REBASE-20261205-V162A.json'

def fixture():
    indexed=obj(1,[RET],[],0,[symbol(1,1,'alpha',0)],[])
    unindexed=obj(1,[HALT],[],0,[],[])
    third=obj(3,[RET],[0],1,[symbol(1,1,'gamma',0)],[])
    small=[[(indexed,['alpha'])],[(unindexed,[]),(indexed,['alpha'])],
           [(indexed,['alpha']),(third,['gamma'])],
           [(indexed,['alpha']),(indexed,['alpha'])]]
    arr=U['array']
    out=''.join(arr('arg_'+k,U['s6arg'](s)) for k,s in
                [('name','DARC'),('out','-O'),('file','OUT'),('root','ROOT'),('lib','LIB')])
    out+=arr('indexed',indexed)+arr('unindexed',unindexed)
    rows=[]
    for i,c in enumerate(small):
        a=c[0][0];b=c[1][0] if len(c)>1 else []
        want,_=T['make_archive'](c)
        for k,v in [('a',a),('b',b),('want',want)]:out+=arr('%s_%d'%(k,i),v or [0])
        rows.append('{a_%d,b_%d,want_%d,%dU,%dU,%dU}'%(i,i,i,len(a),len(b),len(want)))
    out+='struct small_case { kword_t *a,*b,*want; unsigned int an,bn,wn; };\n'
    out+='static struct small_case small_cases[]={'+','.join(rows)+'};\n'
    out+='struct large_case { kword_t length; unsigned int second,allow; };\n'
    out+='static struct large_case large_cases[]={'+','.join('{0%oUL,%dU,%dU}'%x for x in LARGE)+'};\n'
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-source','work'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();w=a.work.resolve();w.mkdir()
    tools=a.prefix.resolve()/'bin'
    daimos=ROOT.parent/'DAIMOS';source=daimos/'userland/toolchain'
    parent=json.loads(PARENT.read_text())
    require(sha(source/'darc.c')==parent['source_sha256']['DAIMOS/userland/toolchain/darc.c'],'writer drift')
    include=[source,daimos/'userland/libc',tools.parent/'include']
    include += [daimos/'system/kernel'/x for x in ('boot','core','drivers','fs','mm','modules','proc','storage')]
    env=dict(os.environ,PDP10_PREFIX=str(tools.parent),PATH=str(tools)+':'+os.environ['PATH'])
    harness=ROOT/'misc/tools/darc-writer-native-v163.c'
    rows=[]
    for tag in ('old','new'):
        d=w/tag;d.mkdir()
        (d/'darc.c').write_bytes((a.old_source if tag=='old' else source/'darc.c').read_bytes())
        header=d/'darc-writer-fixture-v163.h';header.write_text(fixture(),encoding='ascii')
        for mode in ('opt','noopt'):
            assemblies=[]
            for src in (source/'dobj.c',harness):
                asm=d/(mode+'-'+src.stem+'.s')
                cmd=[tools/'kcc','-Pgnu99','-S','-v=nostats','-x=pdp6','-m=gas']
                if mode=='noopt':cmd.append('-n')
                if tag=='old':cmd.append('-DEXPECT_OLD=1')
                cmd+=['-I'+str(path) for path in [d]+include]
                with asm.with_suffix('.log').open('w') as log:
                    subprocess.run(list(map(str,cmd+['-o',asm,src])),stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60,env=env)
                assemblies.append(asm)
            log=d/(mode+'-run.log')
            cmd=[tools/'p10run','--machine','pdp6','--mode','deposit','--exec-mode','step',
                 '--step-limit','10000000','--timeout','90','--workdir',d/mode,
                 '--name',tag+'-'+mode,'--expect','__test_exit=0',
                 ROOT/'misc/kcc-regression/semantic-crt0.s',*assemblies,
                 daimos/'userland/libc/memcpy.s',daimos/'userland/libc/memset-v1.s']
            with log.open('w') as f:
                subprocess.run(list(map(str,cmd)),stdout=f,stderr=subprocess.STDOUT,check=True,timeout=110,env=env)
            rows.append(dict(version=tag,mode=mode,small=8,preflight=12,
                source_sha256=sha(d/'darc.c'),fixture_sha256=sha(header),
                assembly_sha256=[sha(x) for x in assemblies],log_sha256=sha(log),passed=True))
            print('PASS writer',tag,mode,flush=True)
    report=dict(schema='darc-resident-writer-v163',parent_sha256=sha(PARENT),
        tool_sha256=sha(Path(__file__)),harness_sha256=sha(harness),
        source_sha256=sha(source/'darc.c'),dobj_sha256=sha(source/'dobj.c'),
        tools_sha256={k:sha(tools/k) for k in ('kcc','p10run','das','dlink','pdp6')},
        large_cases=LARGE,rows=rows,source_complete=False,deployment_ready=False)
    (w/'results-v163.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    print('16 small complete native writer cases; 24 large preflight cases PASS')

if __name__=='__main__':main()
