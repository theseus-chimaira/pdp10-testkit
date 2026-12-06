#!/usr/bin/env python3
"""Join emitted stack forms to full-width EA and transfer schedule.

The retained host DAS toolchain remains bound to its exact historical
sources. Concurrent native-stage source changes are recorded, not
silently requalified.
"""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-BLT-PRICE-FINAL-20261206-V214.json'
OLD=M/'PDP6-GCC-EMITTED-PRICE-FINAL-20261206-V208.json'
LEDGER=M/'PDP6-GCC-EMITTED-PRICE-20261206-V208.json.gz'
SOURCE=ROOT/'misc/compat/test-aap-price-stack-v215.c'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-address-price-v209.py'))
sha,require=V['sha'],V['require']
WORD,HALF=V['WORD'],V['HALF']
EA=ROOT/'tools/derive-pdp6-ea-price-v1.py'
TRANSFER=ROOT/'tools/derive-pdp6-transfer-price-v1.py'


DRIFT={
 'das/Makefile':('candidate-v1/Makefile','726b00791f3233d1a0e7c59b5c41dcb7ea7ba24fe45aba9010b1edb687a275ee'),
 'das/das.c':('das.c','7c130b06562d7e0490b9f0d57beef93b68d768c72a5917520c868999b766d5f1'),
 'das/das_native_runtime.h':('das_native_runtime.h','5adedda5c99a2cfb540a5979cb1739a7fdb15af67bcb8d5c7f3754c46705bc67')}


def source_check(root,prior,snapshot):
    delta={}
    for n,h in prior['source_sha256'].items():
        if n in DRIFT:
            saved,new=DRIFT[n]
            require(sha(snapshot/saved)==h,'frozen source drift '+n)
            require(sha(root/n)==new,'current source drift '+n)
            delta[n]=dict(retained_sha256=h,current_sha256=new,snapshot=saved)
        else:require(sha(root/n)==h,'source drift '+n)
    return delta


def cases(forms):
    ends=(0,1,2,3,7,10,12,13,14,16,17,31,63,127,255,511,639,1023,2047,4095,8191,16382)
    counts=(0,1,0o377777,0o400000,0o777000,0o777377,0o777757,0o777767,0o777773,0o777775,0o777776,0o777777)
    indices=(0,1,WORD,1<<35,0o777777000001,0o123456543210,0o525252525252,HALF)
    key=0
    for code,ac,ind,x,loc,alias,rel in forms:
        op=int(code,8)
        require(ac==15 and not ind and alias=='none','stack form')
        for end in ends:
            top=end+1
            if top==15 or top in (0o1000,0o1001):continue
            if op==0o260:
                eas=[0o1100] if loc=='core' else [0o1100,6]
            elif op==0o263:eas=[0,3,14]
            elif loc=='ac':eas=[0,3,14]+([top] if top<15 else [])
            else:eas=[0,3,14,0o1200,top]
            for ea in sorted(set(eas)):
                if op==0o260 and (ea==top or ea==x):continue
                if op in (0o261,0o262) and ea==15:continue
                pc=ea if op==0o260 else 0o1100 if op==0o263 else 0o1001
                if top==pc:continue
                for count in counts:
                    sp=(count<<18)|end
                    for index in indices if x else (0,):
                        y=(ea-index)&HALF
                        data=0o123456701234 if op!=0o263 else 0o765432001100
                        seed=(key%16)
                        yield key,op,x,y,ea,pc,sp,index,data,seed
                        key+=1


def predict(v,ea_model):
    key,op,x,y,ea,pc,sp,index,data,seed=v
    resolved,t,mem=ea_model['address_ticks']([(y,index if x else None,False)])
    require(resolved==ea,'EA reconstruction')
    tr=ea_model['transfer'];pushed=(sp+0o1000001)&WORD;top=pushed&HALF
    t=mem.read(t,15)
    if op in (0o260,0o261):
        t=mem.read(t+100,ea)+200 if op==0o261 else t+300
        t+=tr.pair_increment_delay(sp)+800
        t=mem.write(t,top)
    else:
        t=mem.read(t+200,top)+300
        t+=200+tr.pair_increment_delay(~pushed&WORD)+800
        if op==0o262:t=mem.write(t,ea)
    return int(op in (0o260,0o263)),mem.write(t+100,15)


def check(rows,expected):
    remaining=dict(expected)
    for r in rows:
        k=int(r['parameter']);want=remaining.pop(k,None)
        got=(int(r['opcode_octal'],8),int(r['control_transfer']),int(r['ticks']))
        require(r['form']=='stack-v215' and want==got,
                'case %d: expected %r got %r'%(k,want,got))
    require(not remaining,'missing samples: %d'%len(remaining))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output','snapshot'):p.add_argument('--'+n,type=Path,required=True)
    args=p.parse_args();root=ROOT.parent
    prior,old=(json.loads(p.read_text()) for p in (PARENT,OLD))
    require(prior['parent_sha256']==sha(M/'PDP6-GCC-MULDIV-PRICE-FINAL-20261206-V213.json'),'v214 lineage')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'v214 evidence drift '+n)
    require(sha(LEDGER)==old['manifests'][LEDGER.name],'ledger hash')
    raw=gzip.decompress(LEDGER.read_bytes());require(hashlib.sha256(raw).hexdigest()==old['emitted_uncompressed_sha256'],'ledger contents')
    emitted=json.loads(raw);del raw
    delta=source_check(root,prior,args.snapshot)
    for n,h in prior['tools_sha256'].items():require(sha(args.prefix/'bin'/n)==h,'tool drift '+n)
    lib=args.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    require(sha(lib/'cc1')==emitted['cc1_sha256'],'cc1 drift')
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive drift '+n)
    for n,h in old['timing_manifest_sha256'].items():require(sha(M/n)==h,'timing drift '+n)
    forms=[r['form'] for r in emitted['forms'] if r['family']=='stack' and r['status']=='context-family']
    require(len(forms)==9 and len({tuple(f) for f in forms})==9,'stack inventory')
    cpu=root/'pdp6';cc=Path(shutil.which('cc')).resolve()
    inputs=[SOURCE,Path(__file__),ROOT/'tools/audit-gcc-pdp6-address-price-v209.py',
            ROOT/'misc/compat/test-aap-price-operands-v1.c',ROOT/'misc/compat/test-aap-price-control-v1.c',
            EA,TRANSFER,cpu/'emu/apr.c',cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c']
    inputs+=sorted((cpu/'emu').glob('*.h'))+sorted((cpu/'tools').glob('*.h'))
    sources={str(n.resolve().relative_to(root)):sha(n) for n in inputs}
    ea=runpy.run_path(str(EA));tr=runpy.run_path(str(TRANSFER))
    h1=tr['check'](M/'PDP6-PRICE-TRANSFER-20261203-V1.tsv');h2=tr['check'](M/'PDP6-PRICE-TRANSFER-20261203-V2.tsv',True)
    args.work.mkdir();exe,vectors,data,log=[args.work/n for n in ('probe-v215','vectors-v215.txt','samples-v215.tsv','probe-v215.log')]
    expected={};stats=dict(indexed=0,stack_fast=0,stack_core=0,operand_top_alias=0,index_top_alias=0,index_operand_alias=0,overflow=0,transfer=0)
    with vectors.open('x',encoding='ascii') as out:
        for v in cases(forms):
            key,op,x,y,addr,pc,sp,index,value,seed=v
            transfer,t=predict(v,ea);expected[key]=(op,transfer,t)
            out.write('%d %03o %d %06o %06o %06o %012o %012o %012o %d\n'%v)
            top=(sp+0o1000001)&HALF
            stats['indexed']+=bool(x);stats['stack_fast']+=top<16;stats['stack_core']+=top>=16
            stats['operand_top_alias']+=op in (0o261,0o262) and addr==top
            stats['index_top_alias']+=bool(x and x==top)
            stats['index_operand_alias']+=bool(x and op==0o261 and x==addr)
            stats['overflow']+=(sp>>18)==HALF;stats['transfer']+=transfer
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections',
                    '-I'+str(cpu/'emu'),SOURCE,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c',
                    '-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    with vectors.open('rb') as src,data.open('xb') as out,log.open('xb') as err:
        subprocess.run([exe],stdin=src,stdout=out,stderr=err,check=True,timeout=240)
    with data.open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
    check(rows,expected)
    bad=dict(rows[0]);bad['ticks']=str(int(bad['ticks'])+1)
    controls=[('missing',rows[:-1]),('duplicate',rows+[rows[0]]),('wrong-tick',[bad]+rows[1:])]
    for name,corrupted in controls:
        try:check(corrupted,expected)
        except ValueError:pass
        else:raise ValueError('negative control accepted: '+name)
    for n,h in sources.items():require(sha(root/n)==h,'probe source drift '+n)
    require(source_check(root,prior,args.snapshot)==delta,'publication source drift')
    report=dict(schema='gcc-pdp6-stack-price-v215',parent_sha256=sha(PARENT),ledger_sha256=sha(LEDGER),
                cc1_sha256=emitted['cc1_sha256'],source_sha256=sources,host_cc_sha256=sha(cc),probe_sha256=sha(exe),
                vectors_sha256=sha(vectors),samples_sha256=sha(data),log_sha256=sha(log),forms=forms,
                samples=len(rows),statistics=stats,historical_transfer_samples=h1+h2,retained_source_drift=delta,current_das_requalified=False,
                negative_controls=[n for n,_ in controls],scope='executive, core code, one 16K core bank, fast ACs; actual emitted direct/indexed stack shapes, nonwrapping RH, selected counter values, executive return flags, no interrupts',source_complete=False,deployment_ready=False)
    with args.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'intervals;',len(forms),'forms;',stats)


if __name__=='__main__':main()
