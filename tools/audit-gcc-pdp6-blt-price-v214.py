#!/usr/bin/env python3
"""Join actual emitted BLT shapes to the existing transfer schedule.

Use a full-width initial EA, actual AC and X, nonwrapping blocks,
ordered forward overlap semantics and single-bank occupancy. The
final architectural value of the BLT control register is unspecified.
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
PARENT=M/'PDP6-GCC-MULDIV-PRICE-FINAL-20261206-V213.json'
OLD=M/'PDP6-GCC-EMITTED-PRICE-FINAL-20261206-V208.json'
LEDGER=M/'PDP6-GCC-EMITTED-PRICE-20261206-V208.json.gz'
SOURCE=ROOT/'misc/compat/test-aap-price-blt-v214.c'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-address-price-v209.py'))
sha,require=V['sha'],V['require']
WORD,HALF=V['WORD'],V['HALF']
EA=ROOT/'tools/derive-pdp6-ea-price-v1.py'
TRANSFER=ROOT/'tools/derive-pdp6-transfer-price-v1.py'
CALLEE=ROOT/'tools/derive-pdp6-callee-blt-price-v18.py'


def cases(forms):
    pairs=((0o1200,0o1600),(0o1200,0o1201),(0o1201,0o1200),
           (0o1200,0o1200),(0o1770,0o3770),(0o3770,0o1770),
           (0o17770,0o27770),(0o37700,0o37600),
           (0o10,0o1200),(0o1200,0o10),(2,0o10),(0o10,2),
           (0o13,0o14),(0o14,0o13),(0o17,0o3000),(0o3000,0o17),
           (0o3000,0o7777),(0o7777,0o3000))
    lengths=(1,2,3,4,5,7,8,9,15,16,17,31,32,33,63,64,65,96,100)
    indices=(0,1,WORD,1<<35,0o777777000001,0o123456543210,0o525252525252,HALF)
    key=0
    for code,ac,ind,x,loc,alias,rel in forms:
        require(code=='251' and not ind and not rel and alias=='none','BLT shape')
        require((loc=='effective-unknown')==bool(x),'BLT address class')
        for src,dst in pairs:
            for n in lengths:
                end=dst+n-1
                if max(src,dst)+n>0o40000:continue
                if not x and not (end<16 and end!=ac):continue
                # The control AC may be read/written as a block cell,
                # but its final value is unspecified. Keep it outside
                # the transfer for the qualified ordinary domain.
                if src<=ac<src+n or dst<=ac<dst+n:continue
                for index in indices if x else (0,):
                    y=(end-index)&HALF
                    yield key,ac,x,y,src,dst,n,end,index
                    key+=1


def predict(v,ea):
    key,ac,x,y,src,dst,n,end,index=v
    resolved,t,mem=ea['address_ticks']([(y,index if x else None,False)])
    require(resolved==end,'BLT effective end')
    tr=ea['transfer']
    t=mem.read(t,ac)+200
    for i in range(n):
        s,d=src+i,dst+i
        t=mem.read(t,s)+300
        t=mem.write(t,d)+300
        t+=365+tr.carry_extra(~d&WORD,end)+200
        t+=tr.pair_increment_delay((s<<18)|d)
        if i+1<n:t+=300
    return t


def check(rows,expected):
    remaining=dict(expected)
    for r in rows:
        k=int(r['parameter']);want=remaining.pop(k,None)
        got=int(r['ticks'])
        require(r['form']=='blt-v214' and r['opcode_octal']=='251' and r['control_transfer']=='0' and want==got,
                'case %d: expected %r got %r'%(k,want,got))
    require(not remaining,'missing samples: %d'%len(remaining))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    args=p.parse_args();root=ROOT.parent
    prior,old=(json.loads(p.read_text()) for p in (PARENT,OLD))
    require(prior['parent_sha256']==sha(M/'PDP6-GCC-BYTE-PRICE-FINAL-20261206-V212A.json'),'v213 lineage')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'v213 evidence drift '+n)
    require(sha(LEDGER)==old['manifests'][LEDGER.name],'ledger hash')
    raw=gzip.decompress(LEDGER.read_bytes());require(hashlib.sha256(raw).hexdigest()==old['emitted_uncompressed_sha256'],'ledger contents')
    emitted=json.loads(raw);del raw
    for n,h in prior['source_sha256'].items():require(sha(root/n)==h,'source drift '+n)
    for n,h in prior['tools_sha256'].items():require(sha(args.prefix/'bin'/n)==h,'tool drift '+n)
    lib=args.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    require(sha(lib/'cc1')==emitted['cc1_sha256'],'cc1 drift')
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive drift '+n)
    for n,h in old['timing_manifest_sha256'].items():require(sha(M/n)==h,'timing drift '+n)
    forms=[r['form'] for r in emitted['forms'] if r['family']=='block-length-overlap' and r['status']=='context-family']
    require(len(forms)==10 and len({tuple(f) for f in forms})==10,'BLT inventory')
    cpu=root/'pdp6';cc=Path(shutil.which('cc')).resolve()
    inputs=[SOURCE,Path(__file__),ROOT/'tools/audit-gcc-pdp6-address-price-v209.py',
            ROOT/'misc/compat/test-aap-price-operands-v1.c',ROOT/'misc/compat/test-aap-price-control-v1.c',
            EA,TRANSFER,CALLEE,cpu/'emu/apr.c',cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c']
    inputs+=sorted((cpu/'emu').glob('*.h'))+sorted((cpu/'tools').glob('*.h'))
    sources={str(n.resolve().relative_to(root)):sha(n) for n in inputs}
    ea=runpy.run_path(str(EA));tr=runpy.run_path(str(TRANSFER));callee=runpy.run_path(str(CALLEE))
    h1=tr['check'](M/'PDP6-PRICE-TRANSFER-20261203-V1.tsv');h2=tr['check'](M/'PDP6-PRICE-TRANSFER-20261203-V2.tsv',True)
    callee['check'](M/'PDP6-CALLEE-BLT-PRICE-20261203-V1.tsv')
    args.work.mkdir();exe,vectors,data,log=[args.work/n for n in ('probe-v214','vectors-v214.txt','samples-v214.tsv','probe-v214.log')]
    expected={};stats=dict(indexed=0,index_source=0,index_destination=0,overlap=0,forward_overlap=0,backward_overlap=0,identical=0,fast_core_crossing=0,words=0,max_length=0)
    represented=set()
    with vectors.open('x',encoding='ascii') as out:
        for v in cases(forms):
            key,ac,x,y,src,dst,n,end,index=v
            represented.add((ac,x));expected[key]=predict(v,ea)
            out.write('%d %d %d %06o %06o %06o %d %06o %012o\n'%v)
            stats['indexed']+=bool(x);stats['index_source']+=bool(x and src<=x<src+n);stats['index_destination']+=bool(x and dst<=x<dst+n)
            stats['overlap']+=src<dst+n and dst<src+n;stats['forward_overlap']+=src<dst<src+n;stats['backward_overlap']+=dst<src<dst+n;stats['identical']+=src==dst
            stats['fast_core_crossing']+=src<16<src+n or dst<16<dst+n;stats['words']+=n;stats['max_length']=max(stats['max_length'],n)
    require(represented=={(f[1],f[3]) for f in forms},'missing emitted shape')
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
    for n,h in prior['source_sha256'].items():require(sha(root/n)==h,'publication source drift '+n)
    report=dict(schema='gcc-pdp6-blt-price-v214',parent_sha256=sha(PARENT),ledger_sha256=sha(LEDGER),
                cc1_sha256=emitted['cc1_sha256'],source_sha256=sources,host_cc_sha256=sha(cc),probe_sha256=sha(exe),
                vectors_sha256=sha(vectors),samples_sha256=sha(data),log_sha256=sha(log),forms=forms,
                samples=len(rows),statistics=stats,historical_transfer_samples=h1+h2,historical_callee_samples=16128,
                negative_controls=[n for n,_ in controls],scope='executive, core code, one 16K core bank, fast ACs; actual emitted direct/indexed AC/X shapes, nonwrapping blocks up to 100 words, control AC outside block, no interrupts; final control AC unspecified',source_complete=False,deployment_ready=False)
    with args.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'intervals;',len(forms),'forms;',stats)


if __name__=='__main__':main()
