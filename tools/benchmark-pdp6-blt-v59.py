#!/usr/bin/env python3
"""Task E: compare actual runtime BLT and scalar paths and static word moves.

Use the existing libc benchmark's verified link/execute/accounting harness.
Threshold variants retain dispatch and all setup, not just the BLT opcode.
"""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import runpy
import re
import tempfile

ROOT = Path(__file__).resolve().parents[1]
M = runpy.run_path(str(ROOT/'tools/benchmark-pdp6-libc-v58.py'))
MASK = (1 << 36)-1
OPS = ('memcpy','memset','p10bcopy_v2','p10bfill_v2')


def pack9(words):
    return [(v >> shift)&511 for v in words for shift in (27,18,9,0)]


def fixture(op, width, n, tail, off):
    per = 36//width
    mask = (1<<width)-1
    count = n*per+tail
    start = off
    size = 36*per
    src = [(i*13+129)&mask for i in range(size)]
    dst = [(i*19+73)&mask for i in range(size)]
    fill = (mask ^ (mask>>2))&mask
    def ptr(label):
        return '0%06o,,%s+0%o'%((36-width*(1+start%per))*4096+width*64,label,start//per)
    def words(a):
        return [sum(x<<(36-width*(j+1)) for j,x in enumerate(a[i:i+per]))
                for i in range(0,len(a),per)]
    expected = dst[:]
    copying = op in ('memcpy','p10bcopy_v2')
    expected[start:start+count] = src[start:start+count] if copying else [fill]*count
    args=[ptr('dst'),ptr('src') if copying else M['octword'](fill),M['octword'](count)]
    return M['caller'](op,args,ptr('dst'),pack9(words(src)),pack9(words(dst)),pack9(words(expected)))


def prepare(bin,work,source):
    variants={}
    for threshold in (1,2,3,4,5,8,64):
        folder=work/('threshold-%d'%threshold);folder.mkdir()
        objects=[]
        for name in ('kcc-libc-memcpy-v1','kcc-libc-memset-v1','p10bytes-v2'):
            text=(source/(name+'.s')).read_text()
            if name=='p10bytes-v2':
                # Fill requires two complete words; copy can transfer one.
                text,n=re.subn(r'(?m)^\timuli\t2,[0-7]+$', '\timuli\t2,0%o'%threshold,text)
                assert n==1, name
                text,n=re.subn(r'(?m)^\timuli\t5,[0-7]+$', '\timuli\t5,0%o'%max(2,threshold),text)
                assert n==1, name
            else:
                value=threshold if name.endswith('memcpy-v1') else max(2,threshold)
                text,n=re.subn(r'(?m)^\tcaige[ \t]+5,[0-7]+$', '\tcaige 5,0%o'%value,text)
                assert n==1, name
            asm=folder/(name+'.s');asm.write_text(text,encoding='ascii');obj=asm.with_suffix('.dobj')
            M['command']([bin/'das','-F','-C','-O',obj,asm]);objects.append(obj)
        arc=folder/'lib.a';M['command']([bin/'darc','-o',arc,*objects]);variants[threshold]=arc
    return variants


def static_case(bin, work, case):
    op, address, n = case
    d=work/('%s-%s-%d'%(op,address,n));d.mkdir()
    src=[(i*0o123456701+1)&MASK for i in range(36)]
    dst=[(i*0o7654321+0o777)&MASK for i in range(36)]
    fill=0o123123123123 if op=='fill' else 0
    expected=dst[:];expected[:n]=src[:n] if op=='copy' else [fill]*n
    args=['dst0','src0']
    fixture=M['caller'](op,args,'dst0',pack9(src),pack9(dst),pack9(expected))
    def loc(label,i):
        if address=='direct':return '%s0+0%o'%(label,i)
        return '0%o(%s)'%(i, '1' if label=='dst' else '2')
    variants=[];archives={}
    for variant in ('scalar','blt','push'):
        if variant=='push' and (op!='copy' or address!='indexed' or n>3):continue
        if variant=='blt' and op!='copy' and n==1:continue
        code=['.text','.globl '+op,op+':']
        if op=='fill':code.append(' move 6,['+M['octword'](fill)+']')
        if variant=='push':
            # KCC P_SMOVE short-copy sequence, including pointer setup.
            code.append(' movei 16,-1(1)')
            for i in range(n):code.append(' push 16,'+loc('src',i))
        elif variant=='scalar':
            for i in range(n):
                if op=='copy':code.append(' move 6,'+loc('src',i))
                code.append((' setzm ' if op=='zero' else ' movem 6,')+loc('dst',i))
        else:
            if op!='copy':code.append((' setzm ' if op=='zero' else ' movem 6,')+loc('dst',0))
            code.append(' movei 4,'+loc('dst',0 if op=='copy' else 1))
            source='src' if op=='copy' else 'dst'
            code.append(' hrli 4,'+loc(source,0) if address=='direct' else ' hrl 4,'+('2' if op=='copy' else '1'))
            code.append(' blt 4,'+loc('dst',n-1))
        code.append(' popj 17,')
        asm=d/(variant+'.s');asm.write_text('\n'.join(code)+'\n',encoding='ascii');obj=asm.with_suffix('.dobj');arc=asm.with_suffix('.a')
        M['command']([bin/'das','-F','-C','-O',obj,asm]);M['command']([bin/'darc','-o',arc,obj]);variants.append((variant,arc));archives[arc]=M['AUDIT']['archive'](arc)
    rows=M['execute'](bin,d/'run',str(n),op,fixture,variants,archives)
    return [(*case,*r[2:]) for r in rows]


def static_benchmark(bin,work):
    tasks=[(op,address,n) for op in ('copy','zero','fill') for address in ('direct','indexed') for n in range(1,33)]
    rows=[]
    with ThreadPoolExecutor(max_workers=6) as pool:
        for r in pool.map(lambda case:static_case(bin,work,case),tasks):rows.extend(r)
    with (work/'static-v59.tsv').open('w',newline='') as f:
        c=csv.writer(f,delimiter='\t',lineterminator='\n');c.writerow(('op','address','words','variant','member','resident','steps','intervals','ticks','model'));c.writerows(rows)
    assert len({r[-1] for r in rows})==1
    print('PASS',len(rows),'static executions',len(tasks),'scenarios',flush=True)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--source',type=Path,default=ROOT.parent/'kcc/runtime/libc')
    ap.add_argument('--static-only',action='store_true')
    ap.add_argument('--candidate-archive',type=Path)
    ap.add_argument('--baseline-archive',type=Path)
    args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']);bin=prefix/'bin';os.environ['P10PERF_AAP_V2']='1'
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='pdp6-blt-benchmark-v59.',dir=tmp));print('Evidence:',work,flush=True)
    if args.static_only:
        static_benchmark(bin,work)
        return
    if args.candidate_archive:
        variants={'candidate':args.candidate_archive.resolve()}
        if args.baseline_archive:
            variants['baseline']=args.baseline_archive.resolve()
    else:
        if args.baseline_archive:ap.error('--baseline-archive needs --candidate-archive')
        variants=prepare(bin,work,args.source)
    archives={p:M['AUDIT']['archive'](p) for p in variants.values()}
    tasks=[]
    for op in OPS:
        for width in ((9,) if op in ('memcpy','memset') else (6,9,18,36)):
            for n in range(1,33):
                for tail in sorted({0,36//width-1}):
                    # Runtime alignment and tail work are retained.
                    for off in ((0,1) if op in ('memcpy','memset') else (0,)):
                        if off+n*(36//width)+tail>36*(36//width):continue
                        tasks.append((op,width,n,tail,off))
    def run(case):
        op,width,n,tail,off=case;key='%d-%d-%d-%d'%(width,n,tail,off)
        rows=M['execute'](bin,work/(op+'-'+key),key,op,fixture(*case),[(str(k),v) for k,v in variants.items()],archives)
        return [(*case,*r[2:]) for r in rows]
    rows=[]
    with ThreadPoolExecutor(max_workers=6) as pool:
        for i,r in enumerate(pool.map(run,tasks),1):
            rows.extend(r)
            if i%100==0:print(i,'/',len(tasks),flush=True)
    with (work/'results-v59.tsv').open('w',newline='') as f:
        c=csv.writer(f,delimiter='\t',lineterminator='\n');c.writerow(('op','width','words','tail','offset','threshold','member','resident','steps','intervals','ticks','model'));c.writerows(rows)
    assert len({r[-1] for r in rows})==1
    print('PASS',len(rows),'executions',len(tasks),'scenarios',flush=True)


if __name__=='__main__':main()
