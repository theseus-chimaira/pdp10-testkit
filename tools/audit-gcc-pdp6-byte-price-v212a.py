#!/usr/bin/env python3
"""Join actual emitted IBP/LDB/DPB forms to bounded byte prices.

The retained byte model is an empirical endpoint fit in a fixed
single-bank fixture, not a general memory-cycle derivation. Use exact
AC/X fields, all valid widths and representative position endpoints,
explicit pointer/data aliases, and the original inner address classes.
For variable outer index arithmetic, adjust the first pointer fetch
and core overlap floor. For the inner unit index, derive its actual
carry delay from the unindexed component, preserving the bank floor.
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
PARENT=M/'PDP6-GCC-SHIFT-PRICE-FINAL-20261206-V211.json'
OLD=M/'PDP6-GCC-EMITTED-PRICE-FINAL-20261206-V208.json'
LEDGER=M/'PDP6-GCC-EMITTED-PRICE-20261206-V208.json.gz'
SOURCE=ROOT/'misc/compat/test-aap-price-byte-v212a.c'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-address-price-v209.py'))
sha,require=V['sha'],V['require']
WORD,HALF=V['WORD'],V['HALF']
MODEL=ROOT/'tools/derive-pdp6-byte-price-v1.py'
EA=ROOT/'tools/derive-pdp6-ea-price-v1.py'


def cases(forms):
    key=0
    for code,ac,ind,x,loc,alias,rel in forms:
        op=int(code,8)
        require(not ind and op in (0o133,0o135,0o137),'byte shape')
        free=[r for r in range(1,16) if r not in (ac,x)]
        if x or loc=='relocation-unknown':ptrs=[0o1200,free[0]]
        elif loc=='core':ptrs=[0o1200]
        else:ptrs=[ac if alias=='operand-ac' else free[0]]
        for ptr in ptrs:
            # Preserve the old model's nonaliasing inner index value 1.
            # All widths, position endpoints and midpoint. IBP rollover
            # uses even Y, matching the retained no-carry increment class.
            for s in range(1,37):
                ps={0,s-1,s,36} if op==0o133 else {0,(36-s)//2,36-s}
                for p in sorted(ps):
                    for inner in range(1 if op==0o133 else 4):
                        for target in ([0o1500] if op==0o133 else [0o1500,next(r for r in free if r!=ptr),ac,ptr]):
                            # IBP never accesses its inner address.
                            if op==0o133:target=0o1500
                            ix=next(r for r in free if r not in (ptr,target)) if inner&1 else 0
                            slot=0o1320 if inner&2 else 0
                            iy=((slot if inner&2 else target)-bool(ix))&HALF
                            bp=(p<<30)|(s<<24)|((inner>>1)<<22)|(ix<<18)|iy
                            a=bp if ptr==ac and op!=0o133 else 0o525252123456
                            # Vary full-width outer index; first pointer
                            # fetch absorbs the delay for a core pointer.
                            index=(0,1,WORD,0o123456543210)[(p+s+inner)%4] if x else 0
                            if x==ac and x:index=a
                            if x==ptr and x:index=bp
                            y=(ptr-index)&HALF
                            data=bp if target==ptr else a if target==ac else index if x and target==x else 0o123456701234
                            yield (key,op,ac,x,y,ptr,target,ix,slot,bp,a,data,index),inner
                            key+=1


def predict(v,inner,components,ea_model):
    key,op,ac,x,y,ptr,target,ix,slot,bp,a,data,index=v
    s=(bp>>24)&63;p=(bp>>30)&63
    roll=int(op==0o133 and p<s)
    pos=0 if op==0o133 else p
    pc='ac' if ptr<16 else 'core';dc='-' if op==0o133 else 'ac' if target<16 else 'core'
    base,floor=components[(op,pc,dc,0,inner&~1,roll)]
    if inner&1:
        # The old indexed component embeds the carry cost at a fixed
        # Y. Start from the unindexed path and add the actual unit
        # index addition; the core occupancy floor does not move.
        base+=645+ea_model['transfer'].carry_extra(bp&HALF,1)
    _,t,mem=ea_model['address_ticks']([(y,index if x else None,False)])
    delay=t-3150
    if pc=='core':
        # The first core fetch waits for the instruction-fetch bank.
        delay=max(t+50,mem.ready)-max(3200,mem.ready)
    # With a fast pointer, the unconstrained path moves by the delay.
    # The initial core-bank floor stays fixed until that path overtakes
    # it. For core pointer both paths move by the actual fetch delay.
    if op==0o133:return base+delay
    return 75*pos+max(base+75*(s-1)+delay,floor+(delay if pc=='core' else 0))


def check(rows,expected):
    remaining=dict(expected)
    for r in rows:
        k=int(r['parameter']);got=(int(r['opcode_octal'],8),int(r['ticks']));want=remaining.pop(k,None)
        require(r['form']=='byte-v212a' and r['control_transfer']=='0' and got==want,
                'case %d: expected %r got %r'%(k,want,got))
    require(not remaining,'missing samples: %d'%len(remaining))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    args=p.parse_args();root=ROOT.parent
    prior,old=(json.loads(p.read_text()) for p in (PARENT,OLD))
    require(prior['parent_sha256']==sha(M/'PDP6-GCC-CONTROL-PRICE-FINAL-20261206-V210.json'),'v211 lineage')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'v211 evidence drift '+n)
    require(sha(LEDGER)==old['manifests'][LEDGER.name],'ledger hash')
    raw=gzip.decompress(LEDGER.read_bytes());require(hashlib.sha256(raw).hexdigest()==old['emitted_uncompressed_sha256'],'ledger contents')
    emitted=json.loads(raw);del raw
    for n,h in prior['source_sha256'].items():require(sha(root/n)==h,'source drift '+n)
    for n,h in prior['tools_sha256'].items():require(sha(args.prefix/'bin'/n)==h,'tool drift '+n)
    lib=args.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    require(sha(lib/'cc1')==emitted['cc1_sha256'],'cc1 drift')
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive drift '+n)
    for n,h in old['timing_manifest_sha256'].items():require(sha(M/n)==h,'timing drift '+n)
    forms=[r['form'] for r in emitted['forms'] if r['family']=='byte-pointer' and r['status']=='context-family']
    require(len(forms)==70 and len({tuple(f) for f in forms})==70,'byte inventory')
    cpu=root/'pdp6';cc=Path(shutil.which('cc')).resolve()
    inputs=[SOURCE,Path(__file__),ROOT/'tools/audit-gcc-pdp6-address-price-v209.py',
            ROOT/'misc/compat/test-aap-price-operands-v1.c',ROOT/'misc/compat/test-aap-price-control-v1.c',
            MODEL,EA,ROOT/'tools/derive-pdp6-transfer-price-v1.py',cpu/'emu/apr.c',cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c']
    inputs+=sorted((cpu/'emu').glob('*.h'))+sorted((cpu/'tools').glob('*.h'))
    sources={str(n.resolve().relative_to(root)):sha(n) for n in inputs}
    model=runpy.run_path(str(MODEL));ea_model=runpy.run_path(str(EA))
    subprocess.run(['python3',MODEL,'--check',M/'PDP6-PRICE-BYTE-DOMAIN-MODEL-20261203-V1.tsv'],check=True)
    components={(int(op,8),p,d,o,i,r):(a,b) for op,p,d,o,i,r,a,b in model['derive']()}
    require(len(components)==400,'byte model components')
    args.work.mkdir();exe,vectors,data,log=[args.work/n for n in ('probe-v212a','vectors-v212a.txt','samples-v212a.tsv','probe-v212a.log')]
    expected={}
    with vectors.open('x',encoding='ascii') as out:
        for vector,inner in cases(forms):
            expected[vector[0]]=(vector[1],predict(vector,inner,components,ea_model))
            out.write('%d %03o %d %d %06o %06o %06o %d %06o %012o %012o %012o %012o\n'%vector)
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
    report=dict(schema='gcc-pdp6-byte-price-v212a',parent_sha256=sha(PARENT),ledger_sha256=sha(LEDGER),
                cc1_sha256=emitted['cc1_sha256'],source_sha256=sources,host_cc_sha256=sha(cc),probe_sha256=sha(exe),
                vectors_sha256=sha(vectors),samples_sha256=sha(data),log_sha256=sha(log),forms=forms,
                samples=len(rows),historical_samples=266400,historical_components=400,negative_controls=[n for n,_ in controls],
                scope='executive, core code, one 16K core bank, fast ACs; valid widths and selected positions, direct/indexed outer EA, inner unit-index with actual carry, fixed core-indirect class, IBP even Y; no interrupts',
                source_complete=False,deployment_ready=False)
    with args.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'intervals;',len(forms),'forms; 266400 historical samples')


if __name__=='__main__':main()
