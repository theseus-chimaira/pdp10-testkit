#!/usr/bin/env python3
"""Verify the naturally produced eight-bit field copy on both PDP-6 models."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-memory-roots-v319.py'))
CC='de3b1fa515fba2cb970c81f70f114146caff54d8be6756fab378f320f58d7403'
sha,require,C,L,guest=(V[k] for k in ('sha','require','C','L','guest'))
SOURCE="""struct record { unsigned field : 8; unsigned tail : 28; };
void copy_field(struct record *d, const unsigned *s)
{
    d->field = *s & 255U;
}
void copy_volatile(volatile struct record *d, const volatile unsigned *s)
{
    d->field = *s & 255U;
}
"""
# The natural optimized function receives its pointers in AC1 and AC2.
# Use an independent word-level assembly oracle, not the C bitfield
# reader, and check the preserved low 28 bits and the neighboring word.
DRIVER=""".text
.globl main
main:
    move 1,[0777777777777]
    movem 1,dst
    movei 1,1
    movem 1,fail_id
    move 1,[012345670123]
    movem 1,dst+1
    movei 1,1
    movem 1,src
    movei 1,dst
    movei 2,src
    pushj 17,copy_volatile
    move 1,dst
    came 1,[0007777777777]
    jrst failed
    move 1,dst+1
    came 1,[012345670123]
    jrst failed
    move 1,[0777777777777]
    movem 1,dst
    movei 1,2
    movem 1,fail_id
    movei 1,dst
    movei 2,src
    pushj 17,copy_field
    move 1,dst
    came 1,[0007777777777]
    jrst failed
    move 1,dst+1
    came 1,[012345670123]
    jrst failed
    setzm fail_id
    setz 1,
    popj 17,
failed:
    movei 1,1
    popj 17,
.bss
.globl fail_id
fail_id: .block 1
dst: .block 2
src: .block 1
"""
# 8 bits at the high end of a 36-bit word. Preserve the remaining 28.
DRIVER=DRIVER.replace('0007777777777','0%012o'%((1<<28)|((1<<28)-1)))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.work.mkdir()
    cc=a.prefix/V['T']['LIB'];require(sha(cc)==CC,'compiler')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    src=a.work/'copy.c';src.write_text(SOURCE)
    driver=a.work/'driver.s';driver.write_text(DRIVER)
    results=[]
    for bits in (71,72):
        for opt in ('O0','O2','Os'):
            d=a.work/('%d-%s'%(bits,opt));d.mkdir()
            asm=d/'annotated.s'
            L['run']([cc,'-quiet','-march=pdp6','-mlong-long-%dbit'%bits,'-'+opt,'-dp',src,'-o',asm],d/'compile.log',env)
            selected='*move_dpb2' in asm.read_text()
            objs=[]
            for j,s in enumerate((ROOT/'support/crt0-upstream-v1.s',driver,asm)):
                obj=d/('%d.dobj'%j);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%j),env);objs.append(obj)
            L['run']([a.prefix/'bin/dlink','--integer-abi='+str(bits),'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs],d/'link.log',env)
            addr,link=C['replay'](objs,{},d,(),False)
            # Run normally, then independently classify exact outcomes
            # from both logs. No target failures are treated as PASS.
            try:guest(a.prefix/'bin',d,addr,env,(0,0),False)
            except Exception:
                require((d/'aap.log').is_file() and (d/'simh.log').is_file(),'execution logs missing')
            al=(d/'aap.log').read_text();sl=(d/'simh.log').read_text()
            require(al.startswith('P10RUN_STOP_V1 HALT 000000 ') and 'HALT instruction, PC: 000000' in sl,'guest halt')
            actual=[]
            for i,k in enumerate(('__test_exit','fail_id')):
                m=re.search(r'^P10RUN_WORD_V1 %d %06o ([0-7]{12})$'%(i,addr[k]),al,re.M)
                n=re.search(r'^CHECK '+k+r'\s*\n0*%o:\s+([0-7]{12})\s*$'%addr[k],sl,re.M)
                require(m and n and m.group(1)==n.group(1),'independent model disagreement')
                actual.append(int(m.group(1),8))
            results.append(dict(bits=bits,opt=opt,target_pattern=selected,status='PASS' if actual==[0,0] else 'TARGET_FAIL' if actual==[1,2] and selected else 'UNEXPECTED',actual=actual,
                                assembly_sha256=sha(asm),objects=[sha(o) for o in objs],**link,
                                aap_log_sha256=sha(d/'aap.log'),simh_log_sha256=sha(d/'simh.log')))
            print(bits,opt,results[-1]['status'],actual,flush=True)
    report=dict(schema='gcc-pdp6-copy-eight-natural-v323',cc1_sha256=sha(cc),script_sha256=sha(__file__),source_sha256=sha(src),driver_sha256=sha(driver),results=results)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    require(len(results)==6 and all(x['status']=='PASS' and x['actual']==[0,0] for x in results),'natural regression')


if __name__=='__main__':main()
