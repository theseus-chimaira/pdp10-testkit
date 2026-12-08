#!/usr/bin/env python3
"""Qualify the new exact ILDB AC0,index17 form in bounded contexts.

The pointer and result oracle is independent of the APR implementation.
All request events, including fast AC requests, are compared in order.
Timing uses the already calibrated ILDB endpoint components, restricted
to direct inner addressing and no-carry pointer rollover. No timing
fitting is performed on the new samples.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
WORD=(1<<36)-1
HALF=(1<<18)-1
ANCHOR='bf4eb438864cc61f3dda4c1c569d6b1292d4ead01b92cffef1e869115116b596'
WORDS='2517c8b2899d38c74ab57c8d56d195f216b3bf7ad46c25102f16d0156643f906'
SOURCE=ROOT/'misc/compat/test-aap-price-ildb-v293.c'
FORM=['134',0,0,15,'effective-unknown','none',0]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:raise ValueError(msg)


def vectors():
    seen=set()
    def row(ptr,ea,p,s,high,value,ac):
        roll=p<s
        if roll and not ea&1:return None
        bp=(p<<30)|(s<<24)|(ea-roll)
        if ptr==15 and bp&HALF!=ptr:return None
        index=bp if ptr==15 else high|ptr
        ac=bp if ptr==0 else ac
        v=(ptr,ea,p,s,index,value,ac)
        if v in seen:return None
        seen.add(v)
        return v
    # Every valid width and initial P, core/core, no carry on rollover.
    for s in range(1,37):
        for p in range(37):
            v=row(0o1200,0o1501 if p<s else 0o1500,p,s,
                  0o777777000000,0o123456701234,0o765432123456)
            if v:yield v
    # All selected physical alias classes, including pointer=AC0,
    # pointer=index, data=index, and postincrement pointer=data.
    for s in range(1,37):
        for p in sorted({0,s-1,s,36,(36+s)//2}):
            for ptr,ea in ((0,0),(0,3),(0,0o1501),
                           (3,0),(3,3),(3,15),(3,0o1501),
                           (15,15),(0o1200,0),(0o1200,3),
                           (0o1200,15),(0o1200,0o1200),
                           (0o1201,0o1201),(0o1200,0o1501)):
                high=(0,1<<35,WORD^HALF)[(p+s+ptr)%3]
                value=(0,WORD,0o525252525252,0o123456701234)[(p+s+ea)%4]
                ac=(0,WORD,0o252525252525)[(p+s)%3]
                v=row(ptr,ea,p,s,high,value,ac)
                if v:yield v


def requests(v):
    ptr,ea,*_=v
    return [(0o1000,0,1,0),(15,1,1,0),(ptr,int(ptr<16),1,1),
            (ea,int(ea<16),1,0),(0,1,0,1)]


def check_trace(lines,expected):
    groups=defaultdict(list);done=set()
    for line in lines:
        if line.startswith('REQ '):
            _,key,seq,addr,fast,rd,wr=line.split()
            key=int(key)
            require(key in expected and key not in done and int(seq)==len(groups[key]),'request sequence')
            groups[key].append((int(addr,8),int(fast),int(rd),int(wr)))
        elif line.startswith('DONE '):
            _,key,n=line.split();key=int(key)
            require(key not in done and key in expected and int(n)==len(groups[key]),'completion extent')
            require(groups[key]==expected[key],'ordered requests '+str(key))
            done.add(key)
        else:raise ValueError('unexpected request diagnostic '+line)
    require(done==set(expected),'missing request completion')


def check_timing(rows,expected):
    rest=dict(expected)
    for r in rows:
        k=int(r['parameter'])
        require(r['form']=='ildb-v293' and r['opcode_octal']=='134' and r['control_transfer']=='0'
                and rest.pop(k,None)==int(r['ticks']),'timing '+str(k))
    require(not rest,'missing timing rows')


def reject(check,variants,expected):
    for bad in variants:
        try:check(bad,expected)
        except ValueError:pass
        else:raise ValueError('negative accepted')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','words-report','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    parent=M/'PDP6-GCC-NATURAL-FORM-WORD-PRICE-20261207-V292.json'
    require(sha(parent)==ANCHOR and sha(a.words_report)==WORDS,'anchors')
    p=load(parent);w=load(a.words_report)
    require(p['pending_new_forms']==[w['joins'][0]] and w['joins'][0]['form']==FORM
            and w['joins'][0]['words']==[['134017000000',216]],'exact word')
    cc1=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc1)==p['cc1_sha256']==w['cc1_sha256'],'compiler')
    manifest=M/'PDP6-GCC-BYTE-PRICE-20261206-V212A.json'
    old=load(manifest)
    sources=old['source_sha256']
    for n,h in sources.items():require(sha(ROOT.parent/n)==h,'model source '+n)
    model=runpy.run_path(str(ROOT/'tools/derive-pdp6-byte-price-v1.py'))
    components={(int(op,8),ptr,data,outer,inner,roll):(base,floor)
                for op,ptr,data,outer,inner,roll,base,floor in model['derive']()}
    require(len(components)==400,'component domain')
    table=M/'PDP6-PRICE-BYTE-DOMAIN-MODEL-20261203-V1.tsv'
    with table.open() as f:
        recorded={(int(r['opcode_octal'],8),r['pointer'],r['data'],int(r['outer']),int(r['inner']),int(r['rollover'])):
                  (int(r['width_base_ticks']),int(r['overlap_floor_ticks'])) for r in csv.DictReader(f,delimiter='\t')}
    require(components==recorded,'rederived component identity')
    vec=a.work/'vectors.tsv';timing={};wanted={};domain=Counter()
    with vec.open('x') as out:
        for i,v in enumerate(vectors()):
            ptr,ea,pos,s,index,value,ac=v
            roll=int(pos<s);post=36-s if roll else pos-s
            base,floor=components[(0o134,'core' if ptr>=16 else 'ac','core' if ea>=16 else 'ac',1,0,roll)]
            timing[i]=75*post+max(base+75*(s-1),floor)
            wanted[i]=requests(v)
            domain['rollover' if roll else 'nonrollover']+=1
            domain['pointer_ac' if ptr<16 else 'pointer_core']+=1
            domain['data_ac' if ea<16 else 'data_core']+=1
            for key,yes in (('pointer_data_alias',ptr==ea),('pointer_result_alias',ptr==0),
                            ('pointer_index_alias',ptr==15),('data_result_alias',ea==0),
                            ('data_index_alias',ea==15)):
                if yes:domain[key]+=1
            out.write(('%d %06o %06o %d %d %012o %012o %012o\n')%((i,)+v))
    require(all(domain[k] for k in ('pointer_data_alias','pointer_result_alias','pointer_index_alias','data_result_alias','data_index_alias','rollover','nonrollover')),'alias/rollover coverage')
    cpu=ROOT.parent/'pdp6';cc=Path(shutil.which('cc')).resolve();exe=a.work/'probe'
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections',
                    '-I'+str(cpu/'emu'),SOURCE,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c',
                    '-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    for tag in ('samples','repeat'):
        with vec.open('rb') as i,(a.work/(tag+'.tsv')).open('xb') as o,(a.work/(tag+'.log')).open('xb') as e:
            subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=240)
    require(sha(a.work/'samples.tsv')==sha(a.work/'repeat.tsv')
            and sha(a.work/'samples.log')==sha(a.work/'repeat.log'),'repeat')
    with (a.work/'samples.tsv').open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
    lines=(a.work/'samples.log').read_text().splitlines()
    check_trace(lines,wanted);check_timing(rows,timing)
    bad=list(lines);bad[2]=bad[2][:-1]+'0'
    swap=list(lines);swap[2],swap[3]=swap[3],swap[2]
    reject(check_trace,(lines[:-1],lines[:2]+[lines[1]]+lines[2:],bad,swap),wanted)
    reject(check_timing,(rows[:-1],rows+[rows[0]],[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:]),timing)
    require(sha(cc1)==p['cc1_sha256'],'compiler drift')
    for n,h in sources.items():require(sha(ROOT.parent/n)==h,'source drift '+n)
    report=dict(schema='gcc-pdp6-ildb-v293',parent_sha256=ANCHOR,words_sha256=WORDS,
                cc1_sha256=sha(cc1),source_manifest_sha256=sha(manifest),script_sha256=sha(__file__),
                oracle_sha256=sha(SOURCE),source_sha256=sources,host_cc_sha256=sha(cc),
                form=FORM,word='134017000000',instances=216,samples=len(rows),requests=5*len(rows),
                domain=dict(domain),negative_controls=7,repeat_identical=True,
                artifacts={n:sha(a.work/n) for n in ('vectors.tsv','samples.tsv','samples.log','repeat.tsv','repeat.log','probe')},
                scope='Exact ILDB AC0,index17,Y0, local direct byte pointers; widths 1..36 and initial P 0..36; one bank, fast ACs; no-carry rollover, selected aliases and upper index halves. No inner indexed/indirect or carry rollover proof.',
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',len(rows),'intervals,',5*len(rows),'ordered requests,',dict(domain),flush=True)


if __name__=='__main__':main()
