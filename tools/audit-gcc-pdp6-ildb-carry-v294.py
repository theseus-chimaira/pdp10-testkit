#!/usr/bin/env python3
"""Check all installed-bank local address carry lengths for ILDB 0,(17).

Extend the calibrated no-carry endpoint model with the independent
word-increment carry delay. Both ILDB paths move with the increment
completion; the subsequent core request cannot start before the pointer
update. This is a bounded direct-inner-address fixture, not a general
byte instruction timing model.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-ildb-v293.py'))
sha,load,require=(V[k] for k in ('sha','load','require'))
WORD,HALF=V['WORD'],V['HALF']
ANCHOR='dbb00b232ca755faff7a02f8fae5556a1f9e0868e3bf24a3818158d6cc824a74'


def vectors():
    # Carry length 9 uses 03000 instead of 01000 (instruction fetch).
    # All results stay within the installed 16K-word core bank.
    for n in range(14):
        ea=(3 if n==9 else 1)<<n
        for ptr in (0,3,0o1200,0o1201):
            for s in range(1,37):
                # Full width domain, first and last rollover positions.
                for p in sorted({0,s-1}):
                    bp=(p<<30)|(s<<24)|(ea-1)
                    high=(0,WORD^HALF)[(s+n+p)%2]
                    yield (ptr,ea,p,s,ptr|high,
                           (0,WORD,0o525252525252,0o123456701234)[(n+s+p)%4],
                           bp if ptr==0 else 0o765432123456)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','base-report','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    require(sha(a.base_report)==ANCHOR,'v293 report identity')
    base=load(a.base_report)
    cc1=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc1)==base['cc1_sha256'],'compiler')
    require(sha(V['SOURCE'])==base['oracle_sha256'] and
            sha(ROOT/'tools/audit-gcc-pdp6-ildb-v293.py')==base['script_sha256'],'base oracle')
    for n,h in base['source_sha256'].items():require(sha(ROOT.parent/n)==h,'model source '+n)
    word_model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
    word_report=load(M/'PDP6-GCC-STATIC-WORD-20261206-V231.json')
    model_name='pdp10-testkit/tools/derive-pdp6-word-price-v1.py'
    require(sha(ROOT.parent/model_name)==word_report['source_sha256'][model_name],'increment model')
    model=runpy.run_path(str(ROOT/'tools/derive-pdp6-byte-price-v1.py'))
    components={(int(op,8),ptr,data,outer,inner,roll):(b,f)
                for op,ptr,data,outer,inner,roll,b,f in model['derive']()}
    require(len(components)==400,'component domain')
    source=V['SOURCE'].read_text()
    old='/* Restrict rollover to no carry past the low address bit.\n         * All direct postincrement data addresses remain installed. */\n        assert(!roll || (ea & 1));'
    require(source.count(old)==1,'oracle extension site')
    source=source.replace(old,'/* Rollover may propagate through the local address field. */\n        assert(!roll || ea > 0);')
    src=a.work/'test-aap-price-ildb-carry-v294.c'
    src.write_text(source)
    vec=a.work/'vectors.tsv';timing={};wanted={};domain=Counter()
    with vec.open('x') as out:
        for i,v in enumerate(vectors()):
            ptr,ea,p,s,index,value,ac=v
            require(p<s and 0<ea<0o40000,'rollover domain')
            n=(ea&-ea).bit_length()-1
            extra=word_model['increment_ticks'](ea-1)-word_model['increment_ticks'](0)
            require(extra==max(0,20*n-15),'increment model projection')
            b,f=components[(0o134,'core' if ptr>=16 else 'ac','core' if ea>=16 else 'ac',1,0,1)]
            timing[i]=(36-s)*75+max(b+75*(s-1),f)+extra
            wanted[i]=V['requests'](v)
            domain['carry_%02d'%n]+=1
            domain['width_%02d'%s]+=1
            domain['pointer_ac' if ptr<16 else 'pointer_core']+=1
            if ptr==0:domain['pointer_result_alias']+=1
            if ea==ptr:domain['pointer_data_alias']+=1
            out.write(('%d %06o %06o %d %d %012o %012o %012o\n')%((i,)+v))
    require(all(domain['carry_%02d'%n]>0 for n in range(14)),'carry coverage')
    cpu=ROOT.parent/'pdp6';cc=Path(shutil.which('cc')).resolve();exe=a.work/'probe'
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections',
                    '-I'+str(cpu/'emu'),'-I'+str(ROOT/'misc/compat'),src,cpu/'emu/mem.c',
                    cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    for tag in ('samples','repeat'):
        with vec.open('rb') as i,(a.work/(tag+'.tsv')).open('xb') as o,(a.work/(tag+'.log')).open('xb') as e:
            subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=240)
    require(sha(a.work/'samples.tsv')==sha(a.work/'repeat.tsv') and
            sha(a.work/'samples.log')==sha(a.work/'repeat.log'),'repeat')
    with (a.work/'samples.tsv').open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
    lines=(a.work/'samples.log').read_text().splitlines()
    V['check_trace'](lines,wanted);V['check_timing'](rows,timing)
    # A model ignoring carry must fail on a positive-carry case.
    wrong=dict(timing)
    for i,v in enumerate(vectors()):
        if v[1]==2:wrong[i]-=5;break
    V['reject'](V['check_timing'],(rows,),wrong)
    V['reject'](V['check_trace'],(lines[:-1],lines[:2]+[lines[1]]+lines[2:]),wanted)
    require(sha(cc1)==base['cc1_sha256'],'compiler drift')
    for n,h in base['source_sha256'].items():require(sha(ROOT.parent/n)==h,'model drift '+n)
    report=dict(schema='gcc-pdp6-ildb-carry-v294',parent_report_sha256=ANCHOR,
                cc1_sha256=sha(cc1),script_sha256=sha(__file__),generated_oracle_sha256=sha(src),
                increment_model_sha256=sha(ROOT.parent/model_name),samples=len(rows),requests=5*len(rows),
                domain=dict(domain),max_extra_ticks=245,negative_controls=3,repeat_identical=True,
                artifacts={n:sha(a.work/n) for n in ('vectors.tsv','samples.tsv','samples.log','repeat.tsv','repeat.log','probe',src.name)},
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',len(rows),'intervals,',5*len(rows),'requests, carry lengths 0..13',flush=True)


if __name__=='__main__':main()
