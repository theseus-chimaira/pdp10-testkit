#!/usr/bin/env python3
"""Exercise the actual *DIV literal alternative before and after repair.

The RTL divisor is SI, even though the dividend/result is a DI pair.
Do not substitute a hand-written DIV for the generated template. Verify
pool words and relocations, then run the printed instructions in both
PDP-6 guest models. This is a synthetic emitter regression, not a
claim that ordinary C reaches this combine pattern.
"""
import argparse
import csv
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-MOVE-ARITH-FINAL-20261206-V239.json'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-move-arith-v239.py'))
G=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C,O,L,guest=(G[k] for k in ('C','O','L','guest'))
sha,load,require=V['sha'],V['load'],V['require']
WORD=(1<<36)-1
SIGN=1<<35
DIVISORS=(262145,123456789,SIGN-1,-3,-262145,-123456789)
ACS=(1,4,11)


def pair(n):
    h=(n//SIGN)&WORD
    return h,(n&(SIGN-1))|(h&SIGN)


def fixtures(b):
    # First case distinguishes the old zero/-1 divisor even if the
    # machine leaves its AC pair unchanged on division failure.
    for q,r in ((3,2),(-3,-2),(0,1),(17,0),(-17,0),(131071,1),(-131071,-1)):
        n=q*b
        r=abs(r)%abs(b)*(-1 if n<0 else 1)
        n+=r
        yield (*pair(n),q&WORD,r&WORD)


def cases():
    for ac in ACS:
        for b in DIVISORS:
            yield dict(id='define_insn:*DIV/alt2',code=184,alt=2,operands={0:('reg','DI',ac),1:('reg','DI',ac),2:('const','VOID',b)},predicates={0:'register_operand',1:'register_operand',2:'general_operand'},constraints={0:'r',1:'0',2:'i'},modes={0:'DI',1:'DI',2:'SI'},guard='TARGET_71BIT',ac=ac,divisor=b)


def script(rows,arch):
    s=V['gdb_script'](rows,71,arch)
    old="    elif guard and 'pdp10_const_ok_for_letter_p' not in guard:raise RuntimeError('unknown guard '+guard)"
    require(old in s,'guard hook')
    # The profile guard is independently bound to the generated MD
    # inventory. This invocation explicitly selects the 71-bit ABI.
    return s.replace(old,"    elif guard!='TARGET_71BIT':raise RuntimeError('unknown guard '+guard)")


def octlit(x):return '[0%o]'%(x&WORD)


def oracle(rows,lines,negative=None):
    out=['.text','.globl main','main:'];k=0
    for c,insn in zip(rows,lines):
        b,ac=c['divisor'],c['ac']
        if negative is not None and (b!=negative or ac!=1):continue
        for h,l,q,r in fixtures(b):
            k+=1;out+=[' movei 0,%o'%k,' movem 0,fail_id',' move 0,[0123456701234]',' move %o,%s'%(ac,octlit(h)),' move %o,%s'%(ac+1,octlit(l)),' jfcl 17,.+1',insn,' came %o,%s'%(ac,octlit(q)),' jrst failed',' came %o,%s'%(ac+1,octlit(r)),' jrst failed',' came 0,[0123456701234]',' jrst failed']
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1']
    return '\n'.join(out)+'\n',k


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-prefix','old-source','build-gcc','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir();prior=load(PARENT);root=ROOT.parent
    require(sha(PARENT)=='9f43f64033537f8bc804bfa71e014d7f9df1f6384960eea52d9584b7b5f6c6c6','parent')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'manifest '+n)
    md=root/'pdp10-gcc/gcc/config/pdp10/pdp10.md';key='pdp10-gcc/gcc/config/pdp10/pdp10.md';require(sha(a.old_source)==prior['source_sha256'][key],'old MD')
    old=a.old_source.read_text();i=old.index('(define_insn "*DIV"');j=old.index('\n(define_insn',i+1);require(old[i:j].count('div %0,[%D2]')==1 and old[:i]+old[i:j].replace('div %0,[%D2]','div %0,[%2]')+old[j:]==md.read_text(),'exact repair')
    librel=Path('lib/gcc-lib/pdp10-dec-none/3.2');oldcc=a.old_prefix/librel/'cc1';cc=a.prefix/librel/'cc1';require(sha(oldcc)==prior['driver_selection']['cc1'] and sha(cc)==sha(a.build_gcc/'cc1')!=sha(oldcc),'compiler identity')
    def bind():
        drift={}
        for n,h in prior['source_sha256'].items():
            cur=sha(root/n)
            if n==key:require(cur==sha(md),'MD identity');continue
            if cur==h:continue
            d=prior['retained_source_drift'][n];require(d['retained_sha256']==h,'retained source '+n)
            if 'snapshot' in d:require(sha(Path(d['snapshot']))==h,'snapshot '+n)
            else:
                repo,rel=n.split('/',1);blob=subprocess.check_output(['git','-C',root/repo,'show',d['commit']+':'+rel]);import hashlib;require(hashlib.sha256(blob).hexdigest()==h,'committed source '+n)
            drift[n]=dict(d,current_sha256=cur)
        for p in (a.prefix,a.old_prefix):
            require(not (p/'bin/kcc').exists(),'KCC isolation')
            for n,h in prior['tools_sha256'].items():
                if n!='kcc':require(sha(p/'bin'/n)==h,'tool '+n)
            for n,h in prior['archive_sha256'].items():require(sha(p/librel/n)==h,'archive '+n)
        return drift
    drift=bind();rows=list(cases());groups=[];vectors=[];gdb=shutil.which('gdb')
    for tag,prefix in (('old',a.old_prefix),('new',a.prefix)):
        for arch in ('base','pdp6'):
            d=w/(tag+'-'+arch);d.mkdir();compiler=prefix/librel/'cc1';(d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n');(d/'probe.gdb').write_text(script(rows,arch));subprocess.run([compiler,'-quiet','-march='+arch,'-mlong-long-71bit','-O2','seed.c','-o','plain.s'],cwd=d,check=True,timeout=60)
            with (d/'gdb.log').open('wb') as f:subprocess.run([gdb,'-nx','-batch','-x','probe.gdb',compiler],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
            require('PRINT_DONE 18\n' in (d/'gdb.log').read_text() and 'exited normally' in (d/'gdb.log').read_text() and sha(d/'seed.s')==sha(d/'plain.s'),'printer completeness')
            lines=(d/'printer.s').read_text().splitlines();require(len(lines)==18,'printer rows');src=d/'wrapped.s';src.write_text('.text\n'+(d/'printer.s').read_text());obj=d/'probe.dobj';subprocess.run([prefix/'bin/das','-c','-o',obj,src],check=True,timeout=60);o=O['object_data'](O['words'](obj));text=o['text'];require(not o['data'] and not o['bss'] and len(o['relocs'])==18,'pool domain');rel={r[3]:r for r in o['relocs']};used=set()
            for k,c in enumerate(rows):
                ac,b=c['ac'],c['divisor'];require(text[k]==(0o234<<27)|(ac<<23),'instruction encoding');sec,typ,target,off,sym,add=rel[k];require((sec,typ,target,sym)==(1,1,1,0) and add>=18,'literal relocation');want=(b&WORD,) if tag=='new' else ((b>>36)&WORD,b&WORD);require(tuple(text[add:add+len(want)])==want,'literal contents');used.update(range(add,add+len(want)))
                if tag=='new':
                    for h,l,q,r in fixtures(b):vectors.append((ac,0o2000+add,h,l,b&WORD,q,r))
            require(used==set(range(18,len(text))),'literal extent');groups.append(dict(tag=tag,arch=arch,printer_sha256=sha(d/'printer.s'),object_sha256=sha(obj),seed_sha256=sha(d/'seed.s'),script_sha256=sha(d/'probe.gdb'),literal_words=len(used)))
    def run(t):
        tag,arch,negative=t;prefix=a.prefix if tag=='new' else a.old_prefix;bin=prefix/'bin';d=w/('%s-%s-%s'%(tag,arch,negative if negative is not None else 'all'));d.mkdir();env=dict(os.environ,PDP10_PREFIX=str(prefix));lines=(w/(tag+'-'+arch)/'printer.s').read_text().splitlines();text,n=oracle(rows,lines,negative);src=d/'oracle.s';src.write_text(text);objects=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            o=d/('%d.dobj'%i);L['run']([bin/'das','-c','-o',o,s],d/('%d-as.log'%i),env);objects.append(o)
        L['run']([bin/'dlink','--integer-abi=71','-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env);addr,link=C['replay'](objects,{},d,(),False);want=(1,1) if negative is not None else (0,0);logs=guest(bin,d,addr,env,want,False)
        return dict(tag=tag,arch=arch,negative=negative,cases=n,expected=list(want),source_sha256=sha(src),objects=[sha(o) for o in objects],image_sha256=sha(d/'guest.dxr'),map_sha256=sha(d/'guest.map'),**logs)
    tasks=[('new',arch,None) for arch in ('base','pdp6')]+[('old',arch,b) for arch in ('base','pdp6') for b in DIVISORS]
    with ThreadPoolExecutor(max_workers=4) as ex:guests=list(ex.map(run,tasks))
    # Exact linked literal contents have already been checked; isolate
    # the same instruction with its core operand at a fixed valid base.
    M213=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-muldiv-price-v213.py'));EA=runpy.run_path(str(ROOT/'tools/derive-pdp6-ea-price-v1.py'));carry=EA['transfer'].carry_extra;fixed=12991;cpu=root/'pdp6';vec=w/'vectors.tsv';data=w/'samples.tsv';exe=w/'probe';expected={}
    with vec.open('x') as out:
        for k,(ac,ea,h,l,b,q,r) in enumerate(vectors):
            oq,orr,t=M213['division'](h,l,b,True,carry);require((oq,orr)==(q,r),'independent division result');expected[k]=(0o234,fixed+t);out.write('%d 234 %d 0 %06o %06o %d %012o %012o %012o 000000000000 %012o %012o\n'%(k,ac,ea,ea,fixed,h,l,b,q,r))
    subprocess.run([shutil.which('cc'),'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),M213['SOURCE'],cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    for out in (data,w/'repeat.tsv'):
        with vec.open('rb') as i,out.open('xb') as o,(w/'probe.log').open('ab') as e:subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=120)
    require(sha(data)==sha(w/'repeat.tsv'),'sample repeat');M213['check'](list(csv.DictReader(data.open(),delimiter='\t')),expected);end=bind()
    result=dict(schema='gcc-pdp6-div-literal-v240',parent_sha256=sha(PARENT),script_sha256=sha(Path(__file__)),old_cc1_sha256=sha(oldcc),cc1_sha256=sha(cc),old_md_sha256=sha(a.old_source),md_sha256=sha(md),profiles=groups,guests=guests,positive_guest_runs=4,negative_guest_runs=24,positive_checks=504,samples=len(vectors),samples_sha256=sha(data),vectors_sha256=sha(vec),retained_source_drift=end,measurement_source_drift=drift,source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 4 positive / 24 old-negative guest runs;',len(vectors),'exact division intervals',flush=True)


if __name__=='__main__':main()
