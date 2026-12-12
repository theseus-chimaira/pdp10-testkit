#!/usr/bin/env python3
"""Requalify the two legal constant-DIV alternatives of code 187.

Reuse the established direct RTL printer and full-AC oracle. Check
actual assembler words, relocations, selected length and both models.
The old reg/mem alternative is retired, not counted as current evidence.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-integer-sequences-v254.py'))
sha,require=V['sha'],V['require']
C,O,L,guest=V['C'],V['O'],V['L'],V['guest']
LIB=V['LIB']
I=V['V']['ins']
SIGN=V['SIGN'];HALF=V['HALF'];DATA=V['DATA']
CANDIDATE='10e98a81038651c8564a768a3d7080d9f6ed599df7b5543192dada172f589720'
ANCHOR='97dd910b057a365fb7540a6ee6191b85b0567a3ffbd99c928ea755ba6a88e86a'

def cases():
    rows=[]
    for a,b in ((1,4),(4,7),(11,1)):
        for k in (2,3,511,HALF-1,HALF,HALF+1,HALF+2,1<<19,SIGN-2,SIGN-1):
            rows.append((187,int(k>HALF),a,b,-2,k,0))
    return rows

def encoding(row):
    _,alt,a,b,_,k,_=row
    return [I(0o200,a+1,b),I(0o200,a,b),I(0o242,a,-35),
            I(0o621,a+1,0o400000),I(0o234 if alt else 0o235,a,0 if alt else k)]

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work.resolve();w.mkdir()
    parent=ROOT/'manifests/PDP6-GCC-PHASE-G-DIRECTED-GUEST-20261209-V425.json'
    require(sha(parent)==ANCHOR,'parent')
    p=json.loads(parent.read_text())
    cc=a.prefix/LIB
    require(sha(cc)==p['candidate_cc1_sha256']==CANDIDATE,'compiler')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(n,None)
    profiles=[];tasks=[]
    for bits in (71,72):
        for arch in ('base','pdp6'):
            rows=cases();name='%s-%d'%(arch,bits);d=w/name;d.mkdir()
            (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
            (d/'probe.gdb').write_text(V['script'](arch,bits,rows))
            subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True)
            with (d/'gdb.log').open('xb') as f:
                subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=120)
            log=(d/'gdb.log').read_text()
            require('DONE %d\n'%len(rows) in log and 'exited normally' in log and sha(d/'seed.s')==sha(d/'plain.s'),'printer '+name)
            actual=[tuple(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
            lines=(d/'printer.s').read_text().splitlines();off=0;fixtures=[];rel=[]
            src=d/'wrapped.s';src.write_text('.text\n'+(d/'printer.s').read_text())
            obj=d/'probe.dobj';subprocess.run([a.prefix/'bin/das','-c','-o',obj,src],env=env,check=True)
            data=O['object_data'](O['words'](obj))
            for k,c in enumerate(rows):
                code,alt,ac,_,operand,n,_=c
                words=encoding(c);length=len(words)
                require(actual[k]==(k,code,alt,length),'actual length '+str(c))
                seq=lines[off:off+length]
                require(list(data['text'][off:off+length])==words,'word encoding '+str((c,[oct(x) for x in data['text'][off:off+length]],[oct(x) for x in words])))
                if alt==1:rel.append((off+length-1,n))
                off+=length
                fixtures.extend((dict(c1,row=c),seq,b,m,q) for c1,b,m,q in V['vectors'](c,bits))
            require(off==len(lines),'printer extent')
            actual_rel={r[3]:r for r in data['relocs']}
            require(set(actual_rel)=={x for x,_ in rel},'literal relocation coverage')
            for pos,n in rel:
                r=actual_rel[pos];require(r[:3]==(1,1,1) and r[4]==0 and r[5]>=off and data['text'][r[5]]==n,'literal value')
            require(not data['data'] and not data['bss'],'object sections')
            profiles.append(dict(profile=name,rows=rows,printer_cases=len(rows),checks=len(fixtures),literal_relocations=len(rel),inline_words=off,object_sha256=sha(obj),printer_sha256=sha(d/'printer.s'),script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s')))
            for i in range(0,len(fixtures),90):tasks.append((name,bits,i//90,fixtures[i:i+90],False))
            tasks.append((name,bits,0,fixtures[:1],True))
            print('PASS printer',name,len(rows),flush=True)
    def execute(t):
        name,bits,k,fixtures,negative=t;d=w/('%s-%s-%03d'%(name,'neg' if negative else 'guest',k));d.mkdir()
        src=d/'oracle.s';src.write_text(V['harness'](fixtures,negative))
        objects=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%i);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%i),env);objects.append(obj)
        L['run']([a.prefix/'bin/dlink','--integer-abi='+str(bits),'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env)
        addr,link=C['replay'](objects,{},d,(),False);require(max(addr.values())<DATA,'image extent')
        want=(1,1) if negative else (0,0);logs=guest(a.prefix/'bin',d,addr,env,want,False)
        return dict(cell=d.name,profile=name,code=187,checks=len(fixtures),negative=negative,expected=list(want),source_sha256=sha(src),objects=[sha(o) for o in objects],**link,**logs)
    with ThreadPoolExecutor(max_workers=3) as ex:guests=list(ex.map(execute,tasks))
    require(sha(cc)==CANDIDATE,'compiler drift')
    result=dict(schema='gcc-pdp6-positive-divisor-v427',parent_sha256=sha(parent),cc1_sha256=sha(cc),script_sha256=sha(__file__),profiles=profiles,guests=guests,paths=[[187,0],[187,1]],positive_checks=2*sum(g['checks'] for g in guests if not g['negative']),new_guest_runs=2*len(guests),retired_original_alt=0,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS integer paths',result['paths'],result['positive_checks'],'checks',result['new_guest_runs'],'guest runs')
if __name__=='__main__':main()
