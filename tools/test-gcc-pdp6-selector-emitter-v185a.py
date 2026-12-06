#!/usr/bin/env python3
"""Exercise actual displaced field output fragments on both PDP-6 models.

GDB constructs the operands and invokes the real output routine.
The surrounding guest is an assembly oracle, not a C lowering witness.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-REBUILD-FIELD-FINAL-20261205-V183A.json'
C=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
sha,require,L=C['sha'],C['require'],C['L']
MASK=(1<<36)-1
SOURCE='f4a8f3aa91c38121c865f97b8865de47f3c1680f26ae0e01ad392f0ff2858fc4'
CC1='5e727b0e79e0cc7caf58304714e60775874276627ccc9240864d388d481503c7'
OFFSETS=(-1,0,1,-262143,262143,-131072,131072)
FIELDS=((9,27),(18,18),(6,0))
VALUES=(0,0o123456765432,MASK)
SCRIPT="""set pagination off
set confirm off
break rest_of_compilation
run -quiet -march=pdp6 -O2 -mlong-long-71bit probe.c -o probe.s
disable 1
set $r=gen_rtx_REG(SImode,2)
set $i=gen_rtx_REG(SImode,3)
set $ptr=gen_rtx_MEM(SImode,$i)
"""
for off in OFFSETS:
    SCRIPT+='set $addr=gen_rtx_fmt_ee(PLUS,SImode,$ptr,gen_rtx_CONST_INT(VOIDmode,%d))\n'%off
    SCRIPT+='set $m=gen_rtx_MEM(SImode,$addr)\n'
    for n,pos in FIELDS:
        for store in (1,0):
            SCRIPT+='call output_bitfield_move(asm_out_file,0,%d,0,$r,$m,%d,%d)\n'%(store,n,pos)
SCRIPT+='continue\n'


def octal(n):
    return ('-' if n<0 else '')+'0%o'%abs(n)


def fragments(rows):
    out={}
    i=0
    for off in OFFSETS:
        for n,pos in FIELDS:
            for store in (1,0):
                expect=['hrrz 0,(3)']
                if off:expect+=['addi 0,'+octal(off)]
                expect+=[('hrli' if off else 'tlo')+' 0,0%o'%((((36-pos-n)<<6)+n)<<6),
                         ('dpb' if store else 'ldb')+' 2,0']
                got=rows[i:i+len(expect)]
                # Target printer spells -1 without an extra zero; compare
                # the numeric immediate rather than its spelling.
                if off:
                    require(got[1].startswith('addi 0,') and int(got[1].split(',')[1],8)==off,'displacement')
                    expect[1]=got[1]
                require(got==expect,'emitter drift '+str((off,n,pos,store,got,expect)))
                out[off,n,pos,store]=got
                i+=len(expect)
    require(i==len(rows),'unclaimed instructions')
    return out


def guest(frags):
    lines=['.text','.globl main','main:',' movei 3,ptr']
    case=0
    for off in OFFSETS:
        # Form a local 18-bit pointer whose displaced address is target.
        # Large positive offsets force an actual wrap. Deliberately
        # populate the stored pointer's left half before HRRZ.
        lines+=[' movei 4,target',' subi 4,'+octal(off),
                ' hrli 4,0765432',' movem 4,ptr']
        for n,pos in FIELDS:
            shift=36-pos-n
            mask=((1<<n)-1)<<shift
            for initial in VALUES:
                for value in VALUES:
                    case+=1
                    want=(initial&~mask)|((value<<shift)&mask)
                    lines+=[' move 2,[0%o]'%value,' move 4,[0%o]'%initial,
                            ' movem 4,target',' movei 1,%o'%case,' movem 1,fail_id',
                            *frags[off,n,pos,1],
                            ' move 4,target',' camn 4,[0%o]'%want,
                            ' jrst .+3',' movei 1,1',' popj 17,',
                            ' move 4,before',' camn 4,[0123456701234]',
                            ' jrst .+3',' movei 1,1',' popj 17,',
                            ' move 4,after',' camn 4,[0765432107654]',
                            ' jrst .+3',' movei 1,1',' popj 17,',
                            *frags[off,n,pos,0],
                            ' cain 2,%o'%((want&mask)>>shift),
                            ' jrst .+3',' movei 1,1',' popj 17,']
    lines+=[' setzm fail_id',' movei 1,0',' popj 17,',
            '.data','ptr: .word 0','before: .word 0123456701234',
            'target: .word 0','after: .word 0765432107654',
            '.bss','.globl fail_id','fail_id: .block 1']
    return '\n'.join(lines)+'\n'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--audit',action='store_true')
    a=p.parse_args()
    root,prefix,w=(x.resolve() for x in (a.git_root,a.prefix,a.work))
    if not a.audit:w.mkdir()
    prior=json.loads(PARENT.read_text())
    sources=dict(prior['source_sha256']);sources['pdp10-gcc/gcc/config/pdp10/pdp10.c']=SOURCE
    for k,h in sources.items():require(sha(root/k)==h,'source drift '+k)
    cc1=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    gdb=Path(shutil.which('gdb')).resolve()
    oldprice=json.loads((ROOT/'manifests/PDP6-GCC-REBUILD-FIELD-PRICE-20261205-V183A.json').read_text())
    require(sha(cc1)==CC1 and sha(gdb)==oldprice['gdb_sha256'],'compiler/GDB identity')
    bin=prefix/'bin'
    for k,h in oldprice['tools_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
    if not a.audit:
        (w/'probe.c').write_text('int q(int a,int b) { return a/b; }\n',encoding='ascii')
        (w/'emit.gdb').write_text(SCRIPT,encoding='ascii')
        with (w/'gdb.log').open('wb') as log:
            subprocess.run([gdb,'-nx','-batch','-x',w/'emit.gdb',cc1],cwd=w,
                           stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
    require((w/'emit.gdb').read_text()==SCRIPT and 'exited normally' in (w/'gdb.log').read_text(),'emitter witness')
    rows=[]
    for line in (w/'probe.s').read_text().splitlines()[1:]:
        if line.strip()=='.text':break
        rows.append(line.strip())
    fixture=guest(fragments(rows))
    src=w/'oracle.s';obj=w/'oracle.dobj';crt=w/'crt.dobj'
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    env['TMPDIR']=os.environ.get('TMPDIR') or str(Path.home()/'tmp')
    env.pop('SIMH_PDP6',None)
    if not a.audit:
        src.write_text(fixture,encoding='ascii')
        L['run']([bin/'das','-F','-C','-O',crt,C['CRT']],w/'crt.log',env)
        L['run']([bin/'das','-F','-C','-O',obj,src],w/'assemble.log',env)
        L['run']([bin/'dlink','--integer-abi=71','-b','1000','-o',w/'guest.dxr',
                  '-M',w/'guest.map',crt,obj],w/'link.log',env)
    require(src.read_text()==fixture,'guest oracle drift')
    addr,link=C['replay']([crt,obj],{},w,(),False)
    logs=C['verify_logs'](w,addr,0) if a.audit else C['execute'](bin,w,w/'guest.dxr',addr,env,False)
    sources[str(Path(__file__).resolve().relative_to(root))]=sha(Path(__file__))
    sources[str(C['CRT'].relative_to(root))]=sha(C['CRT'])
    report=dict(schema='gcc-pdp6-selector-emitter-v185a',parent_sha256=sha(PARENT),
        source_sha256=sources,cc1_sha256=sha(cc1),gdb_sha256=sha(gdb),
        emitted=rows,emitter_source_sha256=sha(w/'probe.c'),emitter_script_sha256=sha(w/'emit.gdb'),
        emitted_assembly_sha256=sha(w/'probe.s'),oracle_sha256=sha(src),
        object_sha256=sha(obj),crt_sha256=sha(crt),
        offsets=OFFSETS,fields=FIELDS,store_cases=189,load_cases=189,guest_runs=2,**link,**logs)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('Actual emitted fragments: 189 preserving stores and 189 readbacks on both emulators PASS')

if __name__=='__main__':main()
