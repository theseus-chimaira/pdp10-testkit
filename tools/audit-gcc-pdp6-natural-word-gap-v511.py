#!/usr/bin/env python3
"""Close the exact linked ADDM/HLLM word gaps in v508.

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
    dep=M/'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json'
    require(sha(dep)=='fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f','current anchor')
    current=json.loads(dep.read_text())
    cc=p/V['LIB']
    def bind():
        require(sha(cc)==current['compiler_sha256'],'compiler')
        for k,h in current['installed_files'].items():require(sha(p/k)==h,'installed '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
    bind()
    report=json.loads(a.forms.read_text());require(report['compiler_sha256']==sha(cc),'form compiler')
    require(sha(a.forms)=='945be3aeb9590b6b7965365ebaa592e1a4b8d3d847e5b2806287a8a502b958bb','forms anchor')
    require(len(report['merged_missing'])==68,'missing words')
    from collections import Counter
    require(Counter(f[0] for f,_,_ in report['merged_missing'])=={'272':9,'502':59},'opcode extent')
    T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-signed-storehi-exec-v275.py'))
    DATA=T['DATA']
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
        for f,encoded,instances in report['merged_missing']:
            op=int(f[0],8);ac,ind,x=f[1:4];word=int(encoded,8);y=word&HALF
            require(op in (0o272,0o502) and not ind and x==14 and word==(op<<27)|(ac<<23)|(x<<18)|y,'exact word')
            first=len(expected)
            # Existing V231 word policy: selected core and fast operands,
            # including AC/index aliases, and two index high-half values.
            targets=sorted({0,1,ac,x,0o1200,0o37777,DATA,DATA+1})
            for ea in targets:
                for high in (0,WORD^HALF):
                    index=((ea-y)&HALF)|high
                    for i,av in enumerate(values):
                        bv=values[(i+3)%len(values)]
                        if x==ac:av=index
                        if ea==ac:bv=av
                        elif ea==x:bv=index
                        k=len(expected)
                        out.write('%d %03o %d %d 0 %06o %06o 0 %012o %012o %012o\n'%(k,op,ac,x,y,ea,av,bv,index))
                        ticks=model['word_ticks'](op,ac,av,bv,[(y,index,False)])
                        expected[k]=(op,0,ticks)
                        # Independent guest result/preservation oracle:
                        # bounded representative values, full AC state,
                        # actual encoded word, adjacent memory guard.
                        if ea not in (0,1,ac,x,DATA,DATA+1) or i not in (0,2,3,7):continue
                        before=[(0o123456701234+j*0o10203)&WORD for j in range(15)]
                        before[ac]=av;before[x]=index
                        mem=[0o123456701234,0o654321076543,0o112233445566,0o665544332211]
                        if ea<15:before[ea]=bv
                        else:mem[ea-DATA]=bv
                        result=(av+bv)&WORD if op==0o272 else (av&~HALF)|(bv&HALF)
                        after=list(before);want=list(mem)
                        if ea<15:after[ea]=result
                        else:want[ea-DATA]=result
                        fixtures.append((' .word 0%012o'%word,dict(before=before,after=after,mem=mem,expected_mem=want)))
            joins.append(dict(form=f,word=encoded,instances=instances,first=first,last=len(expected)-1,samples=len(expected)-first))
    for f in (w/'samples.tsv',w/'repeat.tsv'):
        with vec.open('rb') as i,f.open('xb') as o,(w/'probe.log').open('ab') as e:
            subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=120)
    require(sha(w/'samples.tsv')==sha(w/'repeat.tsv'),'repeat')
    rows=list(csv.DictReader((w/'samples.tsv').open(),delimiter='\t'));S['compare'](rows,expected)
    for bad in (rows[:-1],rows+[rows[0]],[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:]):
        try:S['compare'](bad,expected)
        except ValueError:pass
        else:raise ValueError('negative accepted')
    jobs=[(i//48,fixtures[i:i+48],False) for i in range(0,len(fixtures),48)]+[(0,fixtures[:1],True)]
    def execute(j):
        k,fs,negative=j;d=w/('%s-%03d'%('neg' if negative else 'guest',k));d.mkdir()
        src=d/'oracle.s'
        # Reuse the V275 full-register/full-memory store oracle.
        # Each encoded word differs, so compose the checked body only.
        out=['.text','.globl main','main:']
        for n,(seq,v) in enumerate(fs,1):
            lines=T['harness'](seq,[v],negative).splitlines()
            end=lines.index(' setzm fail_id')
            body=lines[3:end]
            require(body.count(' movei 0,1')==1,'fail marker')
            out.extend(' movei 0,%o'%n if line==' movei 0,1' else line for line in body)
        out+=lines[end:]
        src.write_text('\n'.join(out)+'\n')
        objects=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%i);L['run']([p/'bin/das','-c','-o',obj,s],d/('%d-as.log'%i),env);objects.append(obj)
        L['run']([p/'bin/dlink','--integer-abi=71','-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env)
        addr,link=C['replay'](objects,{},d,(),False);require(max(addr.values())<DATA,'image extent')
        want=(1,1) if negative else (0,0);logs=guest(p/'bin',d,addr,env,want,False)
        return dict(cell=d.name,checks=len(fs),negative=negative,expected=list(want),source_sha256=sha(src),objects=[sha(o) for o in objects],**link,**logs)
    with ThreadPoolExecutor(max_workers=3) as pool:guests=list(pool.map(execute,jobs))
    bind()
    result=dict(schema='gcc-pdp6-natural-word-gap-v511',compiler_sha256=sha(cc),forms_report_sha256=sha(a.forms),script_sha256=sha(__file__),source_sha256=old['source_sha256'],probe_sha256=sha(exe),vectors_sha256=sha(vec),samples_sha256=sha(w/'samples.tsv'),repeat_identical=True,joins=joins,samples=len(rows),instances=sum(j['instances'] for j in joins),guests=guests,positive_guest_checks=2*sum(j['checks'] for j in guests if not j['negative']),model_runs=2*len(guests),negative_controls=5,full_cost_complete=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',len(joins),'words',len(rows),'price samples',result['positive_guest_checks'],'guest checks',flush=True)
if __name__=='__main__':main()
