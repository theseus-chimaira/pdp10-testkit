#!/usr/bin/env python3
"""Check repaired raw constant ADJBP output templates and C pointer guards.

Instantiate the actual generated compiler templates, then execute with
independent canonical local-pointer expectations. Test ordinary counts,
word boundaries, full-width positive counts, scratch and stack integrity.
This does not claim that every raw RTL form is reachable from C.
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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
V = runpy.run_path(str(HERE/'inventory-gcc-pdp6-arithmetic-emission-v125.py'))
sha = V['sha']
require = V['require']


def get_templates(build, gcc_root):
    md=gcc_root/'gcc/config/pdp10/pdp10.md'
    generated=(build/'insn-output.c').read_bytes()
    require(subprocess.check_output([build/'genoutput',md.name],cwd=md.parent)==generated,'stale generated output')
    rows,_=V['V']['MD']['inventory'](md,generated.decode('ascii'))
    by_name={r['name']:r for r in rows}
    result={}
    text=generated.decode('ascii')
    for kind in ('minus_one','const'):
        r=by_name['*ADJBP_noKL10up_'+kind];g=r['generated'][0]
        require(g['alternatives']==2,'unexpected memory-destination alternative')
        if kind=='minus_one':
            m=re.search(r'^static const char \* const output_%d\[\] = \{\n(.*?)^\};'%g['code'],text,re.M|re.S)
        else:
            m=re.search(r'^output_%d \(operands, insn\)\n.*?^\{\n(.*?)^\}\n'%g['code'],text,re.M|re.S)
        require(m is not None,'missing generated output '+kind)
        result[kind]=V['strings'](m[1])
    require([len(result[k]) for k in ('minus_one','const')]==[2,4],'unexpected template cardinality')
    return result


def octal(n):
    return ('-' if n<0 else '')+'0%o'%abs(n)


def ptr(size,word,slot):
    return ((36-size*(slot+1))<<30)|(size<<24)|(word&0o777777)


def previous(word,count):
    """Independent local ADJBP coordinate calculation for negative counts."""
    p=(word>>30)&63;s=(word>>24)&63
    left=(36-p)//s;per=left+p//s;offset=(36-p)%s
    delta,slot=divmod(left-1+count,per)
    return ((36-(slot+1)*s-offset)<<30)|(word&0o007777000000)|((word+delta)&0o777777)


def forward(word,count):
    """Actual PDP-6 IBP semantics, including carry on raw address wrap."""
    for _ in range(count):
        p=((word>>30)&63)-((word>>24)&63)
        if p<0:
            p=36-((word>>24)&63);word+=1
        word=(word&((1<<30)-1))|(p<<30)
    return word


def program(templates):
    cases=[]
    for size in (1,6,7,8,9,16,18,36):
        per=36//size
        for slot in sorted({0,per//2,per-1}):
            for count,alt in itertools.product((-1,-2,-5,-19,2,5,19),(0,1)):
                cases.append((ptr(size,0o24000,slot),count,alt))
        # Negative adjustment preserves local fields. Positive raw IBP
        # has the historical Type166 carry semantics at address wrap.
        cases.extend(((ptr(size,0,0),-1,0),(ptr(size,0o777777,per-1),2,1)))
    # All in-word P/S pairs, including nonstandard positions. Preserve
    # nonzero I/X bits as well; no pointer is dereferenced in this test.
    for size in range(1,37):
        for pos in range(37-size):
            word=(pos<<30)|(size<<24)|(0o25<<18)|0o24000
            cases.extend(((word,-1,0),(word,-5,1)))
    cases.append((ptr(9,0o24000,1),0o1000000,0))
    # One routine per template/count/alternative keeps the test image
    # compact even with the complete finite P/S domain in its data table.
    lines=['.text','.global main','main:', ' movei 7,cases','loop:',
           ' move 1,0(7)',' jumpe 1,done',' movem 1,fail_id',' move 3,1(7)',
           ' move 5,2(7)',' skipn 4,3(7)',' jrst tied',' push 17,3',' setz 3,',
           'tied:',' move 6,17',' move 0,[0123456701234]',' move 2,4(7)',' pushj 17,(2)',
           ' came 3,5',' jrst failed',' came 0,[0123456701234]',' jrst failed',
           ' came 17,6',' jrst failed',' jumpe 4,advance',' pop 17,2',' came 2,1(7)',' jrst failed',
           'advance:',' addi 7,5',' jrst loop','done:',' setzm fail_id',' setz 1,',' popj 17,',
           'failed:',' movei 1,1',' movem 1,__test_exit',' jrst 4,0'];lengths=set();routines={};data=[]
    for i,(initial,count,alt) in enumerate(cases,1):
        expected=previous(initial,count) if count<0 else forward(initial,count)
        if count==-1:ts=[templates['minus_one'][alt]];want=19+alt
        else:
            ts=templates['const'][:1] if alt else []
            ts=ts+[templates['const'][3 if count<0 else 1 if count<=0o777777 else 2]]
            want=(24 if count<0 else 5)+alt
        seq=[s for t in ts for s in V['V']['statements'](t)]
        require(len(seq)==want,'template length mismatch')
        lengths.add((count<0,count==-1,alt,len(seq)))
        key=(count,alt)
        if key not in routines:
            label='adjust%d'%len(routines);routines[key]=label
            lines += [label+':']+[' '+s.replace('%0','3').replace('%1','-1(17)').replace('%2',octal(count)) for s in seq]+[' popj 17,']
        data.extend((' .word '+octal(i),' .word '+octal(initial),' .word '+octal(expected),' .word '+octal(alt),' .word '+routines[key]))
    lines+=['.data','cases:']+data+[' .word 0','.bss','.global fail_id','fail_id:','.block 1']
    return '\n'.join(lines)+'\n',len(cases),sorted(lengths)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--prefix',type=Path,required=True);ap.add_argument('--build-gcc',type=Path,required=True)
    ap.add_argument('--gcc-root',type=Path,required=True);ap.add_argument('--work',type=Path,required=True)
    a=ap.parse_args();prefix=a.prefix.resolve();work=a.work.resolve();work.mkdir(parents=True,exist_ok=False)
    env=dict(os.environ,PDP10_PREFIX=str(prefix));gcc=prefix/'bin/pdp10-dec-none-gcc';runner=prefix/'bin/p10run'
    templates=get_templates(a.build_gcc.resolve(),a.gcc_root.resolve());source,n,lengths=program(templates)
    asm=work/'template-guards-v127.s';asm.write_text(source,encoding='ascii')
    cc1=Path(subprocess.check_output([gcc,'-print-prog-name=cc1'],env=env,text=True).strip());require(sha(cc1.read_bytes())==sha((a.build_gcc/'cc1').read_bytes()),'wrong staged compiler')
    crt=ROOT/'support/crt0-upstream-v1.s';exit_s=ROOT/'support/exit-v1.s';abort_s=ROOT/'support/abort-v1.s'
    fixture=ROOT/'tests/semantic/regression/pdp10-byte-pointer-torture-v1.c'
    def run(task):
        kind,arch,emu,opt=task;name='-'.join(task);d=work/name;d.mkdir();src=asm
        result=dict(name=name,status='FAIL')
        with (d/'run.log').open('w') as log:
            try:
                if kind=='c':
                    src=d/'test.s';subprocess.run([gcc,'-march='+arch,'-'+opt,'-S',fixture,'-o',src],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=40)
                result['assembly_sha256']=sha(src.read_bytes())
                subprocess.run([runner,'--machine','pdp6','--emulator',emu,'--gcc-extra','-march='+arch,'--mode','deposit','--exec-mode','step','--step-limit','3000000','--timeout','60','--workdir',d/'run','--name','adjbp-v127','--expect','__test_exit=0','--expect','fail_id=0',crt,src,exit_s,abort_s],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=90)
                result['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as exc:result['error']=type(exc).__name__
        print(name,result['status'],flush=True);return result
    tasks=[('templates','pdp6',e,'fixed') for e in ('aap','simh')]+list(itertools.product(('c',),('base','pdp6'),('aap','simh'),('O0','O2','Os')))
    with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(run,tasks))
    evidence=dict(schema='gcc-pdp6-adjbp-v127',template_cases=n,template_lengths=lengths,templates=templates,generated_output_sha256=sha((a.build_gcc/'insn-output.c').read_bytes()),cc1_sha256=sha(cc1.read_bytes()),fixture_sha256=sha(fixture.read_bytes()),test_sha256=sha(Path(__file__).read_bytes()),results=results)
    (work/'results-v127.json').write_text(json.dumps(evidence,indent=2,sort_keys=True)+'\n',encoding='ascii')
    passed=sum(r['status']=='PASS' for r in results);print('%d/%d configurations PASS; %d pointer-template cases per model'%(passed,len(results),n),flush=True)
    return 0 if passed==len(results) else 1


if __name__=='__main__':raise SystemExit(main())
