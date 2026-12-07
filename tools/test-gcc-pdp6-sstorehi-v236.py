#!/usr/bin/env python3
"""Check the repaired sign-extension store recognizer and emitted word.

This is a synthetic RTL test, not a claim that C naturally selects the
pattern. Compare the old and new recognizers on both operand classes;
then execute the new actual output against the v231 machine oracle.
"""
import argparse
import csv
import json
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-word-v231.py'))
sha,require=V['sha'],V['require']
SOURCE=ROOT/'misc/compat/test-aap-price-static-word-v231.c'


def script(arch,bits,new):
    s='''set pagination off
set confirm off
break output_asm_insn
run -quiet -march=%s -mlong-long-%dbit -O2 seed.c -o seed.s
disable 1
set $saved_recog=(void*)malloc(sizeof(recog_data))
call (void*)memcpy($saved_recog,&recog_data,sizeof(recog_data))
set $d=gen_rtx_MEM(SImode,gen_rtx_REG(SImode,7))
set $r=gen_rtx_REG(HImode,1)
set $m=gen_rtx_MEM(HImode,gen_rtx_REG(SImode,14))
set $s=gen_rtx_fmt_ee(SET,VOIDmode,$d,gen_rtx_fmt_e(SIGN_EXTEND,SImode,$r))
printf "SIGN_REG %%d\\n",(int)recog($s,(rtx)0,(int*)0)
set $s=gen_rtx_fmt_ee(SET,VOIDmode,$d,gen_rtx_fmt_e(SIGN_EXTEND,SImode,$m))
printf "SIGN_MEM %%d\\n",(int)recog($s,(rtx)0,(int*)0)
'''%(arch,bits)
    if new:
        s+='''set $saved=asm_out_file
set $alt=which_alternative
set $file=(FILE*)fopen("store.s","w")
set asm_out_file=$file
set $ops=(rtx*)malloc(2*sizeof(rtx))
set which_alternative=0
set $template=get_insn_template(82,(rtx)0)
set $ops[0]=$d
set $ops[1]=$r
call output_asm_insn($template,$ops)
set $ops[0]=gen_rtx_MEM(SImode,gen_rtx_CONST_INT(VOIDmode,640))
set $ops[1]=gen_rtx_REG(HImode,7)
call output_asm_insn($template,$ops)
set $ops[0]=gen_rtx_MEM(SImode,gen_rtx_REG(SImode,14))
set $ops[1]=gen_rtx_REG(HImode,14)
call output_asm_insn($template,$ops)
call (int)fclose($file)
set asm_out_file=$saved
set which_alternative=$alt
call (void)free($ops)
'''
    return s+'call (void*)memcpy(&recog_data,$saved_recog,sizeof(recog_data))\ncall (void)free($saved_recog)\ncontinue\n'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-prefix','regression','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir();prior=json.loads((M/'PDP6-GCC-COUNT-CONTEXT-FINAL-20261206-V235.json').read_text());reg=json.loads(a.regression.read_text());require(reg['script_sha256']==sha(ROOT/'tools/test-gcc-pdp6-index-ac0-v236.py'),'regression script');lib=Path('lib/gcc-lib/pdp10-dec-none/3.2/cc1');require(sha(a.prefix/lib)==reg['cc1_sha256'] and sha(a.old_prefix/lib)==reg['old_cc1_sha256']==prior['driver_selection']['cc1'],'compiler identity');require(sha(a.prefix/'bin/das')==prior['tools_sha256']['das'],'DAS identity')
    model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'));O=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'));gdb=Path(shutil.which('gdb'));rows=[];vectors=[]
    for arch in ('base','pdp6'):
        for bits in (71,72):
            for tag,prefix in (('old',a.old_prefix),('new',a.prefix)):
                d=w/('%s-%s-%d'%(tag,arch,bits));d.mkdir();(d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n');(d/'probe.gdb').write_text(script(arch,bits,tag=='new'));subprocess.run([prefix/lib,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True,timeout=60)
                with (d/'gdb.log').open('wb') as f:subprocess.run([gdb,'-nx','-batch','-x','probe.gdb',prefix/lib],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
                log=(d/'gdb.log').read_text();require(('SIGN_REG 82\nSIGN_MEM -1\n' if tag=='new' else 'SIGN_REG -1\nSIGN_MEM 82\n') in log and 'exited normally' in log,'recognition '+d.name);require(sha(d/'seed.s')==sha(d/'plain.s'),'seed drift');r=dict(tag=tag,arch=arch,bits=bits,log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s'))
                if tag=='new':
                    src=d/'store-wrapped.s';src.write_text('.text\n'+(d/'store.s').read_text());obj=d/'store.dobj';subprocess.run([prefix/'bin/das','-c','-o',obj,src],check=True,timeout=60);o=O['object_data'](O['words'](obj));specs=((1,7,0),(7,0,0o1200),(14,14,0));want=tuple((0o572<<27)|(ac<<23)|(x<<18)|y for ac,x,y in specs);require(o['text']==want and not o['relocs'] and not o['data'],'actual HRREM encoding');r.update(object_sha256=sha(obj),printer_sha256=sha(d/'store.s'))
                    for ac,x,y in specs:
                        for k in (0,1,0o377777,0o400000,0o400001,0o777777,*[1<<b for b in range(18)]):
                            # For x==ac preserve physical consistency: the
                            # low half simultaneously selects the operand.
                            # Use only valid installed addresses in this alias.
                            for hi in (0,0o525252):
                                av=(hi<<18)|k;idx=av if x==ac else 0o1200 if x else 0;ea=(y+idx)&0o777777
                                if ea>=0o40000 or ea in (0o1000,0o1001,0o1002):continue
                                bv=av if ea==ac else idx if x and ea==x else 0o765432107654;vectors.append((0o572,ac,x,0,y,ea,0,av,bv,idx))
                rows.append(r)
    cpu=ROOT.parent/'pdp6';cc=Path(shutil.which('cc'));vec=w/'vectors.tsv';data=w/'samples.tsv';exe=w/'probe';expected={}
    with vec.open('x') as f:
        for k,v in enumerate(vectors):
            op,ac,x,ind,y,ea,ptr,av,bv,index=v;expected[k]=(op,0,model['word_ticks'](op,ac,av,bv,[(y,index if x else None,False)]));f.write(('%d %03o %d %d %d %06o %06o %06o %012o %012o %012o\n')%((k,)+v))
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),SOURCE,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    with vec.open('rb') as i,data.open('xb') as o,(w/'probe.log').open('xb') as e:subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=120)
    with data.open() as f:V['compare'](list(csv.DictReader(f,delimiter='\t')),expected)
    result=dict(schema='gcc-pdp6-sstorehi-v236',parent_sha256=reg['parent_sha256'],regression_sha256=sha(a.regression),script_sha256=sha(Path(__file__)),cc1_sha256=reg['cc1_sha256'],old_cc1_sha256=reg['old_cc1_sha256'],rows=rows,samples=len(vectors),samples_sha256=sha(data),vectors_sha256=sha(vec),source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 8 recognizer configurations, 12 actual HRREM printer words,',len(vectors),'machine intervals',flush=True)


if __name__=='__main__':main()
