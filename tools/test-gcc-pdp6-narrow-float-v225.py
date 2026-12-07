#!/usr/bin/env python3
"""Check real narrow conversions with live AC0 and SF neighbor guards.

The Type 166 opcode 145 is a memory/long result operation. Verify the
old compiler fails on both models and the new architecture-specific
instruction selection is correct. Keep later-CPU assembly unchanged.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C,L,sha,require,guest=V['C'],V['L'],V['sha'],V['require'],V['guest']
SOURCE='''float qsf(unsigned char n){return n;}
float hsf(unsigned short n){return n;}
double qdf(unsigned char n){return n;}
double hdf(unsigned short n){return n;}
'''
MASK=(1<<36)-1
SENTINEL=0o12345670123


def encoded(n):
    if n==0:return 0
    k=n.bit_length();return ((128+k)<<27)|(n<<(27-k))


def cases():
    # First old negative control is 5, with AC0 containing 1.
    for name,width,pair in (('qsf',9,0),('hsf',18,0),('qdf',9,1),('hdf',18,1)):
        mask=(1<<width)-1;values={0,1,5,mask,mask-1}
        for k in range(width):values.update((1<<k,(1<<k)-1,min(mask,(1<<k)+1)))
        for n in [5]+sorted(values-{5}):
            for hi in (0,MASK^mask):yield name,pair,n|hi,encoded(n)


def assembly(guard):
    s=['.text','.globl main','main:']
    for i,(name,pair,inp,want) in enumerate(cases(),1):
        s+=[' movei 1,%o'%i,' movem 1,fail_id',' move 0,[0%o]'%encoded(1),' move 1,[0%o]'%inp,' move 2,[0%o]'%SENTINEL,' pushj 17,'+name,' came 1,[0%o]'%want,' jrst failed']
        if pair:s+=[' caie 2,0',' jrst failed']
        elif guard:s+=[' came 2,[0%o]'%SENTINEL,' jrst failed']
    s+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1']
    return '\n'.join(s)+'\n'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=4);a=p.parse_args();a.work.mkdir();parent=M/'PDP6-GCC-INTEGER-JOIN-FINAL-20261206-V224.json';prior=json.loads(parent.read_text());require(sha(parent)=='7ac593233d2c3e086bb4a3c5dda1a6d8470865517a3a2620a86ca966876b1df7','parent identity')
    librel=Path('lib/gcc-lib/pdp10-dec-none/3.2');oldcc=a.old_prefix/librel/'cc1';cc=a.prefix/librel/'cc1';require(sha(oldcc)==prior['driver_selection']['cc1'],'old cc1')
    for prefix in (a.old_prefix,a.prefix):
        for n,h in prior['tools_sha256'].items():require(sha(prefix/'bin'/n)==h,'tool '+n)
        for n,h in prior['archive_sha256'].items():require(sha(prefix/librel/n)==h,'archive '+n)
    src=a.work/'narrow-v225.c';src.write_text(SOURCE,encoding='ascii');tasks=[('new',arch,bits,opt) for arch in ('base','pdp6') for bits in (71,72) for opt in ('O0','O1','O2','Os')]+[('old',arch,bits,'O2') for arch in ('base','pdp6') for bits in (71,72)]
    def run(t):
        tag,arch,bits,opt=t;d=a.work/('%s-%s-%d-%s'%t);d.mkdir();prefix=a.prefix if tag=='new' else a.old_prefix;bin=prefix/'bin';env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
        for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(n,None)
        asm=d/'narrow.s';L['run']([bin/'pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-S',src,'-o',asm],d/'compile.log',env);txt=asm.read_text().lower()
        require(len(re.findall(r'^\s*fadri\s',txt,re.M))==(0 if tag=='new' else 4),'incorrect conversion opcode')
        if tag=='new':require(len(re.findall(r'^\s*fadr\s',txt,re.M))==4 and len(re.findall(r'^\s*fadr\s+[^,]+,\[0\]',txt,re.M))==2,'corrected SF/DF forms')
        harness=d/'oracle.s';harness.write_text(assembly(opt=='O2'),encoding='ascii');objects=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',asm,harness)):
            o=d/('%d.dobj'%i);L['run']([bin/'das','-F','-C','-O',o,s],d/('%d-as.log'%i),env);objects.append(o)
        L['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env);addr,link=C['replay'](objects,{},d,(),False);expected=(0,0) if tag=='new' else (1,1);out=guest(bin,d,addr,env,expected,False);print('PASS',t,expected,flush=True)
        return dict(version=tag,arch=arch,bits=bits,opt=opt,assembly_sha256=sha(asm),object_sha256=sha(objects[1]),oracle_sha256=sha(harness),expected=list(expected),checks=len(list(cases())) if tag=='new' else 1,**link,**out)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:rows=list(ex.map(run,tasks))
    later=[]
    for arch in ('ka10','ki10'):
        for bits in (71,72):
            for opt in ('O0','O2'):
                d=a.work/('%s-%d-%s'%(arch,bits,opt));d.mkdir()
                for tag,prefix in (('old',a.old_prefix),('new',a.prefix)):
                    L['run']([prefix/'bin/pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-S',src,'-o',d/(tag+'.s')],d/(tag+'.log'),dict(os.environ,PDP10_PREFIX=str(prefix)))
                require(sha(d/'old.s')==sha(d/'new.s'),'later CPU assembly drift '+str(d));later.append(dict(arch=arch,bits=bits,opt=opt,assembly_sha256=sha(d/'new.s')))
    result=dict(schema='gcc-pdp6-narrow-float-v225',parent_sha256=sha(parent),old_cc1_sha256=sha(oldcc),cc1_sha256=sha(cc),script_sha256=sha(Path(__file__)),source_sha256=sha(src),rows=rows,later_cpu_controls=later,guest_runs=2*len(rows),new_positive_guest_runs=32,old_negative_guest_runs=8,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 32 positive guest runs, 8 old negative runs, 8 later CPU controls',flush=True)


if __name__=='__main__':main()
