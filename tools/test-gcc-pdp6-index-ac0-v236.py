#!/usr/bin/env python3
"""Real C AC0 indexed-immediate regression, with independent guest oracle.

The index field zero disables indexing. Explicit AC0 operands are
supported by GCC's asm register extension and must be copied into an
index-class register before use. Verify each old failure separately.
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
PARENT=M/'PDP6-GCC-COUNT-CONTEXT-FINAL-20261206-V235.json'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C,L,sha,require,guest=V['C'],V['L'],V['sha'],V['require'],V['guest']
MASK=(1<<36)-1
HALF=(1<<18)-1
OPS=(('xor_low','a ^ (x & 0777777U)'),('xor_plus','a ^ ((x+1) & 0777777U)'),('neg_low','-(x & 0777777U)'),('neg_plus','-((x+1) & 0777777U)'),('xor_left','a ^ (x << 18)'))
VALUES=(5,0,1,HALF,HALF+1,HALF-1,MASK,1<<35,(1<<35)-1,0o123456701234,0o765432107654,0o525252525252)


def source():
    lines=[]
    for name,expr in OPS:
        for suffix,reg in (('', '0'),('_ac5','5')):
            lines.extend(['unsigned %s%s(unsigned a, unsigned b)'%(name,suffix),'{','    register unsigned x __asm__("%s") = b;'%reg,'    __asm__ volatile ("" : "+r" (x));','    return '+expr+';','}'])
    return '\n'.join(lines)+'\n'


def expected(name,a,b):
    if name=='xor_low':return a^(b&HALF)
    if name=='xor_plus':return a^((b+1)&HALF)
    if name=='neg_low':return -(b&HALF)&MASK
    if name=='neg_plus':return -((b+1)&HALF)&MASK
    if name=='xor_left':return (a^(b<<18))&MASK
    raise ValueError(name)


def assembly(negative=None):
    lines=['.text','.globl main','main:'];n=0
    for name,_ in OPS:
        if negative is not None and name!=negative:continue
        for suffix in (('', '_ac5') if negative is None else ('',)):
            for k,b in enumerate(VALUES):
                for a in (0o123456701234,VALUES[(k+3)%len(VALUES)]):
                    n+=1;want=expected(name,a,b)
                    lines+=[' movei 1,%o'%n,' movem 1,fail_id',' move 1,[0%o]'%a,' move 2,[0%o]'%b,' pushj 17,'+name+suffix,' came 1,[0%o]'%want,' jrst failed']
    lines+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1']
    return '\n'.join(lines)+'\n',n


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-prefix','old-source','build-gcc','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=6);a=ap.parse_args();prior=json.loads(PARENT.read_text());require(sha(PARENT)=='0c07ce56300de8b7269a7868cd58764631b409dcadff232b1514da2953ccf458','parent');w=a.work;w.mkdir()
    root=ROOT.parent;md=root/'pdp10-gcc/gcc/config/pdp10/pdp10.md';key='pdp10-gcc/gcc/config/pdp10/pdp10.md';require(sha(a.old_source)==prior['source_sha256'][key],'old MD')
    s=a.old_source.read_text();names=('*MOVNI_reg','*MOVNI_const_plus_reg','*XORI_reg','*XORI_const_plus_reg','*TLC_reg','*casesi_tablejump')
    for name in names:
        start=s.index('(define_insn "'+name+'"');end=s.index('\n(define_',start+1);b=s[start:end];n=0 if name=='*casesi_tablejump' else 1;old='(match_operand:SI %d "register_operand" "r")'%n;require(b.count(old)==1,'old index constraint');s=s[:start]+b.replace(old,old[:-3]+'x")')+s[end:]
    start=s.index('(define_insn "*sstorehi"');end=s.index('\n(define_',start+1);b=s[start:end];require(b.count('"memory_operand" "r"')==1,'old sign-store predicate');s=s[:start]+b.replace('"memory_operand" "r"','"register_operand" "r"')+s[end:];require(s==md.read_text(),'unexpected MD delta')
    librel=Path('lib/gcc-lib/pdp10-dec-none/3.2');oldcc=a.old_prefix/librel/'cc1';cc=a.prefix/librel/'cc1';require(sha(oldcc)==prior['driver_selection']['cc1'] and sha(cc)==sha(a.build_gcc/'cc1')!=sha(oldcc),'compiler identity')
    for p in (a.old_prefix,a.prefix):
        require(not (p/'bin/kcc').exists(),'KCC isolation')
        for n,h in prior['tools_sha256'].items():
            if n!='kcc':require(sha(p/'bin'/n)==h,'tool '+n)
        for n,h in prior['archive_sha256'].items():require(sha(p/librel/n)==h,'archive '+n)
        env=dict(os.environ,PDP10_PREFIX=str(p));require(Path(subprocess.check_output([p/'bin/pdp10-dec-none-gcc','-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==(p/librel/'cc1').resolve(),'driver compiler selection')
    src=w/'index-ac0-v236.c';src.write_text(source(),encoding='ascii');tasks=[('new',arch,bits,opt,None) for arch in ('base','pdp6') for bits in (71,72) for opt in ('O0','O1','O2','Os')]+[('old',arch,bits,'O2',name) for arch in ('base','pdp6') for bits in (71,72) for name,_ in OPS]
    def run(t):
        tag,arch,bits,opt,negative=t;d=w/('%s-%s-%d-%s-%s'%(tag,arch,bits,opt,negative or 'all'));d.mkdir();prefix=a.prefix if tag=='new' else a.old_prefix;bin=prefix/'bin';env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
        for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(n,None)
        asm=d/'probe.s';L['run']([bin/'pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-S',src,'-o',asm],d/'compile.log',env);txt=asm.read_text().lower();bad=re.findall(r'^\s*(?:xori|tlc|movni)\s+[^;\n]*\(0\)',txt,re.M)
        require(len(bad)==(5 if tag=='old' else 0),'AC0 index emission '+d.name)
        harness=d/'oracle.s';text,n=assembly(negative);harness.write_text(text,encoding='ascii');objects=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',asm,harness)):
            o=d/('%d.dobj'%i);L['run']([bin/'das','-F','-C','-O',o,s],d/('%d-as.log'%i),env);objects.append(o)
        L['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env);addr,link=C['replay'](objects,{},d,(),False);want=(1,1) if negative else (0,0);logs=guest(bin,d,addr,env,want,False)
        return dict(tag=tag,arch=arch,bits=bits,opt=opt,negative=negative,cases=n,expected=list(want),assembly_sha256=sha(asm),oracle_sha256=sha(harness),objects=[sha(o) for o in objects],image_sha256=sha(d/'guest.dxr'),map_sha256=sha(d/'guest.map'),bad_index_count=len(bad),**logs)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:rows=list(ex.map(run,tasks))
    # The correction is architecture-independent: the same invalid index
    # field exists on later PDP-10 CPUs. Compile controls, don't claim guest tests.
    later=[]
    for arch in ('ka10','ki10'):
        for bits in (71,72):
            d=w/('%s-%d-O2'%(arch,bits));d.mkdir()
            for tag,prefix in (('old',a.old_prefix),('new',a.prefix)):
                L['run']([prefix/'bin/pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','-S',src,'-o',d/(tag+'.s')],d/(tag+'.log'),dict(os.environ,PDP10_PREFIX=str(prefix)))
                bad=re.findall(r'^\s*(?:xori|tlc|movni)\s+[^;\n]*\(0\)',(d/(tag+'.s')).read_text().lower(),re.M);require(len(bad)==(5 if tag=='old' else 0),'later AC0 index')
            later.append(dict(arch=arch,bits=bits,old_sha256=sha(d/'old.s'),new_sha256=sha(d/'new.s')))
    result=dict(schema='gcc-pdp6-index-ac0-v236',parent_sha256=sha(PARENT),old_cc1_sha256=sha(oldcc),cc1_sha256=sha(cc),script_sha256=sha(Path(__file__)),source_sha256=sha(src),old_md_sha256=sha(a.old_source),md_sha256=sha(md),rows=rows,later_cpu_controls=later,guest_runs=2*len(rows),new_positive_guest_runs=32,old_negative_guest_runs=40,new_guest_cases=2*sum(r['cases'] for r in rows if r['tag']=='new'),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 32 positive guest runs, 40 old negative runs, four later CPU compile controls',flush=True)


if __name__=='__main__':main()
