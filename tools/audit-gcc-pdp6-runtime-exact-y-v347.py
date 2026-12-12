#!/usr/bin/env python3
"""Extend v347 bounded timing samples to each representative linked Y.

Do not change the original vectors. Reuse the hash-bound probes and
independent models; preserve physical aliases when replacing an address.
Only the representative linked word of each form is covered, not every
possible link placement or dynamic effective address.
"""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
R=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-runtime-price-v347.py'))
S,C,B,D,P,sha,require=(R[k] for k in ('S','C','B','D','P','sha','require'))
WORD,HALF,VALUES=R['WORD'],R['HALF'],R['VALUES']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','price','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();prior=a.price.parent/'price-r2';require(sha(a.price)=='96e603b2d2ede8cb04fd7115be753738643492181f06624ccfcd65e47792e8f8','price anchor');r=json.loads(a.price.read_text());require(sha(ROOT/'tools/audit-gcc-pdp6-runtime-price-v347.py')==r['script_sha256'],'generator anchor')
    def bind():
        for k,h in r['tool_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
        for k,h in r['installed_sha256'].items():require(sha(prefix/k)==h,'installation drift '+k)
        for k,h in r['source_sha256'].items():require(sha(ROOT.parent/k)==h,'oracle drift '+k)
        for k,h in r['oracle_anchors'].items():require(sha(M/k)==h,'oracle anchor '+k)
    bind();model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'));ea=runpy.run_path(str(B['EA']));bm=runpy.run_path(str(B['MODEL']));components={(int(op,8),p,d,o,i,r):(a,b) for op,p,d,o,i,r,a,b in bm['derive']()};carry=ea['transfer'].carry_extra
    with D['FIXED'].open() as f:fixed={(int(x['opcode_octal'],8),x['operand']):int(x['base_ticks']) for x in csv.DictReader(f,delimiter='\t') if x['address_form']=='0'}
    groups=defaultdict(list);expected=defaultdict(dict);joins=[]
    def add(kind,v,want):
        k=len(groups[kind]);groups[kind].append((k,*v[1:]));expected[kind][k]=want
    for j in r['joins']:
        if j['representative_y_samples']:continue
        f=j['form'];op=int(f[0],8);ac,ind,x=f[1:4];y=int(j['representative'][-1],8)&HALF;kind=j['kind'];first=len(groups[kind]);seen=set()
        require(not ind,'indirect shape')
        def unique(v,want):
            v=tuple(v)
            if v[1:] not in seen:seen.add(v[1:]);add(kind,v,want)
        if kind=='control':
            fetch=(0o310<=op<=0o317 or 0o330<=op<=0o377 and bool(op&8) or op>=0o600 and bool(op&8))
            jump=0o320<=op<=0o367 and not op&8
            for v,_ in C['cases']([f]):
                k,_,_,_,_,_,target,ptr,av,bv,index,flags=v
                if x:index=((target-y)&HALF)|(index&~HALF)
                else:target=y
                if x and ac==x:av=index
                if fetch:bv=av if target==ac else index if x and target==x else bv
                if fetch or jump:require(target<0o40000 and target not in (0o1000,0o1001,0o1002),'probe address overlap')
                take,t=C['prediction'](model,op,ac,av,bv,[(y,index if x else None,False)],flags);unique((0,op,ac,x,0,y,target,0,av,bv,index,flags),(op,int(take),t))
        elif kind=='byte':
            require(op==0o133,'IBP only')
            for v,inner in B['cases']([f]):
                k,_,_,_,_,ptr,target,ix,slot,bp,av,data,index=v
                if x:index=((ptr-y)&HALF)|(index&~HALF);require(x not in (ac,ptr),'outer alias')
                else:ptr=y
                z=(0,op,ac,x,y,ptr,target,ix,slot,bp,av,data,index);unique(z,(op,B['predict'](z,inner,components,ea)))
        elif kind=='stack':
            require(op==0o261 and not x,'direct PUSH only')
            for v in P['cases']([f]):
                k,_,_,_,_,pc,sp,index,data,seed=v;z=(0,op,0,y,y,pc,sp,0,data,seed);take,t=P['predict'](z,ea);unique(z,(op,take,t))
        elif kind=='muldiv':
            require(not x,'direct multiply/divide only')
            if op==0o235:
                require(y>0,'nonzero immediate divisor');sign=1<<35
                for q in (0,1,-1,2,-2,sign-1,1-sign,0o123456701234,-0o123456701234):
                    for mag in (0,1,y-1):
                        rem=mag if q>=0 else -mag;h,l=D['pair'](q*y+rem);oq,orr,t=D['division'](h,l,y,True,carry);require((oq,orr)==(q&WORD,rem&WORD),'immediate division result');base=fixed[op,'immediate'];unique((0,op,ac,0,y,y,base,h,l,y,0,oq,orr),(op,base+t))
            else:
                require(op in (0o224,0o234) and y not in (ac,(ac+1)&15),'direct nonalias domain')
                for v in D['cases']([f],fixed,ea):
                    _,_,_,_,_,_,_,h,l,b,index,q,rem=v;base=fixed[op,'ac' if y<16 else 'core']
                    if op>=0o230:oq,orr,t=D['division'](h,l,b,True,carry);require((oq,orr)==(q,rem),'division result')
                    else:t=D['booth'](h,b,carry)
                    unique((0,op,ac,0,y,y,base,h,l,b,0,q,rem),(op,base+t))
        else:raise ValueError('unexpected missing exact word kind '+kind)
        require(len(groups[kind])>first,'empty exact word domain');joins.append(dict(form=f,representative=j['representative'],kind=kind,first=first,last=len(groups[kind])-1,samples=len(groups[kind])-first))
    require(len(joins)==47,'missing representative count');results={}
    for kind,vecs in sorted(groups.items()):
        src,fmt,check=R['SPECS'][kind];exe=prior/kind/'probe';old=r['results'][kind];require(sha(exe)==old['probe_sha256'],'probe identity');d=w/kind;d.mkdir();vec=d/'vectors.tsv';data=d/'samples.tsv';log=d/'probe.log'
        with vec.open('x') as out:
            for v in vecs:out.write((fmt+'\n')%v)
        for f in (data,d/'repeat.tsv'):
            with vec.open('rb') as i,f.open('xb') as o,log.open('ab') as e:subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=240)
        require(sha(data)==sha(d/'repeat.tsv'),'repeat mismatch');rows=list(csv.DictReader(data.open(),delimiter='\t'));check(rows,expected[kind]);require(len(rows)==len(vecs),'sample count')
        for bad in (rows[:-1],rows+[rows[0]],[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:]):
            try:check(bad,expected[kind])
            except ValueError:pass
            else:raise ValueError('negative accepted '+kind)
        results[kind]=dict(samples=len(rows),vectors_sha256=sha(vec),samples_sha256=sha(data),probe_sha256=sha(exe),log_sha256=sha(log),negative_controls=3,repeat_identical=True);print('PASS exact Y',kind,len(rows),flush=True)
    bind();out=dict(schema='gcc-pdp6-runtime-exact-y-v347',script_sha256=sha(__file__),price_sha256=sha(a.price),joins=joins,results=results,additional_representatives=47,combined_representatives=62,samples=sum(r['samples'] for r in results.values()),negative_controls=3*len(results),full_cost_complete=False,classification_changed=False)
    with a.output.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 47 additional representative linked words',out['samples'],'intervals',flush=True)

if __name__=='__main__':main()
