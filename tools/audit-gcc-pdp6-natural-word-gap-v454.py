#!/usr/bin/env python3
"""Close the exact linked MOVEI/HRLI word gaps in v453.

Check independently derived nominal IT0 ticks with the existing isolated
AAP probe, and actual encoded instruction semantics/preservation on
both guest models. Retain the exact 36-bit words, not just opcode names.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-integer-sequences-v254.py'))
C,O,L,guest,require=(V[k] for k in ('C','O','L','guest','require'))
WORD=V['WORD'];HALF=V['HALF'];DATA=V['DATA']
S=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-word-v231.py'))
ANCHOR='b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','forms','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();p=a.prefix.resolve();w=a.work.resolve();w.mkdir()
    mf=M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json'
    require(sha(mf)==ANCHOR,'system anchor');sys=json.loads(mf.read_text())
    cc=p/V['LIB'];require(sha(cc)==sys['compiler_sha256'],'compiler')
    report=json.loads(a.forms.read_text());require(report['compiler_sha256']==sha(cc),'form compiler')
    require(len(report['missing'])==12,'missing words')
    prior=Path.home()/'tmp/gcc-phase-g-linked-v347.mgfqYRCJ/price-r2.json'
    D=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-delta-price-v356.py'))
    require(sha(prior)==D['PRICE'],'probe parent')
    old=json.loads(prior.read_text());exe=prior.parent/'price-r2/word/probe'
    require(sha(exe)==old['results']['word']['probe_sha256'],'probe')
    for k,h in old['source_sha256'].items():require(sha(ROOT.parent/k)==h,'model source '+k)
    for k,h in old['oracle_anchors'].items():require(sha(M/k)==h,'oracle '+k)
    model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(k,None)
    expected={};joins=[];fixtures=[]
    values=(0,1,WORD,1<<35,(1<<35)-1,HALF,0o123456543210,0o525252525252,0o252525252525)
    vec=w/'vectors.tsv'
    with vec.open('x') as out:
        for j in report['missing']:
            f=j['form'];op=int(f[0],8);ac,ind,x=f[1:4];word=int(j['word'],8);y=word&HALF
            require(op in (0o201,0o505) and not ind and word==(op<<27)|(ac<<23)|(x<<18)|y,'exact word')
            first=len(expected)
            targets=sorted({0,1,HALF,y,(y-1)&HALF,(y+1)&HALF,0o400000}) if x else [y]
            for ea in targets:
                for high in (0,WORD^HALF) if x else (0,):
                    index=((ea-y)&HALF)|high if x else 0
                    for av in values:
                        if x==ac and x:av=index
                        k=len(expected)
                        out.write('%d %03o %d %d 0 %06o %06o 0 %012o %012o %012o\n'%(k,op,ac,x,y,ea,av,ea,index))
                        ticks=model['word_ticks'](op,ac,av,ea,[(y,index if x else None,False)])
                        expected[k]=(op,0,ticks)
                        before=[(0o123456701234+i*0o10203)&WORD for i in range(15)]
                        before[ac]=av
                        if x:before[x]=index
                        after=list(before)
                        after[ac]=ea if op==0o201 else ((ea<<18)|(av&HALF))
                        fixtures.append((dict(ac=ac,skip=[]),[' .word 0%012o'%word],before,[0o123456,0o654321],after))
            joins.append(dict(form=f,word=j['word'],instances=j['instances'],first=first,last=len(expected)-1,samples=len(expected)-first))
    for f in (w/'samples.tsv',w/'repeat.tsv'):
        with vec.open('rb') as i,f.open('xb') as o,(w/'probe.log').open('ab') as e:
            subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=120)
    require(sha(w/'samples.tsv')==sha(w/'repeat.tsv'),'repeat')
    rows=list(csv.DictReader((w/'samples.tsv').open(),delimiter='\t'));S['compare'](rows,expected)
    for bad in (rows[:-1],rows+[rows[0]],[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:]):
        try:S['compare'](bad,expected)
        except ValueError:pass
        else:raise ValueError('negative accepted')
    jobs=[(i//80,fixtures[i:i+80],False) for i in range(0,len(fixtures),80)]+[(0,fixtures[:1],True)]
    def execute(j):
        k,fs,negative=j;d=w/('%s-%03d'%('neg' if negative else 'guest',k));d.mkdir()
        src=d/'oracle.s';src.write_text(V['harness'](fs,negative))
        objects=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%i);L['run']([p/'bin/das','-c','-o',obj,s],d/('%d-as.log'%i),env);objects.append(obj)
        L['run']([p/'bin/dlink','--integer-abi=71','-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env)
        addr,link=C['replay'](objects,{},d,(),False);require(max(addr.values())<DATA,'image extent')
        want=(1,1) if negative else (0,0);logs=guest(p/'bin',d,addr,env,want,False)
        return dict(cell=d.name,checks=len(fs),negative=negative,expected=list(want),source_sha256=sha(src),objects=[sha(o) for o in objects],**link,**logs)
    with ThreadPoolExecutor(max_workers=3) as pool:guests=list(pool.map(execute,jobs))
    result=dict(schema='gcc-pdp6-natural-word-gap-v454',compiler_sha256=sha(cc),forms_report_sha256=sha(a.forms),script_sha256=sha(__file__),source_sha256=old['source_sha256'],probe_sha256=sha(exe),vectors_sha256=sha(vec),samples_sha256=sha(w/'samples.tsv'),repeat_identical=True,joins=joins,samples=len(rows),instances=sum(j['instances'] for j in joins),guests=guests,positive_guest_checks=2*sum(j['checks'] for j in guests if not j['negative']),model_runs=2*len(guests),negative_controls=5,full_cost_complete=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',len(joins),'words',len(rows),'price samples',result['positive_guest_checks'],'guest checks',flush=True)
if __name__=='__main__':main()
