#!/usr/bin/env python3
"""Exercise complete signed and unsigned minimum/maximum sequences from cc1.

Each emitted sequence is independently encoded, assembled and linked,
then evaluated with exact numeric inputs in both PDP-6 guest models.
The unsigned compare operands use the source expander sign transform. No claim of natural
combine reachability or new pulse timing evidence is made.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-COMPARE-SEQUENCE-FINAL-20261206-V246.json'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-move-arith-v239.py'))
G=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C,O,L,guest=(G[k] for k in ('C','O','L','guest'))
sha,load,require=V['sha'],V['load'],V['require']
WORD=(1<<36)-1;SIGN=1<<35;HALF=(1<<18)-1;DATA=0o30000
CODES=(200,201,202,203)


def ins(op,a=0,y=0,x=0):return (op<<27)|(a<<23)|(x<<18)|(y&HALF)


def cases_for(p):
    code=p['code'];alt=int(p['id'].rsplit('/alt',1)[1]);cons={int(n):c.lstrip('=+&%') for n,c in p['constraints'].items()};ops={o['number']:o for o in p['operands'] if o['kind']=='match_operand'}
    def reg(a):return ('reg','SI',a)
    def mem(x,y):return ('mem','SI',x,y)
    def con(k):return ('const','VOID',k)
    def make(d,ac):
        require(set(d)==set(ops),'operand domain')
        for n,c in cons.items():
            v=d[n]
            if c.isdigit():require(v==d[int(c)],'matching operand')
            if c in ('r','x'):require(v[0]=='reg' and (c!='x' or v[2]!=0),'register constraint')
            if c=='rm':require(v[0] in ('reg','mem'),'rm constraint')
            if c in ('I','M','O','i'):require(v[0]=='const','constant constraint')
        return dict(id=p['id'],code=code,alt=alt,ac=ac,operands=d,predicates={n:o['predicate'] for n,o in ops.items()},constraints=cons,modes={n:o['mode'] for n,o in ops.items()},guard='')
    for ac in (1,4,11):
        right=(reg(8),mem(0,DATA+1),mem(14,2))
        if code in (200,202):
            if alt==0:
                for b in right:yield make({0:reg(ac),1:reg(ac),2:b},ac)
            elif alt in (1,6):
                for k in (0,1,0o400000,HALF):yield make({0:reg(ac),1:reg(ac if alt==1 else 7),2:con(k)},ac)
            elif alt in (2,3):
                for k in ((-1,) if alt==2 else (-SIGN,SIGN-1,-262145,262145)):yield make({0:reg(ac),1:reg(ac),2:con(k)},ac)
            elif alt==4:yield make({0:reg(ac),1:reg(7),2:reg(ac)},ac)
            elif alt==5:yield make({0:reg(ac),1:reg(7),2:con(0)},ac)
            else:
                for b in right+(reg(ac),):yield make({0:reg(ac),1:reg(7),2:b},ac)
        else:
            left=(reg(7),mem(0,DATA),mem(14,1));right=(reg(8),mem(0,DATA+1),mem(14,2))
            for a in ((reg(ac),) if alt==0 else left):
                for b in ((reg(ac),) if alt==1 else right):
                    for cmp in (reg(10),mem(0,DATA+1)):
                        # Two memory words suffice only if the transformed
                        # comparison value does not share a source slot.
                        if cmp[0]=='mem' and b[0]=='mem':continue
                        yield make({0:reg(ac),1:a,2:b,3:reg(9),4:cmp},ac)


def script(rows,bits,arch):
    s=V['gdb_script'](rows,bits,arch).replace('malloc(4*sizeof(rtx))','malloc(5*sizeof(rtx))').replace('range(4)','range(5)')
    s=s.replace("letter in ('I','P')","letter in ('I','P','M','O')")
    s=s.replace('for i,c in enumerate(cases):','if bool(int(val("target_flags")) & 0x8000) != '+repr(bits==71)+':raise RuntimeError("profile ABI")\nif int(val("target_flags")) & 0x1000:raise RuntimeError("extended profile")\nfor i,c in enumerate(cases):')
    return s


def encoding(c,off):
    a=c['ac'];n=c['code'];alt=c['alt'];d=c['operands'];maxi=n in (200,201);lit={}
    def operand(op,ac,k):
        v=d[k];return ins(op,ac,v[2]) if v[0] in ('reg','const') else ins(op,ac,v[3],v[2])
    def literal(op,ac,k,i):
        lit[off+i]=d[k][2]&WORD;return ins(op,ac)
    if n in (200,202):
        cmp=0o315 if maxi else 0o313
        if alt==0:words=[operand(cmp,a,2),operand(0o200,a,2)]
        elif alt==1:words=[operand(cmp-8,a,2),operand(0o201,a,2)]
        elif alt==2:words=[literal(cmp,a,2,0),ins(0o474,a)]
        elif alt==3:words=[literal(cmp,a,2,0),literal(0o200,a,2,1)]
        elif alt==4:words=[operand(0o313 if maxi else 0o315,d[1][2],2),operand(0o200,a,1)]
        elif alt==5:words=[operand(0o335 if maxi else 0o333,a,1),ins(0o201,a)]
        elif alt==6:words=[operand(0o303 if maxi else 0o305,d[1][2],2),operand(0o334,a,1),operand(0o201,a,2)]
        else:words=[operand(0o313 if maxi else 0o315,d[1][2],2),operand(0o334,a,1),operand(0o200,a,2)]
    else:
        cmp=(0o315 if maxi else 0o313) if alt==0 else (0o311 if maxi else 0o317)
        words=[operand(cmp,d[3][2],4)]
        if alt==0:words+=[operand(0o200,a,2)]
        elif alt==1:words+=[operand(0o200,a,1)]
        else:words+=[operand(0o334,a,1),operand(0o200,a,2)]
    return words,lit


def signed(v):return v-(1<<36) if v&SIGN else v


def values(c):
    vals=(0,1,WORD,SIGN,SIGN-1,0o400000,HALF,0o123456701234,0o765432107654)
    pairs=[(v,vals[(k+3)%len(vals)]) for k,v in enumerate(vals)]+[(0,0),(SIGN,SIGN),(WORD,WORD),(SIGN-1,SIGN),(SIGN,SIGN-1)]
    a=c['ac'];d=c['operands'];n=c['code'];maxi=n in (200,201)
    for v,b in pairs:
        regs=[(0o123456701234+i*0o10203)&WORD for i in range(15)];memory=[0o123456,0o654321]
        def put(k,z):
            q=d[k]
            if q[0]=='reg':regs[q[2]]=z
            elif q[0]=='mem':
                x,y=q[2:];idx=y-DATA if not x else y-1;memory[idx]=z
                if x:regs[x]=DATA-1
            else:require(z==q[2]&WORD,'constant fixture')
        if d[2][0]=='const':b=d[2][2]&WORD
        put(1,v);put(2,b)
        if n in (201,203):put(3,v^SIGN);put(4,b^SIGN)
        key=signed if n in (200,202) else int
        want=(max if maxi else min)((v,b),key=key)
        after=list(regs);after[a]=want;yield regs,memory,after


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
    require(sha(PARENT)=='af794737bb7a575f3c52137e0d86a9098f4d5ec5016f188e51f76ffe6edcac1c','parent')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'manifest '+n)
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';cc=lib/'cc1';ccsha=sha(cc);require(ccsha==prior['driver_selection']['cc1']==sha(a.build_gcc/'cc1'),'compiler')
    def bind():
        drift={}
        for n,h in prior['source_sha256'].items():
            cur=sha(root/n)
            if cur==h:continue
            d=prior['retained_source_drift'].get(n)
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
    drift=bind();inv=load(M/'PDP6-GCC-REBIND-AUDIT-20261206-V241.json');paths=[p for p in inv['static_paths'] if p['code'] in CODES and p['status']=='unobserved-template-context-review'];require(len(paths)==22,'path count');rows=[c for p in paths for c in cases_for(p)];env=dict(os.environ,PDP10_PREFIX=str(a.prefix));groups=[];tasks=[]
    for bits in (71,72):
        for arch in ('base','pdp6'):
            name='%s-%d'%(arch,bits);d=w/name;d.mkdir();(d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n');(d/'probe.gdb').write_text(script(rows,bits,arch));subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True,timeout=60)
            with (d/'gdb.log').open('wb') as f:subprocess.run([shutil.which('gdb'),'-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
            log=(d/'gdb.log').read_text();require('exited normally' in log and 'PRINT_DONE %d\n'%len(rows) in log and sha(d/'seed.s')==sha(d/'plain.s'),'printer '+name);lines=(d/'printer.s').read_text().splitlines();expected=[];rel={};cases=[];off=0
            for c in rows:
                words,r=encoding(c,off);n=len(words);expected+=words;rel.update(r);seq=lines[off:off+n];require(len(seq)==n,'sequence extent');off+=n
                for before,mem,after in values(c):cases.append((c,seq,before,mem,after))
            require(off==len(lines),'printer extent');src=d/'wrapped.s';src.write_text('.text\n'+(d/'printer.s').read_text());obj=d/'probe.dobj';subprocess.run([a.prefix/'bin/das','-c','-o',obj,src],check=True,timeout=60);o=O['object_data'](O['words'](obj));require(list(o['text'][:off])==expected and not o['data'] and not o['bss'],'encoded sequences '+name);used=set();require(len(o['relocs'])==len(rel),'literal relocation count')
            for sec,typ,target,i,sym,add in o['relocs']:
                require((sec,typ,target,sym)==(1,1,1,0) and off<=add<len(o['text']) and o['text'][add]==rel.pop(i),'literal relocation');used.add(add)
            require(not rel and used==set(range(off,len(o['text']))),'literal extent')
            groups.append(dict(profile=name,printer_cases=len(rows),words=off,relocations=len(o['relocs']),literal_words=len(used),checks=len(cases),printer_sha256=sha(d/'printer.s'),object_sha256=sha(obj),script_sha256=sha(d/'probe.gdb')));print('PASS printer',name,len(rows),off,flush=True)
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
    result=dict(schema='gcc-pdp6-minmax-sequence-v247',parent_sha256=sha(PARENT),cc1_sha256=ccsha,script_sha256=sha(Path(__file__)),profiles=groups,paths=[dict(id=p['id'],code=p['code'],template=p['template'],previous_status=p['status']) for p in paths],guests=guests,positive_checks=2*sum(g['checks'] for g in guests if not g['negative']),positive_guest_runs=2*sum(not g['negative'] for g in guests),negative_guest_runs=2*sum(g['negative'] for g in guests),measurement_source_drift=drift,retained_source_drift=bind(),scope='Selected actual min/max sequences, signed and unsigned order, transformed comparison operands, register/memory/constants and both guest models; no new timing or natural RTL reachability claim.',source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 22 min/max paths',result['positive_checks'],'positive checks',result['positive_guest_runs'],'guest runs',flush=True)

if __name__=='__main__':main()
