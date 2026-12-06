#!/usr/bin/env python3
"""Exercise actual indirect field output fragments on both PDP-6 models.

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
PARENT=ROOT/'manifests/PDP6-GCC-SYMBOL-INDEX-FINAL-20261205-V182B.json'
C=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
sha,require,L=C['sha'],C['require'],C['L']
MASK=(1<<36)-1
SOURCE='440d00cde03f2921bd4e77bb50e7d4efb825ecff733acbbc78c9ca23a535336a'
CC1='729a9b446a26c516df5f5fe8f2b6c1f71982c6653bf28e6e396892fccb93905a'
SCRIPT="""set pagination off
set confirm off
break rest_of_compilation
run -quiet -march=pdp6 -O2 -mlong-long-71bit probe.c -o probe.s
disable 1
set $r=gen_rtx_REG(SImode,2)
set $i=gen_rtx_REG(SImode,3)
set $y=gen_rtx_fmt_ee(PLUS,SImode,$i,gen_rtx_CONST_INT(VOIDmode,1))
set $ptr=gen_rtx_MEM(SImode,$y)
set $m=gen_rtx_MEM(SImode,$ptr)
set $t=build_decl(VAR_DECL,0,integer_types[itk_int])
call set_mem_expr($m,$t)
call set_mem_offset($m,gen_rtx_CONST_INT(VOIDmode,0))
call set_mem_align($m,36)
call output_bitfield_move(asm_out_file,0,1,0,$r,$m,9,27)
call output_bitfield_move(asm_out_file,0,1,0,$r,$m,18,18)
call output_bitfield_move(asm_out_file,0,0,0,$r,$m,9,27)
continue
"""


def guest(fragments):
    # Check the first pointer location and a neighbouring target guard.
    # Initial left half of the stored pointer is deliberately nonzero.
    words=(0,1,0o777,0o777777,0o123456765432,MASK)
    values=(0,1,0o777,0o123456,0o777777,MASK)
    lines=['.text','.globl main','main:',' movei 3,ptr-1']
    for initial in words:
        for value in values:
            for n,frag in zip((9,18),fragments[:2]):
                want=(initial&~((1<<n)-1))|(value&((1<<n)-1))
                lines+=[' move 2,[0%o]'%value,' move 4,[0%o]'%initial,
                        ' movem 4,target',' movei 1,%o'%n,' movem 1,fail_id',
                        *frag,' move 4,target',' camn 4,[0%o]'%want,
                        ' jrst .+3',' movei 1,1',' popj 17,',
                        ' move 4,guard',' camn 4,[0123456701234]',
                        ' jrst .+3',' movei 1,1',' popj 17,',
                        ' movei 1,27',' movem 1,fail_id',
                        *fragments[2],' cain 2,%o'%(want&0o777),
                        ' jrst .+3',' movei 1,1',' popj 17,']
    lines+=[' setzm fail_id',' movei 1,0',' popj 17,',
            '.data','ptr: .word 0765432,,target','target: .word 0',
            'guard: .word 0123456701234','.bss','.globl fail_id',
            'fail_id: .block 1']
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
    oldprice=json.loads((ROOT/'manifests/PDP6-GCC-SYMBOL-INDEX-PRICE-20261205-V182B.json').read_text())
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
    rows=[s.strip() for s in (w/'probe.s').read_text().splitlines()[1:10]]
    require(rows==['hrrz 0,1(3)','tlo 0,01100','dpb 2,0',
                   'hrrz 0,1(3)','tlo 0,02200','dpb 2,0',
                   'hrrz 0,1(3)','tlo 0,01100','ldb 2,0'],'actual output drift')
    fixture=guest([rows[i:i+3] for i in range(0,9,3)])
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
    report=dict(schema='gcc-pdp6-rebuild-emitter-v183a',parent_sha256=sha(PARENT),
        source_sha256=sources,cc1_sha256=sha(cc1),gdb_sha256=sha(gdb),
        emitted=rows,emitter_source_sha256=sha(w/'probe.c'),emitter_script_sha256=sha(w/'emit.gdb'),
        emitted_assembly_sha256=sha(w/'probe.s'),oracle_sha256=sha(src),
        object_sha256=sha(obj),crt_sha256=sha(crt),
        store_cases=72,load_cases=72,guest_runs=2,**link,**logs)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('Actual emitted fragments: 72 preserving stores and 72 readbacks on both emulators PASS')

if __name__=='__main__':main()
