#!/usr/bin/env python3
"""Join the 18 current rounded FP forms to the retained Type 166 models.

The original normalized arithmetic reference predicts results and timing
independently of AAP. The separate predictor gives a complete sample
oracle for missing, duplicate, opcode and timing corruption controls.
Do not apply these policies to the v225 nonnormalized conversion path.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V226.json'
LEDGER=M/'PDP6-GCC-FORM-REBIND-20261206-V226.json'
SRC=ROOT/'misc/compat/test-aap-price-floating-v227.c'
WORD=(1<<36)-1
HALF=(1<<18)-1
UNIT=1<<27
FRACTIONS=(UNIT//2,UNIT//2+1,UNIT//2+2,UNIT//2+3,UNIT//2+0o17777,UNIT-1,UNIT-2,0o523456701,0o747252525)
GAPS=(0,1,2,3,7,8,15,16,25,26,27,28,34,35,36,37,61,62,63,64,65,66,100,125,190,250)
INDEX=(0,1,WORD,1<<35,0o777777000001,0o123456543210,0o525252525252,HALF)
CORE=(0o20,0o77,0o377,0o1200,0o37777)


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def require(ok,msg):
    if not ok:raise ValueError(msg)


def word(e,m,negative):
    w=(e<<27)|m
    return (-w)&WORD if negative else w


def operands(op):
    pairs=set()
    def add(e,f,a,b):
        for s in range(4):pairs.add((word(e,a,s&1),word(f,b,s&2)))
    if op in (0o144,0o154):
        # Same nonexceptional gap domain as the historical add/sub
        # reference, plus every bit position near cancellation.
        for g in GAPS:
            for k,a in enumerate(FRACTIONS):
                b=FRACTIONS[(k+g)%len(FRACTIONS)]
                add(252-g,252,a,b);add(252,252,a,b)
        for g in range(255):
            add(254-g,254,FRACTIONS[1],FRACTIONS[3]);add(254,254-g,FRACTIONS[1],FRACTIONS[3])
        for k in range(26):
            add(100,100,UNIT//2,UNIT//2+(1<<k));add(100,100,UNIT//2+(1<<k),UNIT//2)
    else:
        for e,f in ((96,96),(96,160),(160,96),(160,160),(128,128)):
            for a in FRACTIONS:
                for b in FRACTIONS:add(e,f,a,b)
    return sorted(pairs)


def tail_table():
    path=M/'PDP6-PRICE-FP166-MODEL-20261203-V1.tsv'
    with path.open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
    tails={0o144:521,0o154:521}
    # Model the historical four address forms, including the initial
    # instruction fetch's occupancy and the optional pointer fetch.
    def fetch(t,addr,ready):
        if addr<16:return t+380,ready
        t=max(t+50,ready);return t+2700,t+4700
    for op in (0o164,0o174):
        cells=[r for r in rows if int(r['opcode_octal'],8)==op];require(len(cells)==8,'historical component domain');values=set()
        for r in cells:
            af=int(r['address_form']);t,ready=3150,4950
            # Existing fixtures use an even target (DATA or OUTPTR)
            # for indirect/core; a direct fast E=3 has base 2.
            if af&1:
                target=0o1200 if r['operand']=='core' else 3
                if af&2:target=0o1400 # exact delay absorbed by core request
                y=target-1
                carry=0
                while y&1:carry+=1;y>>=1
                t+=645+(20*carry-15 if carry else 0)
            if af&2:t,ready=fetch(t,0o1400,ready);t+=200
            t,ready=fetch(t,1,ready);t+=100
            t,ready=fetch(t,0o1200 if r['operand']=='core' else 3,ready);t+=1
            values.add(int(r['base_ticks'])-t)
        require(values=={6371 if op==0o164 else 6071},'historical tail decomposition '+str(values));tails[op]=values.pop()
    return tails


def vectors(f):
    op,ac,ind,x,loc,alias,rel=f;op=int(op,8)
    require(ind==0 and alias=='none' and (not x or x==14),'shape domain')
    pairs=operands(op);acells=[i for i in range(16) if i!=ac]
    seen=set()
    def emit(a,b,ea,index):
        y=(ea-(index if x else 0))&HALF
        v=(op,ac,x,y,ea,a,b,index)
        if v not in seen:seen.add(v);return v
    for n,(a,b) in enumerate(pairs):
        if loc=='ac':spec=[(acells[n%len(acells)],0,a,b)]
        elif loc=='core':spec=[(CORE[n%len(CORE)],0,a,b)]
        else:
            require(loc=='effective-unknown' and x,'indexed domain')
            ea=[i for i in acells if i!=x][n%14];idx=INDEX[n%len(INDEX)]
            spec=[(CORE[n%len(CORE)],idx,a,b),(ea,INDEX[(n+3)%len(INDEX)],a,b),(ac,INDEX[(n+5)%len(INDEX)],a,a),(x,b,a,b)]
        for ea,index,a1,b1 in spec:
            v=emit(a1,b1,ea,index)
            if v:yield v
    # Explicitly cross all actual fast AC targets, selected core
    # boundaries and full-word index patterns on a small operand basis.
    basis=[(word(128,UNIT//2,0),word(129,UNIT//2+1,0)),(word(128,UNIT//2+3,1),word(127,UNIT-1,0)),(word(128,UNIT-1,0),word(128,UNIT//2,1))]
    for a,b in basis:
        if loc=='ac':spec=[(ea,0,a,b) for ea in acells]
        elif loc=='core':spec=[(ea,0,a,b) for ea in CORE]
        else:spec=[(ea,i,a,a if ea==ac else b) for ea in list(range(16))+list(CORE) if ea!=x for i in INDEX]+[(x,b,a,b)]
        for ea,index,a1,b1 in spec:
            v=emit(a1,b1,ea,index)
            if v:yield v


def compare(rows,expected):
    pending=dict(expected)
    for r in rows:
        k=int(r['parameter']);got=(r['form'],int(r['opcode_octal'],8),int(r['control_transfer']),int(r['ticks']));require(pending.pop(k,None)==got,'sample mismatch '+str(k))
    require(not pending,'missing samples '+str(len(pending)))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();prior=load(PARENT);require(sha(PARENT)=='651eee63167c01659740ec5328489636f93009b8fa61e3aa3af88277f184f032','v226 anchor')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'parent evidence '+n)
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';root=ROOT.parent
    def bind():
        drift={}
        for n,h in prior['source_sha256'].items():
            c=sha(root/n)
            if c==h:continue
            d=prior['retained_source_drift'][n];require(d['retained_sha256']==h,'retained source '+n)
            if 'snapshot' in d:require(sha(d['snapshot'])==h,'snapshot '+n)
            else:
                repo,rel=n.split('/',1);require(hashlib.sha256(subprocess.check_output(['git','-C',root/repo,'show',d['commit']+':'+rel])).hexdigest()==h,'committed source '+n)
            drift[n]=dict(d,current_sha256=c)
        for n,h in prior['tools_sha256'].items():require(sha(a.prefix/'bin'/n)==h,'tool '+n)
        for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
        require(sha(lib/'cc1')==prior['driver_selection']['cc1'],'cc1');return drift
    drift=bind();ancestry={}
    for v,final,detail in ((224,'INTEGER-JOIN','FORM-REBIND'),(225,'NARROW-FLOAT','NARROW-FLOAT-PRICE'),(225,'NARROW-FLOAT','NARROW-FLOAT-REGRESSION'),(219,'FLOATING-REBIND','FLOATING-REBIND')):
        f=M/('PDP6-GCC-%s-FINAL-20261206-V%d.json'%(final,v));d=M/('PDP6-GCC-%s-20261206-V%d.json'%(detail,v));require(sha(d)==load(f)['manifests'][d.name],'historical manifest '+d.name);ancestry[f.name]=sha(f);ancestry[d.name]=sha(d)
    ledger=load(LEDGER);pending=[tuple(r['form']) for r in ledger['forms'] if r['status']=='pending-v219-form'];require(len(pending)==len(set(pending))==18 and len(ledger['forms'])==2254,'pending domain');require(Counter(f[0] for f in pending)=={'144':6,'154':4,'164':4,'174':4},'opcode domain')
    tails=tail_table();a.work.mkdir();cpu=root/'pdp6';cc=Path(shutil.which('cc')).resolve();sources=[Path(__file__),SRC,ROOT/'misc/compat/test-aap-price-fpadd-v1.c',ROOT/'misc/compat/test-aap-price-fp166-v1.c',ROOT/'misc/compat/test-aap-price-fpadd-v1.sh',ROOT/'misc/compat/test-aap-price-fp166-v1.sh',ROOT/'misc/compat/pdp6-fp-addsub-price-v1.h',ROOT/'misc/compat/pdp6-fp-price-v1.h',ROOT/'misc/compat/pdp6-divide-price-v1.h',ROOT/'misc/compat/test-aap-price-round-v1.c',ROOT/'misc/compat/test-aap-price-operands-v1.c',ROOT/'misc/compat/test-aap-price-control-v1.c',cpu/'emu/apr.c',cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c'];sources+=sorted((cpu/'emu').glob('*.h'))+sorted((cpu/'tools').glob('*.h'));source_hash={str(n.resolve().relative_to(root)):sha(n) for n in sources}
    # Preserve the independently rerun historical model evidence.
    history={n:sha(M/n) for n in ('PDP6-FPADD-PRICE-20261203-V1.tsv','PDP6-PRICE-FP166-20261203-V1.tsv','PDP6-PRICE-FP166-MODEL-20261203-V1.tsv')}
    old=load(M/'PDP6-GCC-FLOATING-REBIND-20261206-V219.json')
    for n,h in history.items():require(old['timing_manifest_sha256'][n]==h,'historical timing identity '+n)
    vec=a.work/'vectors-v227.txt';joins=[];key=0;counts=Counter()
    with vec.open('x',encoding='ascii') as out:
        for f in pending:
            first=key;domains=Counter()
            for op,ac,x,y,ea,av,bv,index in vectors(f):
                out.write('%d %03o %d %d %06o %06o %012o %012o %012o %d\n'%(key,op,ac,x,y,ea,av,bv,index,tails[op]));key+=1
                domain='operand-ac' if ea==ac else 'operand-index' if x and ea==x else 'fast-disjoint' if ea<16 else 'core';domains[domain]+=1;counts[domain]+=1
            require(key>first,'empty shape');joins.append(dict(form=list(f),first=first,last=key-1,samples=key-first,domains=dict(domains)))
    pred=a.work/'predict-v227';probe=a.work/'probe-v227';expectedfile=a.work/'predicted-v227.tsv';samples=a.work/'samples-v227.tsv'
    subprocess.run([cc,'-std=c99','-O2','-DFP227_PREDICT_ONLY',SRC,'-o',pred],check=True)
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),SRC,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',probe],check=True)
    for exe,out in ((pred,expectedfile),(probe,samples)):
        with vec.open('rb') as i,out.open('xb') as o:subprocess.run([exe],stdin=i,stdout=o,check=True,timeout=300)
    def read(p):
        with p.open() as f:return list(csv.DictReader(f,delimiter='\t'))
    rows=read(expectedfile);expected={int(r['parameter']):(r['form'],int(r['opcode_octal'],8),int(r['control_transfer']),int(r['ticks'])) for r in rows};require(len(rows)==len(expected)==key and set(expected)==set(range(key)),'predictor sample domain')
    for j in joins:
        require(all(expected[k][0]=='floating-v227' and expected[k][1]==int(j['form'][0],8) and expected[k][2]==0 and expected[k][3]>0 for k in range(j['first'],j['last']+1)),'predicted shape identity')
    measured=read(samples);compare(measured,expected);require(sha(expectedfile)==sha(samples),'predictor byte identity')
    badtick=dict(measured[0],ticks=str(int(measured[0]['ticks'])+1));badop=dict(measured[0],opcode_octal='145');badpc=dict(measured[0],control_transfer='1');controls={'missing':measured[:-1],'duplicate':measured+[measured[0]],'wrong-tick':[badtick]+measured[1:],'wrong-opcode':[badop]+measured[1:],'wrong-transfer':[badpc]+measured[1:]}
    for n,corrupt in controls.items():
        try:compare(corrupt,expected)
        except ValueError:pass
        else:raise ValueError('negative accepted '+n)
    require(bind()==drift,'source change during join')
    for n,h in source_hash.items():require(sha(root/n)==h,'probe source change '+n)
    result=dict(schema='gcc-pdp6-floating-join-v227',parent_sha256=sha(PARENT),manifest_sha256=ancestry,retained_source_drift=drift,cc1_sha256=sha(lib/'cc1'),source_sha256=source_hash,host_cc_sha256=sha(cc),probe_sha256=sha(probe),predictor_sha256=sha(pred),historical_model_sha256=history,tails={('%03o'%k):v for k,v in tails.items()},vectors_sha256=sha(vec),samples_sha256=sha(samples),predictor_output_sha256=sha(expectedfile),joins=joins,samples=key,domains=dict(counts),negative_controls=list(controls),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 18 normalized FP forms,',key,'intervals;',dict(counts),flush=True)


if __name__=='__main__':main()
