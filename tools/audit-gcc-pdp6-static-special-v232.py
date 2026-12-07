#!/usr/bin/env python3
"""Bound the twelve remaining static opcode contexts using old models.

Count, normalized FP, and successful integer mul/div domains are kept
separate. No inference of general producer reachability or flags outside
count instructions. All timing predictions precede simulator execution.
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
PARENT=M/'PDP6-GCC-STATIC-WORD-FINAL-20261206-V231.json'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-word-v231.py'))
F=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-join-v227.py'))
D=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-muldiv-price-v213.py'))
sha,load,require=V['sha'],V['load'],V['require']
WORD,HALF,SIGN,VALUES,CORE=(V[k] for k in ('WORD','HALF','SIGN','VALUES','CORE'))
SPECS={'count':('132','245'),'fp':('146','147','156','157','166','167','176','177'),'muldiv':('223','236')}
FORMATS={'count':'%d %03o %d %d %d %06o %06o %06o %012o %012o %012o %u',
         'fp':'%d %03o %d %d %d %06o %06o %06o %012o %012o %012o %u',
         'muldiv':'%d %03o %d %d %d %06o %06o %06o %u %012o %012o %012o %012o %012o %012o'}


def addresses(ac,x,ea,index,ptr=None):
    y=((ea if ptr is None else ptr)-(index if x else 0))&HALF
    return (ac,x,int(ptr is not None),y,ea,ptr or 0)


def pointers(ac,x,low,ea=None):
    return (next(i for i in range(16) if i not in (ac,x,low,ea)),0o2000)


def count_vectors(op):
    # All 512 effective count classes on every AC and X field, and
    # both indirect pointer memory classes. Sweep representative
    # exponents/signs; preserve actual alias register contents.
    for ac in range(16):
        low=(ac+1)&15
        for k in range(512):
            n=k-256;ea=(n&0o400377)|((k%4)*0o125400&0o377400)
            if op==0o245:a,b=VALUES[k%len(VALUES)],VALUES[(k+3)%len(VALUES)]
            else:
                e=(1,128,254)[k%3];neg=(k//3)&1
                a=(SIGN if neg else 0)|((255-e if neg else e)<<27)|((1 if neg else 3)<<25);b=0
            # The direct count and every indexed register class have
            # every signed count. Indirect variants rotate index fields.
            for x in range(16):
                index=a if x==ac else b if op==0o245 and x==low else VALUES[(ac+x+k)%len(VALUES)]
                if not x:index=0
                yield (op,*addresses(ac,x,ea,index),a,b,index,(ac+k+x)&15)
            x=(ac+k)%16;index=a if x==ac else b if op==0o245 and x==low else VALUES[k%len(VALUES)]
            if not x:index=0
            for ptr in pointers(ac,x,low if op==0o245 else -1):
                yield (op,*addresses(ac,x,ea,index,ptr),a,b,index,(ac+k+x)&15)


def fp_vectors(op):
    # Normalized nonzero inputs, same fraction and exponent family as
    # v227, including full add/sub gap sweep and exact cancellation.
    for k,(a,b) in enumerate(F['operands'](op&~3)):
        ac=k%16;x=(k//16)%16;free=next(i for i in range(16) if i not in (ac,x));index=a if x==ac and x else VALUES[k%len(VALUES)] if x else 0
        for ea in (free,CORE[k%len(CORE)],ac,x):
            bv=a if ea==ac else index if x and ea==x else b
            # An aliased index operand must itself be normalized.
            ix=bv if x and ea==x else index
            if x and ea==x and x!=ac:bv=ix=b
            tail=1 if op<0o160 else 5851 if op<0o170 else 5551
            yield (op,*addresses(ac,x,ea,ix),a,bv,ix,tail)
        ea=CORE[k%len(CORE)] if k&1 else free
        for ptr in pointers(ac,x,-1,ea):
            yield (op,*addresses(ac,x,ea,index,ptr),a,b,index,tail)
    # Explicitly cross each AC/X field and direct fast/core operand,
    # rather than depending on distribution of the operand sequence.
    a,b=F['word'](128,1<<26,0),F['word'](129,(1<<26)+1,1)
    for ac in range(16):
        for x in range(16):
            for ea in tuple(range(16))+CORE:
                bv=a if ea==ac else b;ix=a if x==ac and x else bv if x==ea and x else VALUES[(ac+x+ea)%len(VALUES)] if x else 0
                yield (op,*addresses(ac,x,ea,ix),a,bv,ix,1 if op<0o160 else 5851 if op<0o170 else 5551)


def muldiv_vectors(op):
    # Small signed products, and independently constructed successful
    # canonical double dividends. DIVM does not modify AC or AC+1
    # except through an actual operand alias. Exclude high-AC divisor
    # aliases from the successful division domain; low aliases use
    # the canonical dividend equal to the divisor.
    vals=(0,1,-1,2,-2,3,-3,17,-17,0o777, -0o777,0o777777,-0o777777,0o10000000,-0o10000000,SIGN-1,1-SIGN)
    for ac in range(16):
        low=(ac+1)&15
        for k,a in enumerate(vals):
            for j,b in enumerate(vals):
                if op==0o236 and not b:continue
                x=(k+j+ac)%16;free=next(i for i in range(16) if i not in (ac,low,x))
                for ea in (free,CORE[(k+j)%len(CORE)],low,ac):
                    if op==0o223:
                        bv=a if ea==ac else b
                        if not -SIGN<=a*bv<SIGN:continue
                        h=a&WORD;l=bv&WORD if ea==low else 0o123456701234;q=a*bv&WORD;r=l
                    else:
                        if ea==ac:continue
                        bv=b;rem=0 if not a or abs(b)==1 else (1 if (a<0)==(b<0) else -1)
                        dividend=a*b+rem
                        if ea==low:dividend=bv;a_q=1;rem=0
                        else:a_q=a
                        h,l=D['pair'](dividend);q=a_q&WORD;r=rem&WORD
                        if ea==low and l!=bv&WORD:continue
                    bw=bv&WORD;index=h if x==ac else l if x==low else bw if x==ea else VALUES[(k+j)%len(VALUES)]
                    if not x:index=0
                    yield (op,*addresses(ac,x,ea,index),h,l,bw,index,q,r)
                    if (k+j)%4==0:
                        for ptr in pointers(ac,x,low,ea):yield (op,*addresses(ac,x,ea,index,ptr),h,l,bw,index,q,r)


def muldiv_base(op,ea,t,mem):
    # Historical direct fixed components: IMULB 10902/14872,
    # DIVM 9311/12801 (fast/core). Integer memory RMW uses a second
    # call; DIVM's store-only continuation differs from FP writes.
    # The long arithmetic path releases the bank before the store.
    t=mem.read(t,0)+100
    if op==0o236:t=mem.read(t,0)+100
    t=mem.read(t,ea)
    if op==0o223:return t+5952+(420 if ea<16 else 750)+520
    return t+4401+(420 if ea<16 else 750)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();prior=load(PARENT);root=ROOT.parent;lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';require(sha(PARENT)=='e34f2766f19d79f05b6d4347ac04c19d0457b9b193c7ef97133fbf22e9dfcbdd','v231 anchor')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'parent evidence '+n)
    old=load(M/'PDP6-GCC-STATIC-WORD-20261206-V231.json');require(set(old['remaining_opcodes'])=={n for v in SPECS.values() for n in v},'remaining domain')
    def bind():
        drift={}
        for n,h in prior['source_sha256'].items():
            c=sha(root/n)
            if c==h:continue
            d=prior['retained_source_drift'][n];require(d['retained_sha256']==h,'retained source '+n)
            if 'snapshot' in d:require(sha(d['snapshot'])==h,'snapshot '+n)
            else:
                repo,rel=n.split('/',1);blob=subprocess.check_output(['git','-C',root/repo,'show',d['commit']+':'+rel]);require(hashlib.sha256(blob).hexdigest()==h,'committed source '+n)
            drift[n]=dict(d,current_sha256=c)
        for n,h in prior['tools_sha256'].items():require(sha(a.prefix/'bin'/n)==h,'tool '+n)
        for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
        require(sha(lib/'cc1')==prior['driver_selection']['cc1'],'cc1');return drift
    drift=bind();cpu=root/'pdp6';cc=Path(shutil.which('cc')).resolve();sources=[Path(__file__)]+[ROOT/'tools'/n for n in ('audit-gcc-pdp6-static-word-v231.py','audit-gcc-pdp6-floating-join-v227.py','audit-gcc-pdp6-muldiv-price-v213.py','derive-pdp6-ea-price-v1.py','derive-pdp6-transfer-price-v1.py')]+[ROOT/'misc/compat'/n for n in ('test-aap-price-static-count-v232.c','test-aap-price-static-fp-v232.c','test-aap-price-static-muldiv-v232.c','test-aap-price-operands-v1.c','test-aap-price-control-v1.c','test-aap-price-round-v1.c','test-aap-price-muldiv-v1.c','pdp6-fp-addsub-price-v1.h','pdp6-fp-price-v1.h','pdp6-divide-price-v1.h')]+[cpu/'emu/apr.c',cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c'];sources+=sorted((cpu/'emu').glob('*.h'))+sorted((cpu/'tools').glob('*.h'));source_hash={str(n.resolve().relative_to(root)):sha(n) for n in sources}
    ea=runpy.run_path(str(ROOT/'tools/derive-pdp6-ea-price-v1.py'));carry=ea['transfer'].carry_extra
    history=load(M/'PDP6-GCC-PRICE-LEDGER-20261206-V217.json')['historical_sample_sha256'];fixed={}
    fp_final=load(M/'PDP6-GCC-FLOATING-JOIN-FINAL-20261206-V227.json');fp_report=M/'PDP6-GCC-FLOATING-JOIN-20261206-V227.json'
    require(sha(fp_report)==fp_final['manifests'][fp_report.name],'v227 model evidence')
    history.update(load(fp_report)['historical_model_sha256'])
    for n in ('PDP6-PRICE-SPECIAL-20261203-V1.tsv','PDP6-FPADD-PRICE-20261203-V1.tsv','PDP6-PRICE-FP166-20261203-V1.tsv','PDP6-PRICE-FP166-MODEL-20261203-V1.tsv','PDP6-PRICE-MULDIV-MODEL-20261203-V1.tsv'):
        h=sha(M/n);require(history[n]==h if n!='PDP6-PRICE-MULDIV-MODEL-20261203-V1.tsv' else True,'historical sample '+n);fixed[n]=h
    with (M/'PDP6-PRICE-MULDIV-MODEL-20261203-V1.tsv').open() as f:
        hist={(int(r['opcode_octal'],8),r['operand']):int(r['base_ticks']) for r in csv.DictReader(f,delimiter='\t') if r['address_form']=='0'}
    for op in (0o223,0o236):
        for addr,loc in ((3,'ac'),(0o1200,'core')):
            _,t,mem=ea['address_ticks']([(addr,None,False)]);require(muldiv_base(op,addr,t,mem)==hist[op,loc],'historical muldiv base')
    with (M/'PDP6-PRICE-FP166-MODEL-20261203-V1.tsv').open() as f:
        histfp=list(csv.DictReader(f,delimiter='\t'))
    for r in histfp:
        op=int(r['opcode_octal'],8)
        if op not in (0o166,0o167,0o176,0o177):continue
        af=int(r['address_form']);addr=3 if r['operand']=='ac' else 0o1200
        target=0o1260 if af&2 else addr
        steps=[((target-1)&HALF if af&1 else target,1 if af&1 else None,bool(af&2))]
        if af&2:steps.append((addr,None,False))
        _,t,mem=ea['address_ticks'](steps)
        t=mem.read(t,1)+100;t=mem.read(t,addr)+1
        t=mem.write(t+(5851 if op<0o170 else 5551),addr)+(520 if op&3==3 else 0)
        require(t==int(r['base_ticks']),'historical FP store base '+str(r))
    a.work.mkdir();reports={};joins=[]
    for kind,ops in SPECS.items():
        d=a.work/kind;d.mkdir();src=ROOT/'misc/compat'/('test-aap-price-static-'+kind+'-v232.c');exe=d/'probe-v232';vec=d/'vectors-v232.txt';samples=d/'samples-v232.tsv';log=d/'probe-v232.log';expected={};key=0
        with vec.open('x',encoding='ascii') as out:
            for code in ops:
                first=key;op=int(code,8);domains=Counter();seen=set()
                for v in {'count':count_vectors,'fp':fp_vectors,'muldiv':muldiv_vectors}[kind](op):
                    if v in seen:continue
                    seen.add(v);_,ac,x,ind,y,addr,ptr,*args=v;steps=[(y,args[2 if kind!='muldiv' else 3] if x else None,bool(ind))]+([(addr,None,False)] if ind else []);_,t,mem=ea['address_ticks'](steps)
                    if kind=='count':
                        n=(addr&255)-(256 if addr&0o400000 else 0);expected[key]=(op,t-3150+(4851 if op==0o132 else 5550+75*abs(n)))
                    elif kind=='muldiv':
                        h,l,b,index,q,r=args;base=muldiv_base(op,addr,t,mem)
                        if op==0o223:extra=D['booth'](h,b,carry)
                        else:
                            oq,orr,extra=D['division'](h,l,b,True,carry);require((oq,orr)==(q,r),'division independent result')
                        expected[key]=(op,base+extra);v=(*v[:7],base,*args)
                    else:expected[key]=(op,None)
                    out.write((FORMATS[kind]%((key,)+v))+'\n');key+=1;domains[('indirect' if ind else 'indexed' if x else 'direct')+'/'+('count' if kind=='count' else 'operand-ac' if addr==ac else 'operand-low' if kind=='muldiv' and addr==(ac+1)&15 else 'operand-index' if x and addr==x else 'fast-disjoint' if addr<16 else 'core')]+=1
                joins.append(dict(opcode=code,kind=kind,first=first,last=key-1,samples=key-first,domains=dict(domains)))
        if kind=='fp':
            pred=d/'predict-v232';predout=d/'predicted-v232.tsv';subprocess.run([cc,'-std=c99','-O2','-DFP232_PREDICT_ONLY',src,'-o',pred],check=True)
            with vec.open('rb') as i,predout.open('xb') as o:subprocess.run([pred],stdin=i,stdout=o,check=True,timeout=300)
            with predout.open() as f:
                for r in csv.DictReader(f,delimiter='\t'):
                    k=int(r['parameter']);op=int(r['opcode_octal'],8);require(expected[k]==(op,None),'predictor identity');expected[k]=(op,int(r['ticks']))
        subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),src,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
        with vec.open('rb') as i,samples.open('xb') as o,log.open('xb') as e:subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=600)
        with samples.open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
        def check(rows):
            rest=dict(expected)
            for r in rows:
                k=int(r['parameter']);v=(int(r['opcode_octal'],8),int(r['ticks']));want=rest.pop(k,None);require(r['form']=='static-'+kind+'-v232' and r['control_transfer']=='0' and v==want,'case %d: expected %r got %r'%(k,want,v))
            require(not rest,'missing samples')
        check(rows);controls={'missing':rows[:-1],'duplicate':rows+[rows[0]],'wrong-tick':[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:],'wrong-opcode':[dict(rows[0],opcode_octal='145')]+rows[1:]}
        for n,bad in controls.items():
            try:check(bad)
            except ValueError:pass
            else:raise ValueError('negative accepted '+n)
        reports[kind]=dict(samples=key,vectors_sha256=sha(vec),samples_sha256=sha(samples),probe_sha256=sha(exe),log_sha256=sha(log),negative_controls=list(controls));print('PASS',kind,key,flush=True)
    # bind() checks every qualified source against its exact frozen
    # identity. A separate live native DAS change cannot change that
    # subject. Record both endpoints, never promote the live source.
    end_drift=bind()
    require(set(end_drift)|set(drift)<=set(prior['retained_source_drift']),'unreviewed drift path')
    for n,h in source_hash.items():require(sha(root/n)==h,'probe source change '+n)
    paths=[dict(x,status='all-additional-opcode-contexts-sampled',new_special_opcode_contexts=x['remaining_special_opcodes']) for x in old['paths'] if x['remaining_special_opcodes']]
    result=dict(schema='gcc-pdp6-static-special-v232',parent_sha256=sha(PARENT),source_sha256=source_hash,cc1_sha256=sha(lib/'cc1'),measurement_source_drift=drift,retained_source_drift=end_drift,host_cc_sha256=sha(cc),historical_model_sha256=fixed,reports=reports,joins=joins,paths=paths,samples=sum(r['samples'] for r in reports.values()),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 12 additional special opcodes,',result['samples'],'intervals',flush=True)


if __name__=='__main__':main()
