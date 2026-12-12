#!/usr/bin/env python3
"""Price only v355's additional exact linked words using existing oracles.

Every emitted word is preserved. Indexed effective operands and data
are varied over a bounded domain, not claimed to be all dynamic uses.
"""
import argparse
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
R = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-runtime-price-v347.py'))
S, C, B, D = (R[k] for k in ('S','C','B','D'))
H = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-shift-price-v211.py'))
sha, require = R['sha'], R['require']
WORD, HALF, VALUES = R['WORD'], R['HALF'], R['VALUES']
PARENT = 'f6bf5922340d892625e555ca6cec2b533ff3897409fd1c834c50682305149d1f'
PRICE = '96e603b2d2ede8cb04fd7115be753738643492181f06624ccfcd65e47792e8f8'
SHIFT = 'c3d45b90a93fb352e760126196ddd6f18392b2eacdd1f7ae1b0d749bfb6bdedb'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir()
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    r=load(M/'PDP6-GCC-PHASE-G-CLEAN-DELTA-20261208-V355.json',PARENT)
    prior=Path.home()/'tmp/gcc-phase-g-linked-v347.mgfqYRCJ/price-r2.json';old=load(prior,PRICE)
    shift=load(M/'PDP6-GCC-SHIFT-PRICE-20261206-V211.json',SHIFT)
    sources=dict(old['source_sha256'])
    for k,h in shift['source_sha256'].items():require(k not in sources or sources[k]==h,'oracle conflict '+k);sources[k]=h
    def bind():
        for k,h in r['installed_sha256'].items():require(sha(prefix/k)==h,'install '+k)
        for k,h in r['tool_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool '+k)
        for k,h in sources.items():require(sha(ROOT.parent/k)==h,'source '+k)
        for k,h in old['oracle_anchors'].items():require(sha(M/k)==h,'oracle anchor '+k)
    bind();model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'));ea=runpy.run_path(str(B['EA']));bm=runpy.run_path(str(B['MODEL']));components={(int(op,8),p,d,o,i,r):(a,b) for op,p,d,o,i,r,a,b in bm['derive']()};carry=ea['transfer'].carry_extra
    with D['FIXED'].open() as f:fixed={(int(x['opcode_octal'],8),x['operand']):int(x['base_ticks']) for x in csv.DictReader(f,delimiter='\t') if x['address_form']=='0'}
    groups=defaultdict(list);expected=defaultdict(dict);joins=[]
    def add(kind,v,want):
        k=len(groups[kind]);groups[kind].append((k,*v));expected[kind][k]=want
    for j in r['additional_form_keys']:
        f=j['form'];op=int(f[0],8);ac,ind,x=f[1:4];require(not ind,'indirect delta')
        kind='control' if 0o300<=op<=0o377 else 'byte' if op in (0o135,0o137) else 'shift' if op in (0o240,0o242) else 'muldiv' if op==0o235 else 'word'
        for encoded,occurrences in j['words']:
            word=int(encoded,8);y=word&HALF;require(word>>27==op and (word>>23)&15==ac and (word>>18)&15==x,'encoded shape');first=len(groups[kind]);seen=set()
            def unique(v,want):
                v=tuple(v)
                if v not in seen:seen.add(v);add(kind,v,want)
            if kind=='word' or kind=='control':
                imm=S['immediate'](op) if kind=='word' else 0o300<=op<=0o307
                targets=(y,) if not x else (0,1,HALF,0o525252) if imm else tuple(sorted({0,1,ac,x,0o1200,0o37777}))
                for target in targets:
                    if not imm:require(target<0o40000 and target not in (0o1000,0o1001,0o1002),'probe overlap')
                    for high in (0,WORD^HALF) if x else (0,):
                        index=((target-y)&HALF)|high if x else 0
                        for i,av in enumerate(VALUES):
                            bv=VALUES[(i+3)%len(VALUES)];av=index if x==ac and x else av;bv=target if imm else av if target==ac else index if x and target==x else bv;steps=[(y,index if x else None,False)]
                            v=(op,ac,x,0,y,target,0,av,bv,index)
                            if kind=='word':unique(v,(op,0,model['word_ticks'](op,ac,av,bv,steps)))
                            else:
                                take,t=C['prediction'](model,op,ac,av,bv,steps,0);unique((*v,0),(op,int(take),t))
            elif kind=='shift':
                for v,steps in H['cases']([f]):
                    _,_,_,_,_,target,av,bv,index,flags=v
                    if not x:target=y;index=0
                    else:index=((target-y)&HALF)|(index&~HALF)
                    if x==ac and x:av=index
                    resolved,t,_=ea['address_ticks']([(y,index if x else None,False)]);require(resolved==target,'shift EA');n=(target&255)-(256 if target&0o400000 else 0)
                    unique((op,ac,x,y,target,av,bv,index,flags),(op,t-3150+4650+75*abs(n)))
            elif kind=='byte':
                # Direct inner byte address with disjoint physical cells;
                # exact outer Y, every size and valid position endpoints.
                ptr=0o1200 if x else y;require(ptr<0o40000 and ptr!=ac and ptr!=x,'byte pointer');index=(ptr-y)&HALF if x else 0;target=0o1500
                require(target not in (ptr,ac,x),'byte operand overlap')
                for s in range(1,37):
                    for pos in sorted({0,(36-s)//2,36-s}):
                        bp=(pos<<30)|(s<<24)|target;av=0o525252123456;data=0o123456701234;v=(0,op,ac,x,y,ptr,target,0,0,bp,av,data,index)
                        unique(v[1:],(op,B['predict'](v,0,components,ea)))
            else:
                require(not x and y>0,'immediate divisor');sign=1<<35
                for quotient in (0,1,-1,2,-2,sign-1,1-sign,0o123456701234,-0o123456701234):
                    for mag in sorted({0,1,y-1}):
                        rem=mag if quotient>=0 else -mag;h,l=D['pair'](quotient*y+rem);oq,orr,t=D['division'](h,l,y,True,carry);require((oq,orr)==(quotient&WORD,rem&WORD),'division oracle');base=fixed[op,'immediate'];unique((op,ac,0,y,y,base,h,l,y,0,oq,orr),(op,base+t))
            require(len(groups[kind])>first,'empty exact word');joins.append(dict(form=f,word=encoded,instances=occurrences,kind=kind,first=first,last=len(groups[kind])-1,samples=len(groups[kind])-first))
    require(len(joins)==578 and len({tuple(j['form']) for j in joins})==59 and sum(j['instances'] for j in joins)==6039,'delta extent')
    specs=dict(R['SPECS']);specs['shift']=(H['SOURCE'],'%d %03o %d %d %06o %06o %012o %012o %012o %d',H['check'])
    print('Generated',{k:len(v) for k,v in groups.items()},flush=True)
    def job(kind):
        src,fmt,check=specs[kind];d=w/kind;d.mkdir();exe=d/'probe';log=d/'probe.log';vec=d/'vectors.tsv';data=d/'samples.tsv'
        if kind!='shift':
            src_exe=prior.parent/'price-r2'/kind/'probe';require(sha(src_exe)==old['results'][kind]['probe_sha256'],'prior probe');shutil.copyfile(src_exe,exe);exe.chmod(0o700)
        else:
            cpu=ROOT.parent/'pdp6';cc=Path(shutil.which('cc')).resolve()
            with (d/'build.log').open('wb') as f:subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),src,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],stdout=f,stderr=subprocess.STDOUT,check=True,timeout=180)
        with vec.open('x') as f:
            for v in groups[kind]:f.write((fmt+'\n')%v)
        for f in (data,d/'repeat.tsv'):
            with vec.open('rb') as i,f.open('xb') as o,log.open('ab') as e:subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=240)
        require(sha(data)==sha(d/'repeat.tsv'),'repeat mismatch');rows=list(csv.DictReader(data.open(),delimiter='\t'));check(rows,expected[kind]);require(len(rows)==len(groups[kind]),'sample extent')
        for bad in (rows[:-1],rows+[rows[0]],[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:]):
            try:check(bad,expected[kind])
            except ValueError:pass
            else:raise ValueError('negative accepted '+kind)
        print('PASS',kind,len(rows),'intervals',flush=True);return kind,dict(samples=len(rows),vectors_sha256=sha(vec),samples_sha256=sha(data),probe_sha256=sha(exe),log_sha256=sha(log),negative_controls=3,repeat_identical=True)
    with ThreadPoolExecutor(max_workers=3) as pool:results=dict(pool.map(job,sorted(groups)))
    bind();out=dict(schema='gcc-pdp6-delta-price-v356',parent_sha256=PARENT,prior_price_sha256=PRICE,shift_anchor_sha256=SHIFT,script_sha256=sha(__file__),source_sha256=sources,joins=joins,results=results,forms=59,exact_words=578,instances=6039,samples=sum(x['samples'] for x in results.values()),negative_controls=3*len(results),classification_changed=False,full_cost_complete=False)
    with a.output.open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',out['forms'],out['exact_words'],out['samples'],flush=True)


if __name__=='__main__':main()
