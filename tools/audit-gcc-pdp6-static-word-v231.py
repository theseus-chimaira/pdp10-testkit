#!/usr/bin/env python3
"""Extend bounded static producer evidence to 50 ordinary word opcodes.

The source alternatives are joined to an explicit superset of their
AC/operand/address classes, not claimed to be naturally emitted. The
independent word model and result oracle cover the same finite vectors.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-SOURCE-INVENTORY-FINAL-20261206-V230.json'
SOURCE=ROOT/'misc/compat/test-aap-price-static-word-v231.c'
WORD=(1<<36)-1
HALF=(1<<18)-1
SIGN=1<<35
VALUES=(0,1,WORD,SIGN,SIGN-1,0o123456654321,0o765432123456,0o525252525252,0o252525252525,HALF,0o777777000001)
CORE=(0o20,0o77,0o377,0o1200,0o37777)
SPECIAL={'132','146','147','156','157','166','167','176','177','223','236','245'}


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def require(ok,msg):
    if not ok:raise ValueError(msg)


def immediate(op):return not op&8 if op>=0o600 else op!=0o355 and op&3==1


def contexts(op):
    """Independent selected data/carry endpoints, full AC and X fields.

    Cross all direct fast operand addresses. For indexed and indirect
    cases cover each final address/alias category, with selected values
    distributed across the full register field domain. Indirect pointers
    are disjoint from AC, X, code and fetched operand cells.
    """
    imm=immediate(op);seen=set()
    def vector(ac,x,ea,a,b,index,ptr=None):
        if x==ac and x:a=index
        b=ea if imm else a if ea==ac else index if x and ea==x else b
        y=((ea if ptr is None else ptr)-(index if x else 0))&HALF
        v=(op,ac,x,int(ptr is not None),y,ea,ptr or 0,a,b,index if x else 0)
        if v in seen:return
        seen.add(v);return v
    for ac in range(16):
        # All direct AC addresses, core boundaries and immediate masks.
        for ea in ((0,1,2,0o777,0o400000,HALF,0o525252) if imm else tuple(range(16))+CORE):
            for k in range(3):
                v=vector(ac,0,ea,VALUES[(ea+k)%len(VALUES)],VALUES[(ea+4*k+1)%len(VALUES)],0)
                if v:yield v
        for x in range(1,16):
            free=next(i for i in range(16) if i not in (ac,x))
            for k in range(3):
                index=VALUES[(ac+x+k)%len(VALUES)]
                for ea in ((0,HALF,VALUES[(x+k)%len(VALUES)]&HALF) if imm else (ac,x,free,CORE[(ac+x+k)%len(CORE)])):
                    v=vector(ac,x,ea,VALUES[(ac+k+3)%len(VALUES)],VALUES[(x+k+6)%len(VALUES)],index)
                    if v:yield v
        for x in sorted({0,1,14,15,ac}):
            free=[i for i in range(16) if i not in (ac,x)]
            for k in range(2):
                index=VALUES[(ac+x+2*k)%len(VALUES)]
                for ea in ((0,HALF) if imm else (ac,free[0],CORE[k+2],x) if x else (ac,free[0],CORE[k+2])):
                    for ptr in (free[1] if free[1]!=ea else free[2],0o2000):
                        v=vector(ac,x,ea,VALUES[(ac+k+1)%len(VALUES)],VALUES[(x+k+5)%len(VALUES)],index,ptr)
                        if v:yield v
    # Exhaustive carry-run lengths in the arithmetic and increment
    # subdomains, and single-bit halfword/Boolean data patterns.
    for k in range(37):
        for a,b in (((1<<k)-1,1),(WORD^((1<<k)-1),1),(1<<k&WORD,WORD)):
            for ea in (3,0o1200):
                if imm:ea=b&HALF
                for ac in (0,1,15):
                    for av,bv in ((a,b),(b,a)):
                        v=vector(ac,0,ea,av,bv,0)
                        if v:yield v


def compare(rows,expected):
    rest=dict(expected)
    for r in rows:
        k=int(r['parameter']);v=(int(r['opcode_octal'],8),int(r['control_transfer']),int(r['ticks']));want=rest.pop(k,None)
        require(r['form']=='static-word-v231' and want==v,'case %d: expected %r got %r'%(k,want,v))
    require(not rest,'missing samples %d'%len(rest))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();prior=load(PARENT);root=ROOT.parent;lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';require(sha(PARENT)=='f2c04e01ffe3abfa7782fcce1651396c671bcbbf7e2d78460692a57de33a2de9','v230 anchor')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'parent evidence '+n)
    inv=load(M/'PDP6-GCC-SOURCE-INVENTORY-20261206-V230.json');missing={x['opcode'] for x in inv['static_opcode_index'] if not x['observed_form_count']};ops=sorted(missing-SPECIAL);require(len(ops)==50 and SPECIAL<=missing,'opcode domain')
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
    drift=bind();cpu=root/'pdp6';cc=Path(shutil.which('cc')).resolve();sources=[Path(__file__),SOURCE,ROOT/'misc/compat/test-aap-price-operands-v1.c',ROOT/'misc/compat/test-aap-price-control-v1.c',ROOT/'tools/derive-pdp6-word-price-v1.py',ROOT/'tools/derive-pdp6-ea-price-v1.py',ROOT/'tools/derive-pdp6-transfer-price-v1.py',ROOT/'tools/audit-gcc-pdp6-control-price-v210.py',cpu/'emu/apr.c',cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c'];sources+=sorted((cpu/'emu').glob('*.h'))+sorted((cpu/'tools').glob('*.h'));source_hash={str(n.resolve().relative_to(root)):sha(n) for n in sources}
    model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'));control=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-control-price-v210.py'))
    a.work.mkdir();vec=a.work/'vectors-v231.txt';data=a.work/'samples-v231.tsv';exe=a.work/'probe-v231';log=a.work/'probe-v231.log';expected={};joins=[];domains=Counter()
    with vec.open('x',encoding='ascii') as f:
        for code in ops:
            start=len(expected);op=int(code,8);counts=Counter();acfields=set();xfields=set()
            for v in contexts(op):
                op,ac,x,ind,y,ea,ptr,av,bv,index=v;k=len(expected);steps=[(y,index if x else None,bool(ind))]+([(ea,None,False)] if ind else [])
                if op==0o355 or op>=0o600:taken,t=control['prediction'](model,op,ac,av,bv,steps,0)
                else:taken,t=0,model['word_ticks'](op,ac,av,bv,steps)
                expected[k]=(op,int(taken),t);f.write(('%d %03o %d %d %d %06o %06o %06o %012o %012o %012o\n')%((k,)+v));acfields.add(ac);xfields.add(x)
                context='immediate' if immediate(op) else 'operand-ac' if ea==ac else 'operand-index' if x and ea==x else 'fast-disjoint' if ea<16 else 'core'
                kind=('indirect' if ind else 'indexed' if x else 'direct')+'/'+context;counts[kind]+=1;domains[kind]+=1
            require(acfields==xfields==set(range(16)),'register domain '+code);joins.append(dict(opcode=code,first=start,last=len(expected)-1,samples=len(expected)-start,domains=dict(counts)))
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),SOURCE,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    with vec.open('rb') as i,data.open('xb') as o,log.open('xb') as e:subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=600)
    with data.open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
    compare(rows,expected)
    controls={'missing':rows[:-1],'duplicate':rows+[rows[0]],'wrong-tick':[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:],'wrong-pc':[dict(rows[0],control_transfer=str(1-int(rows[0]['control_transfer'])))]+rows[1:],'wrong-opcode':[dict(rows[0],opcode_octal='145')]+rows[1:]}
    for n,bad in controls.items():
        try:compare(bad,expected)
        except ValueError:pass
        else:raise ValueError('negative accepted '+n)
    paths=[]
    for r in inv['static_paths']:
        opcodes={e['opcode'] for s in r['sequence'] for e in s.get('encodings',[])}&missing
        if not opcodes:continue
        covered=opcodes&set(ops);pending=opcodes&SPECIAL
        paths.append(dict(id=r['id'],constraints=r['constraints'],new_bounded_opcode_contexts=sorted(covered),remaining_special_opcodes=sorted(pending),status='ordinary-gap-context-sampled' if not pending else 'special-gap-pending'))
    require(len(paths)==94,'static gap paths');require(bind()==drift,'source change during replay')
    for n,h in source_hash.items():require(sha(root/n)==h,'probe source change '+n)
    out=dict(schema='gcc-pdp6-static-word-v231',parent_sha256=sha(PARENT),source_sha256=source_hash,cc1_sha256=sha(lib/'cc1'),retained_source_drift=drift,host_cc_sha256=sha(cc),probe_sha256=sha(exe),vectors_sha256=sha(vec),samples_sha256=sha(data),log_sha256=sha(log),joins=joins,paths=paths,samples=len(rows),domains=dict(domains),negative_controls=list(controls),remaining_opcodes=sorted(SPECIAL),scope='Executive, one 16K core bank, fast ACs; all AC/X fields separately, selected words, direct core/fast and immediate, indexed and one disjoint fast/core indirect cell, operand/AC/index aliases; no arbitrary pointer chains, interrupts, flag or universal static timing claim. Source reachability and complete sequence pricing not inferred.',source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(joins),'ordinary opcodes,',len(rows),'intervals,',sum(x['status']=='ordinary-gap-context-sampled' for x in paths),'static paths with all missing opcode contexts sampled',flush=True)


if __name__=='__main__':main()
