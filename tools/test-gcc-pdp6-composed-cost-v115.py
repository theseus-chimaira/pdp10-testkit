#!/usr/bin/env python3
"""Composed floating workload RAM and AAP V2 model costs.

Use separate TUs, independent exact vectors, actual static archives and
identical DXRs on both emulators. Report complete linked sections and
stack sentinel changes separately (observed lower bound, not a proof of
maximum required stack). Include an optional pre-change compiler/archive
prefix for like-for-like comparisons, without changing production files.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import json
import os
from pathlib import Path
import re
import runpy
import sys
import tempfile

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
v111=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-conversion-cost-v111.py'))
mixed=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-mixed-arithmetic-v93.py'))
audit=v111['audit'];run=v111['run'];profile=v111['profile'];exact=v111['exact']
MASK=(1<<36)-1;SENTINEL=0o123456765432;STACK=128
QUANT='''/* Truncate two unsigned measurements and one signed correction. */
void quantize(unsigned *out,double a,double b,double c)
{
    out[0]=(unsigned)a;
    out[1]=(unsigned)b;
    out[2]=(unsigned)(int)c;
}
'''


def quant_rows():
    p=exact['power'];e=exact['encode'];d=exact['decode']
    values=[Fraction(0),p(-129),Fraction(-1,2),Fraction(1,2),Fraction(3,2),Fraction(511),Fraction(262143),p(27)-Fraction(1,4),p(35)-Fraction(1,2),p(35),p(35)+Fraction(3,4),p(36)-Fraction(1,2),p(36)-1,p(36)-Fraction(1,64),Fraction(7,8),Fraction(123456789)+Fraction(1,4)]
    for i,a in enumerate(values):
        b=values[-1-i];c=Fraction((-1 if i%2 else 1)*(i*1234567))+Fraction(1,2)
        if i==0:c=-p(35)
        if i==1:c=p(35)-1
        pairs=[e(x,62) for x in (a,b,c)]
        yield tuple(w for pair in pairs for w in pair)+tuple(int(d(pair,62))&MASK for pair in pairs)


def quant_source(combined):
    return '\n'.join(['typedef union { double d; unsigned w[2]; } D;',
        ('extern ' if combined else '')+'volatile unsigned fail_id;',
        'extern void quantize(unsigned *,double,double,double);',
        'static volatile D a,b,c; static unsigned out[3];',
        'static const unsigned rows[][9]={']+[
        '{'+','.join('0%012oU'%v for v in r)+'},' for r in quant_rows()]+[
        '};','int '+('quant_main' if combined else 'main')+'(void) {',
        'unsigned i,j; const unsigned *r;',
        'for(i=0;i<sizeof(rows)/sizeof(rows[0]);++i) { r=rows[i];',
        'a.w[0]=r[0]; a.w[1]=r[1]; b.w[0]=r[2]; b.w[1]=r[3]; c.w[0]=r[4]; c.w[1]=r[5];',
        'quantize(out,a.d,b.d,c.d);',
        'for(j=0;j<3;++j) { fail_id=1000+3*i+j; if(out[j]!=r[6+j]) return 1; }',
        '} fail_id=0; return 0; }',''])


def startup():
    # Keep the stack at the end of DATA; no initialized sentinel is part
    # of the measured program code or non-stack static data.
    return '''.text
.globl __start
__start:
 move 17,[0777600,,stack_v115-1]
 pushj 17,main
 movem 1,__test_exit
 jrst 4,0
.bss
.globl __test_exit
__test_exit: .block 1
.data
stack_v115:
'''+''.join('.globl stack_v115_%d\nstack_v115_%d: .word 0%012o\n'%(i,i,SENTINEL) for i in range(STACK))


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--jobs',type=int,default=8);ap.add_argument('--baseline-prefix',type=Path);args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve();prefixes={'current':prefix}
    if args.baseline_prefix:prefixes['baseline']=args.baseline_prefix.resolve()
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-composed-cost-v115.',dir=tmp));print('Evidence:',work,flush=True)
    crt=work/'crt-v115.s';crt.write_text(startup(),encoding='ascii')
    archives={};tasks=[];sources={}
    for bits in (71,72):
        rows=list(mixed['cases'](bits))[::12];assert len(rows)==16
        for workload in ('mixed','quantize','combined'):
            d=work/('%d-%s-sources'%(bits,workload));d.mkdir();srcs={}
            if workload!='quantize':
                srcs['mixed-op']=mixed['OP'];srcs['mixed-check']=mixed['source'](rows).replace('int main(void)','int mixed_main(void)' if workload=='combined' else 'int main(void)')
            if workload!='mixed':srcs.update({'quant-op':QUANT,'quant-check':quant_source(workload=='combined')})
            if workload=='combined':srcs['main']='extern int mixed_main(void),quant_main(void);\nint main(void){int n=mixed_main();return n?n:quant_main();}\n'
            sources[bits,workload]=[]
            for k,s in srcs.items():
                p=d/(k+'-v115.c');p.write_text(s,encoding='ascii');sources[bits,workload].append(p)
        for version,p in prefixes.items():
            env=dict(os.environ,PDP10_PREFIX=str(p))
            for arch in ('base','pdp6'):
                lib=Path(run([p/'bin/pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,'-print-libgcc-file-name'],env,work/('%s-%s-%d.lib'%(version,arch,bits))))
                archives[version,arch,bits]=audit.archive(lib)
                tasks.extend((version,arch,bits,opt,w) for opt in ('O0','O1','O2','Os') for w in ('mixed','quantize','combined'))
    def task(t):
        version,arch,bits,opt,workload=t;p=prefixes[version];bin=p/'bin';d=work/('%s-%s-%d-%s-%s'%t);d.mkdir();env=dict(os.environ,PDP10_PREFIX=str(p),P10PERF_AAP_V2='1')
        for key in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH'):env.pop(key,None)
        flags=['-march='+arch,'-mtune=pdp6','-mlong-long-%dbit'%bits];asms=[]
        for source in sources[bits,workload]:
            asm=d/(source.stem+'.s');run([bin/'pdp10-dec-none-gcc',*flags,'-std=c99','-'+opt,'-S',source,'-o',asm],env,asm.with_suffix('.log'));asms.append(asm)
        images=[]
        for backend in ('aap','simh'):
            rd=d/backend;cmd=[bin/'p10run','--machine','pdp6','--emulator',backend,'--mode','deposit','--exec-mode','step','--step-limit','3000000','--timeout','45','--gcc-extra',flags[0],'--gcc-extra',flags[2],'--workdir',rd,'--name','guest','--expect','__test_exit=0','--expect','fail_id=0']
            if backend=='aap':
                for i in range(STACK):cmd+=['--examine','stack_v115_%d'%i]
            run([*cmd,crt,*asms],env,d/(backend+'.log'));images.append((rd/'guest.dxr').read_bytes())
            assert 'result=PASS' in (rd/'guest.report.txt').read_text()
        assert images[0]==images[1]
        rd=d/'aap';ar=archives[version,arch,bits]
        roots=[audit.object_data(audit.words(o)) for o in sorted(rd.glob('p10run-*.dobj'))];objects,selected,defs=audit.resolve(roots,{'libgcc':ar});assert len(selected)==len(set(selected))
        tw,dw,bw,addr,image=audit.replay_image(objects,defs,0o1000);w=audit.words(rd/'guest.dxr')
        assert w[2]>>18==tw and w[1]>>18==tw+dw and w[1]&audit.HALF==bw and list(w[3:3+tw+dw])==image
        assert addr==dict((s,int(a,8)) for s,a in (line.split() for line in (rd/'guest.map').read_text().splitlines()))
        assert audit.replay_entry(objects,addr,0o1000,tw+dw)==0o1000
        members=[]
        for key,off in selected:
            o=ar['members'][off];members.append(dict(exports=sorted(s for s,k,_,_ in o['symbols'] if k==1),text=len(o['text']),data=len(o['data']),bss=o['bss']))
        report=rd/'guest.report.txt';n,ticks=profile(report);words={int(a,8):int(v,8) for a,v in re.findall(r'^P10RUN_WORD_V1 \d+ ([0-7]+) ([0-7]+)$',report.read_text(),re.M)}
        stack=max((i+1 for i in range(STACK) if words[addr['stack_v115_%d'%i]]!=SENTINEL),default=0);assert 0<stack<STACK
        r=dict(version=version,arch=arch,bits=bits,opt=opt,workload=workload,text=tw,data=dw-STACK,bss=bw,stack_reserved=STACK,stack_written=stack,instructions=n,ticks=ticks,members=members)
        print(version,arch,bits,opt,workload,'TEXT/DATA/BSS',tw,dw-STACK,bw,'stack',stack,'ticks',ticks,flush=True)
        return r
    with ThreadPoolExecutor(max_workers=args.jobs) as ex:rows=list(ex.map(task,tasks))
    (work/'composed-v115.json').write_text(json.dumps(dict(model=v111['v42']['MODEL'],rows=rows),indent=2)+'\n')
    print('PASS',len(rows),'links,',2*len(rows),'guest executions',flush=True)

if __name__=='__main__':main()
