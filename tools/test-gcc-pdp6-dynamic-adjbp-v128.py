#!/usr/bin/env python3
"""Signed dynamic ADJBP regression and generated-template execution.

Check a real packed-array C witness, both raw dynamic alternatives,
and the complete valid local P/S domain with negative, zero, and
positive counts. No arbitrary memory access through test pointers.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OLD = runpy.run_path(str(HERE/'test-gcc-pdp6-adjbp-v127.py'))
V = OLD['V']
sha, require, octal = OLD['sha'], OLD['require'], OLD['octal']


def generated_templates(build, gcc_root):
    md=gcc_root/'gcc/config/pdp10/pdp10.md'
    generated=(build/'insn-output.c').read_bytes()
    require(subprocess.check_output([build/'genoutput',md.name],cwd=md.parent)==generated,'stale generated output')
    rows,_=V['V']['MD']['inventory'](md,generated.decode('ascii'))
    row=next(r for r in rows if r['name']=='*ADJBP_noKL10up_dynamic')
    g=row['generated'][0]
    require(g['alternatives']==2,'dynamic alternatives changed')
    m=re.search(r'^static const char \* const output_%d\[\] = \{\n(.*?)^\};'%g['code'],generated.decode('ascii'),re.M|re.S)
    require(m is not None,'missing dynamic templates')
    templates=V['strings'](m[1]);require(len(templates)==2,'unexpected template count')
    return templates


def program(templates):
    cases=[]
    for size in range(1,37):
        for pos in range(37-size):
            word=(pos<<30)|(size<<24)|(0o25<<18)|0o24000
            for count in (-5,-1,0,1,5):cases.append((word,count,0))
    for size in (1,6,7,9,16,18,36):
        for word in (OLD['ptr'](size,0,0),OLD['ptr'](size,0o777777,36//size-1)):
            for count in (-2,0,2):cases.append((word,count,0))
        for count in (-19,-1,0,1,19):cases.append((OLD['ptr'](size,0o24000,0),count,1))
    # Pass a stack-relative source to alternative 0 and an actual literal
    # to alternative 1; each routine sees a live count in AC10.
    lines=['.text','.global main','main:',' movei 7,cases','loop:',
           ' move 1,0(7)',' jumpe 1,done',' movem 1,fail_id',' move 5,2(7)',
           ' move 10,3(7)',' push 17,1(7)',' move 6,17',
           ' move 0,[0123456701234]',' move 2,4(7)',' pushj 17,(2)',
           ' came 3,5',' jrst failed',' came 0,[0123456701234]',' jrst failed',
           ' came 17,6',' jrst failed',' came 10,3(7)',' jrst failed',
           ' pop 17,2',' came 2,1(7)',' jrst failed',' addi 7,5',' jrst loop',
           'done:',' setzm fail_id',' setz 1,',' popj 17,',
           'failed:',' movei 1,1',' movem 1,__test_exit',' jrst 4,0']
    routines={};data=[]
    for i,(word,count,alt) in enumerate(cases,1):
        expect=OLD['previous'](word,count) if count<0 else OLD['forward'](word,count)
        key=(alt,word if alt else 0)
        if key not in routines:
            label='adjust%d'%len(routines);routines[key]=label
            seq=V['V']['statements'](templates[alt]);require(len(seq)==30,'length mismatch')
            src=octal(word) if alt else '-1(17)'
            lines += [label+':']+[' '+s.replace('%0','3').replace('%1',src).replace('%2','10') for s in seq]+[' popj 17,']
        data.extend((' .word '+octal(i),' .word '+octal(word),' .word '+octal(expect),' .word '+octal(count),' .word '+routines[key]))
    lines+=['.data','cases:']+data+[' .word 0','.bss','.global fail_id','fail_id:','.block 1']
    return '\n'.join(lines)+'\n',len(cases)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--prefix',type=Path,required=True);ap.add_argument('--build-gcc',type=Path,required=True)
    ap.add_argument('--gcc-root',type=Path,required=True);ap.add_argument('--work',type=Path,required=True)
    a=ap.parse_args();prefix=a.prefix.resolve();work=a.work.resolve();work.mkdir(parents=True,exist_ok=False)
    env=dict(os.environ,PDP10_PREFIX=str(prefix));gcc=prefix/'bin/pdp10-dec-none-gcc';runner=prefix/'bin/p10run'
    templates=generated_templates(a.build_gcc.resolve(),a.gcc_root.resolve());source,n=program(templates)
    asm=work/'template-guards-v128.s';asm.write_text(source,encoding='ascii')
    cc1=Path(subprocess.check_output([gcc,'-print-prog-name=cc1'],env=env,text=True).strip());require(sha(cc1.read_bytes())==sha((a.build_gcc/'cc1').read_bytes()),'wrong staged compiler')
    fixture=ROOT/'tests/semantic/regression/gcc-packed-logical-adjbp-signed-v128.c'
    support=[ROOT/'support'/x for x in ('crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]
    def run(task):
        kind,arch,emu,opt=task;name='-'.join(task);d=work/name;d.mkdir();src=asm
        result=dict(name=name,status='FAIL')
        with (d/'run.log').open('w') as log:
            try:
                if kind=='c':
                    src=d/'test.s';subprocess.run([gcc,'-march='+arch,'-'+opt,'-S',fixture,'-o',src],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=40)
                    # The witness must actually exercise the raw emitter.
                    require('jumpg 0,.+30' in src.read_text(),'raw signed ADJBP not emitted')
                result['assembly_sha256']=sha(src.read_bytes())
                subprocess.run([runner,'--machine','pdp6','--emulator',emu,'--gcc-extra','-march='+arch,'--mode','deposit','--exec-mode','step','--step-limit','3000000','--timeout','45','--workdir',d/'run','--name','adjbp-v128','--expect','__test_exit=0','--expect','fail_id=0',support[0],src,*support[1:]],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
                result['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired,ValueError) as exc:result['error']=str(exc)
        print(name,result['status'],flush=True);return result
    tasks=[('templates','pdp6',e,'fixed') for e in ('aap','simh')]+list(itertools.product(('c',),('base','pdp6'),('aap','simh'),('O0','O2','Os')))
    with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(run,tasks))
    evidence=dict(schema='gcc-pdp6-dynamic-adjbp-v128',template_cases=n,templates=templates,generated_output_sha256=sha((a.build_gcc/'insn-output.c').read_bytes()),cc1_sha256=sha(cc1.read_bytes()),fixture_sha256=sha(fixture.read_bytes()),test_sha256=sha(Path(__file__).read_bytes()),results=results)
    (work/'results-v128.json').write_text(json.dumps(evidence,indent=2,sort_keys=True)+'\n',encoding='ascii')
    passed=sum(r['status']=='PASS' for r in results);print('%d/%d configurations PASS; %d pointer-template cases per model'%(passed,len(results),n),flush=True)
    return 0 if passed==len(results) else 1


if __name__=='__main__':raise SystemExit(main())
