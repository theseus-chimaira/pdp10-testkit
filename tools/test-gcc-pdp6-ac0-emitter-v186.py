#!/usr/bin/env python3
"""Verify operand interference in actual reconstructed field fragments.

AC0 as a store source is a deliberately synthetic negative control,
not a claim that the C front end can produce that operand combination.
"""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-SELECTOR-FINAL-20261205-V185A.json'
C=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
sha,require,L=C['sha'],C['require'],C['L']
MASK=(1<<36)-1
SOURCE='int q(int a,int b) { return a/b; }\n'
SCRIPT="""set pagination off
set confirm off
break rest_of_compilation
run -quiet -march=pdp6 -O2 -mlong-long-71bit probe.c -o probe.s
disable 1
set $r0=gen_rtx_REG(SImode,0)
set $r2=gen_rtx_REG(SImode,2)
set $r3=gen_rtx_REG(SImode,3)
set $ptr=gen_rtx_MEM(SImode,$r3)
set $m=gen_rtx_MEM(SImode,$ptr)
"""
CASES=((0,1),(2,1),(3,1),(0,0),(2,0),(3,0))
for reg,store in CASES:
    SCRIPT+='call output_bitfield_move(asm_out_file,0,%d,0,$r%d,$m,9,27)\n'%(store,reg)
SCRIPT+='continue\n'

def guest(frags):
    lines=['.text','.globl main','main:']
    initial=0o123456701234
    value=0o567
    # The low nine bits in a rebuilt pointer are its address,
    # not the original AC0 source value.
    for i,(reg,store) in enumerate(CASES,1):
        lines+=[' move 4,[0%o]'%initial,' movem 4,target',
                ' movei 4,target',' movem 4,ptr',' movei 3,ptr',
                ' movei 1,%o'%i,' movem 1,fail_id']
        if store and reg!=3:
            lines+=[' movei %o,0%o'%(reg,value)]
        lines+=frags[reg,store]
        if store:
            lines+=[' move 4,target']
            if reg==0:
                # The current emitter overwrites AC0 before DPB.
                # Establish its exact erroneous result, not just inequality.
                lines+=[' movei 5,target',' andi 5,0777',
                        ' ior 5,[0%o]'%(initial&~0o777),
                        ' camn 4,5',' jrst .+3',' movei 1,1',' popj 17,',
                        ' came 4,[0%o]'%((initial&~0o777)|value),
                        ' jrst .+3',' movei 1,1',' popj 17,']
            elif reg==3:
                # Source and address index share AC3. The HRRZ reads it
                # before changing scratch AC0; the store must retain AC3.
                lines+=[' movei 5,ptr',' andi 5,0777',
                        ' ior 5,[0%o]'%(initial&~0o777),
                        ' camn 4,5',' jrst .+3',' movei 1,1',' popj 17,']
            else:
                lines+=[' camn 4,[0%o]'%((initial&~0o777)|value),
                        ' jrst .+3',' movei 1,1',' popj 17,']
        else:
            lines+=[' cain %o,0%o'%(reg,initial&0o777),
                    ' jrst .+3',' movei 1,1',' popj 17,',
                    ' move 4,target',' camn 4,[0%o]'%initial,
                    ' jrst .+3',' movei 1,1',' popj 17,']
        lines+=[' move 4,ptr',' cain 4,target',' jrst .+3',
                ' movei 1,1',' popj 17,',
                ' move 4,before',' camn 4,[0123456701234]',
                ' jrst .+3',' movei 1,1',' popj 17,',
                ' move 4,after',' camn 4,[0765432107654]',
                ' jrst .+3',' movei 1,1',' popj 17,']
    lines+=[' setzm fail_id',' movei 1,0',' popj 17,','.data',
            '.globl target','ptr: .word 0','before: .word 0123456701234',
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
    sources=dict(prior['source_sha256'])
    for k,h in sources.items():require(sha(root/k)==h,'source drift '+k)
    cc1=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    gdb=Path(shutil.which('gdb')).resolve()
    price=json.loads((ROOT/'manifests/PDP6-GCC-SELECTOR-PRICE-20261205-V185A.json').read_text())
    require(sha(cc1)==prior['driver_selection']['cc1'] and sha(gdb)==price['gdb_sha256'],'compiler/GDB identity')
    bin=prefix/'bin'
    for k,h in price['tools_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
    if not a.audit:
        (w/'probe.c').write_text(SOURCE,encoding='ascii')
        (w/'emit.gdb').write_text(SCRIPT,encoding='ascii')
        with (w/'gdb.log').open('wb') as log:
            subprocess.run([gdb,'-nx','-batch','-x',w/'emit.gdb',cc1],cwd=w,
                           stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
    require((w/'probe.c').read_text()==SOURCE and (w/'emit.gdb').read_text()==SCRIPT
            and 'exited normally' in (w/'gdb.log').read_text(),'emitter witness')
    rows=[]
    for line in (w/'probe.s').read_text().splitlines()[1:]:
        if line.strip()=='.text':break
        rows.append(line.strip())
    frags={}
    for i,(reg,store) in enumerate(CASES):
        want=['hrrz 0,(3)','tlo 0,01100',('dpb' if store else 'ldb')+' %o,0'%reg]
        got=rows[3*i:3*i+3]
        require(got==want,'emitter drift '+str((reg,store,got)))
        frags[reg,store]=got
    require(len(rows)==3*len(CASES),'unclaimed fragment')
    fixture=guest(frags)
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
    require((addr['target']&0o777)!=0o567,'negative-control values coincide')
    logs=C['verify_logs'](w,addr,0) if a.audit else C['execute'](bin,w,w/'guest.dxr',addr,env,False)
    sources[str(Path(__file__).resolve().relative_to(root))]=sha(Path(__file__))
    sources[str(C['CRT'].relative_to(root))]=sha(C['CRT'])
    report=dict(schema='gcc-pdp6-ac0-emitter-v186',parent_sha256=sha(PARENT),
        source_sha256=sources,cc1_sha256=sha(cc1),gdb_sha256=sha(gdb),
        emitted=rows,emitter_source_sha256=sha(w/'probe.c'),emitter_script_sha256=sha(w/'emit.gdb'),
        emitted_assembly_sha256=sha(w/'probe.s'),oracle_sha256=sha(src),
        object_sha256=sha(obj),crt_sha256=sha(crt),
        cases=[list(x) for x in CASES],synthetic_alias_failure_reproduced=True,
        target_address=addr['target'],source_value=0o567,
        guest_runs=2,**link,**logs)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('Six actual emitter fragments: five valid alias/control cases and one expected AC0 store collision on both emulators')

if __name__=='__main__':main()
