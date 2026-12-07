#!/usr/bin/env python3
"""Exercise complete comparison and SF widening sequences from cc1.

Each emitted sequence is independently encoded, assembled and linked,
then evaluated with exact numeric inputs in both PDP-6 guest models.
The comparison operator is an actual RTL node. No claim of natural
combine reachability or new pulse timing evidence is made.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-CONTROL-STACK-FINAL-20261206-V245.json'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-move-arith-v239.py'))
G=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C,O,L,guest=(G[k] for k in ('C','O','L','guest'))
sha,load,require=V['sha'],V['load'],V['require']
WORD=(1<<36)-1;SIGN=1<<35;HALF=(1<<18)-1;DATA=0o30000
CONDS={'LT':1,'EQ':2,'LE':3,'GE':5,'NE':6,'GT':7}
CODES=(131,132,137,138,139,140,141,142,144,356)


def ins(op,a=0,y=0,x=0):return (op<<27)|(a<<23)|(x<<18)|(y&HALF)


def cases_for(p):
    code=p['code'];alt=int(p['id'].rsplit('/alt',1)[1]);ops={o['number']:o for o in p['operands'] if o['kind']=='match_operand'};cons={int(n):c.lstrip('=+&%') for n,c in p['constraints'].items()}
    def reg(n,a):return ('reg',ops[n]['mode'],a)
    def mem(n,x=0):return ('mem',ops[n]['mode'],x,1 if x else DATA)
    def zero(n):return ('const','VOID',0) if ops[n]['mode']=='SI' else ('zero',ops[n]['mode'])
    def make(d,ac,rel=None):
        require(set(d)==set(ops),'operand domain')
        for n,c in cons.items():
            v=d[n]
            if c.isdigit():require(v[0]==d[int(c)][0] and v[2:]==d[int(c)][2:],'matching operand')
            if c in ('r','x'):require(v[0]=='reg' and (c!='x' or v[2]!=0),'register constraint')
            if c in ('rm','ro'):require(v[0] in ('reg','mem'),'register/memory constraint')
        return dict(id=p['id'],code=code,alt=alt,ac=ac,relation=rel,operands=d,predicates={n:o['predicate'] for n,o in ops.items()},constraints=cons,modes={n:o['mode'] for n,o in ops.items()},guard='')
    for ac in (1,4,11):
        if code in (131,132,139,140,144) or code==138 and alt==0:
            d={0:reg(0,ac),1:reg(1,ac)}
            if 2 in ops:d[2]=zero(2)
            yield make(d,ac)
        elif code==138 or code==142 or code==356:
            for src in ([reg(1,ac)] if code==356 and alt==0 else [reg(1,7),reg(1,ac),mem(1),mem(1,14)]):
                d={0:reg(0,ac),1:src}
                if 2 in ops:d[2]=zero(2)
                yield make(d,ac)
        else:
            for rel in CONDS:
                if alt==1:
                    for src in (reg(2,ac),reg(2,7),mem(2),mem(2,14)):yield make({0:reg(0,ac),2:src,3:zero(3)},ac,rel)
                else:
                    for src in (reg(3,8),mem(3),mem(3,14)):yield make({0:reg(0,ac),2:reg(2,7),3:src},ac,rel)


def script(rows,bits,arch):
    s=V['gdb_script'](rows,bits,arch);needle="    guard=c['guard']"
    s=s.replace(needle,"""    if c['relation']:
        gdb.execute('set $ops[1]=gen_rtx_fmt_ee(%s,SImode,$ops[2],$ops[3])'%c['relation'])
        if not int(val('(int)pdp10_comparison_operator($ops[1],SImode)')):raise RuntimeError('comparison predicate')
    guard=c['guard']""")
    s=s.replace('for i,c in enumerate(cases):','if bool(int(val("target_flags")) & 0x8000) != '+repr(bits==71)+':raise RuntimeError("profile ABI")\nif int(val("target_flags")) & 0x1000:raise RuntimeError("extended profile")\nfor i,c in enumerate(cases):')
    return s


def encoding(c,off):
    a=c['ac'];n=c['code'];alt=c['alt'];d=c['operands'];rel=c['relation']
    def operand(op,ac,k,delta=0):
        v=d[k];return ins(op,ac,v[2]+delta) if v[0]=='reg' else ins(op,ac,v[3]+delta,v[2])
    one=ins(0o201,a,1);z=ins(0o634,a,a);r=[]
    if n==131 or n==138 and alt==0:words=[ins(0o332,0,a),one]
    elif n==138:words=[operand(0o332,a,1),one]
    elif n in (132,139,140):words=[ins(0o331 if n==139 else 0o335,0,a),z,one]
    elif n in (137,141):words=[operand((0o330 if alt==1 else 0o310)+CONDS[rel],0 if alt==1 else d[2][2],2 if alt==1 else 3),z,one]
    elif n==142:words=[operand(0o336,0,1),operand(0o332,a,1,1),one]
    elif n==144:words=[ins(0o242,a,-35),ins(0o431,a,1)]
    elif n==356:
        words=[] if alt==0 else [operand(0o200,a,1)];words += [ins(0o201,a+1),ins(0o325,a),ins(0o661,a+1,0o400000)];i=off+len(words)-2;r=[(1,1,1,i,0,i+2)]
    else:raise ValueError(n)
    return words,r


def sf(e,m,negative=False):
    v=(e<<27)|m;return (-v)&WORD if negative else v


def numeric(v):
    if not v:return Fraction(0)
    neg=bool(v&SIGN);m=(-v)&WORD if neg else v;e=(m>>27)-128;f=Fraction(m&((1<<27)-1),1<<27)*Fraction(2)**e;return -f if neg else f


def signed(v):return v-(1<<36) if v&SIGN else v


def values(c):
    n=c['code'];floating=n not in (131,132,137)
    vals=(0,sf(129,1<<26),sf(129,1<<26,True),sf(130,(1<<26)+1),sf(128,(1<<27)-1,True),sf(1,1<<26),sf(254,(1<<27)-1,True)) if floating else (0,1,WORD,SIGN,SIGN-1,0o123456701234,0o765432107654)
    pairs=[(v,vals[(k+2)%len(vals)]) for k,v in enumerate(vals)]+[(vals[1],vals[1]),(vals[2],vals[2])]
    for v,b in pairs:
        a=c['ac'];d=c['operands'];regs=[(0o123456701234+i*0o10203)&WORD for i in range(15)];memory=[0o123456,0o654321]
        def put(k,h,l=None):
            q=d[k]
            if q[0]=='reg':regs[q[2]]=h
            else:
                memory[0]=h
                if q[2]:regs[q[2]]=DATA-1
            if l is not None:
                if q[0]=='reg':regs[q[2]+1]=l
                else:memory[1]=l
        if n in (137,141):
            put(2,v)
            if c['alt']==0:put(3,b)
            else:b=0
            x,y=(numeric(v),numeric(b)) if floating else (signed(v),signed(b));want=int({'LT':x<y,'EQ':x==y,'LE':x<=y,'GE':x>=y,'NE':x!=y,'GT':x>y}[c['relation']])
        else:
            low=((b&((1<<35)-1)) | (v&SIGN)) if v else 0
            put(1,v,low if n in (142,144) else None)
            want=int(v!=0) if n in (131,138,142) else int(bool(v&SIGN)) if n==139 else int(not v&SIGN)
        after=list(regs);after[a]=v if n==356 else want
        if n==356:after[a+1]=v&SIGN
        yield regs,memory,after


def literal(n):return '[0%o]'%(n&WORD)


def harness(cases,negative=False):
    out=['.text','.globl main','main:'];count=0
    for c,lines,before,mem,after in cases:
        count+=1;out+=[' move 0,17',' movem 0,saved_sp',' movei 0,%o'%count,' movem 0,fail_id']
        for i,b in enumerate(mem):out+=[' move 0,'+literal(b),' movem 0,0%o'%(DATA+i)]
        for i,v in enumerate(before):out+=[' move %o,%s'%(i,literal(v))]
        out+=lines
        for i,v in enumerate(after):out+=[' came %o,%s'%(i,literal(v^(1 if negative and count==1 and i==c['ac'] else 0))),' jrst failed']
        out+=[' came 17,saved_sp',' jrst failed']
        for i,b in enumerate(mem):out+=[' move 0,0%o'%(DATA+i),' came 0,'+literal(b),' jrst failed']
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(out)+'\n'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','build-gcc','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=2);a=ap.parse_args();w=a.work;w.mkdir();prior=load(PARENT);root=ROOT.parent
    require(sha(PARENT)=='4bf37e3737768bcab05bbe06eb472452657b816972ad5121c19e2b4f8cd4693f','parent')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'manifest '+n)
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';cc=lib/'cc1';ccsha=sha(cc);require(ccsha==prior['driver_selection']['cc1']==sha(a.build_gcc/'cc1'),'compiler')
    def bind():
        drift={}
        for n,h in prior['source_sha256'].items():
            cur=sha(root/n)
            if cur==h:continue
            d=prior['retained_source_drift'].get(n)
            if d is None and n=='DAIMOS/userland/libc/u.c':d=dict(commit='6e55a3c3199a63c92da6d7293e225d0c5b30f94f',retained_sha256=h)
            require(d is not None and d['retained_sha256']==h,'source drift '+n)
            if 'snapshot' in d:require(sha(Path(d['snapshot']))==h,'snapshot '+n)
            else:
                repo,rel=n.split('/',1);blob=subprocess.check_output(['git','-C',root/repo,'show',d['commit']+':'+rel]);require(hashlib.sha256(blob).hexdigest()==h,'committed '+n)
            drift[n]=dict(d,current_sha256=cur)
        for n,h in prior['new_evidence_source_sha256'].items():require(sha(root/n)==h,'evidence '+n)
        for n,h in prior['tools_sha256'].items():
            if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
        for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
        for n,h in prior['generated'].items():require(sha(a.build_gcc/n)==h,'generated '+n)
        require(sha(cc)==ccsha and not (a.prefix/'bin/kcc').exists(),'compiler isolation');return drift
    drift=bind();inv=load(M/'PDP6-GCC-REBIND-AUDIT-20261206-V241.json');paths=[p for p in inv['static_paths'] if p['code'] in CODES and p['status']=='unobserved-template-context-review'];require(len(paths)==13,'path count');rows=[c for p in paths for c in cases_for(p)];env=dict(os.environ,PDP10_PREFIX=str(a.prefix));groups=[];tasks=[]
    for bits in (71,72):
        for arch in ('base','pdp6'):
            name='%s-%d'%(arch,bits);d=w/name;d.mkdir();(d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n');(d/'probe.gdb').write_text(script(rows,bits,arch));subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True,timeout=60)
            with (d/'gdb.log').open('wb') as f:subprocess.run([shutil.which('gdb'),'-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
            log=(d/'gdb.log').read_text();require('exited normally' in log and 'PRINT_DONE %d\n'%len(rows) in log and sha(d/'seed.s')==sha(d/'plain.s'),'printer '+name);lines=(d/'printer.s').read_text().splitlines();expected=[];rel=[];cases=[];off=0
            for c in rows:
                words,r=encoding(c,off);n=len(words);expected+=words;rel+=r;seq=lines[off:off+n];require(len(seq)==n,'sequence extent');off+=n
                for before,mem,after in values(c):cases.append((c,seq,before,mem,after))
            require(off==len(lines),'printer extent');src=d/'wrapped.s';src.write_text('.text\n'+(d/'printer.s').read_text());obj=d/'probe.dobj';subprocess.run([a.prefix/'bin/das','-c','-o',obj,src],check=True,timeout=60);o=O['object_data'](O['words'](obj));require(list(o['text'])==expected and sorted(o['relocs'])==sorted(rel) and not o['data'] and not o['bss'],'encoded sequences '+name)
            groups.append(dict(profile=name,printer_cases=len(rows),words=off,relocations=len(rel),checks=len(cases),printer_sha256=sha(d/'printer.s'),object_sha256=sha(obj),script_sha256=sha(d/'probe.gdb')));print('PASS printer',name,len(rows),off,flush=True)
            if name in ('base-71','pdp6-72'):
                for k in range(0,len(cases),120):tasks.append((name,bits,k//120,cases[k:k+120],False))
                tasks.append((name,bits,0,cases[:1],True))
    require(len({g['object_sha256'] for g in groups})==1 and len({g['printer_sha256'] for g in groups})==1,'profile output identity')
    def execute(t):
        name,bits,k,cases,negative=t;d=w/('%s-%s-%03d'%(name,'neg' if negative else 'guest',k));d.mkdir();src=d/'oracle.s';src.write_text(harness(cases,negative));objects=[];bin=a.prefix/'bin'
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            o=d/('%d.dobj'%i);L['run']([bin/'das','-c','-o',o,s],d/('%d-as.log'%i),env);objects.append(o)
        L['run']([bin/'dlink','--integer-abi='+str(bits),'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env);addr,link=C['replay'](objects,{},d,(),False);require(max(addr.values())<DATA,'image overlaps data fixture');want=(1,1) if negative else (0,0);logs=guest(bin,d,addr,env,want,False)
        return dict(cell=d.name,profile=name,negative=negative,checks=len(cases),expected=list(want),source_sha256=sha(src),objects=[sha(o) for o in objects],image_sha256=sha(d/'guest.dxr'),map_sha256=sha(d/'guest.map'),**logs)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:guests=list(ex.map(execute,tasks))
    result=dict(schema='gcc-pdp6-compare-sequence-v246',parent_sha256=sha(PARENT),cc1_sha256=ccsha,script_sha256=sha(Path(__file__)),profiles=groups,paths=[dict(id=p['id'],code=p['code'],template=p['template'],previous_status=p['status']) for p in paths],guests=guests,positive_checks=2*sum(g['checks'] for g in guests if not g['negative']),positive_guest_runs=2*sum(not g['negative'] for g in guests),negative_guest_runs=2*sum(g['negative'] for g in guests),measurement_source_drift=drift,retained_source_drift=bind(),scope='Actual template sequences, selected normalized SF/DF inputs, integer comparisons, register/memory operands and both guest models; no new timing model or natural RTL reachability claim.',source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 13 comparison/widening paths',result['positive_checks'],'positive checks',result['positive_guest_runs'],'guest runs',flush=True)

if __name__=='__main__':main()
