#!/usr/bin/env python3
"""Measure bounded contexts for 62 runtime forms absent from v261.

Reuse source-bound independent result and timing oracles. These are
isolated AAP IT0 intervals, not dynamic application timing or complete
operand/address coverage. Keep the representative linked word visible.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
S=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-word-v231.py'))
C=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-control-price-v210.py'))
B=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-byte-price-v212a.py'))
D=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-muldiv-price-v213.py'))
P=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-stack-price-v215.py'))
sha,require=S['sha'],S['require']
WORD,HALF,VALUES=S['WORD'],S['HALF'],S['VALUES']
ANCHORS={
 'PDP6-GCC-STATIC-WORD-20261206-V231.json':'f523d4a452183368fb91ab4f5b3b54d7e7e9f7ba1a0664ce168495628f3f0395',
 'PDP6-GCC-CONTROL-PRICE-20261206-V210.json':'7bedece744fa22807f5f46c59658315f6d9aa54091fb970e8a38b2a91ba5309b',
 'PDP6-GCC-BYTE-PRICE-20261206-V212A.json':'a843df763dbf6873804fc803bac2f952186e0b570aaf88af7adb4d4428807932',
 'PDP6-GCC-MULDIV-PRICE-20261206-V213.json':'9a7e602f1806b6158840d774473ef26a6f506c943b09fc92caeaecb18c5c92e6',
 'PDP6-GCC-STACK-PRICE-20261206-V215.json':'9632d16b7c3b1ea5a6851732981147c561738768b04c3093060680d4e8791ac1',
 'PDP6-PRICE-MULDIV-MODEL-20261203-V1.tsv':'af6dd6df2cf9fd5401cc9ecff835420ce68b05ee0917d2bd4911a2ab68a0dda9',
 'PDP6-PRICE-BYTE-DOMAIN-MODEL-20261203-V1.tsv':'63d28e60f34a632a58f715b327a29a76736a6d51c067919398aa8c4f442ef3fe',
}
SPECS={
 'word':(S['SOURCE'],'%d %03o %d %d %d %06o %06o %06o %012o %012o %012o',S['compare']),
 'control':(C['SOURCE'],'%d %03o %d %d %d %06o %06o %06o %012o %012o %012o %d',C['check']),
 'byte':(B['SOURCE'],'%d %03o %d %d %06o %06o %06o %d %06o %012o %012o %012o %012o',B['check']),
 'muldiv':(D['SOURCE'],'%d %03o %d %d %06o %06o %d %012o %012o %012o %012o %012o %012o',D['check']),
 'stack':(P['SOURCE'],'%d %03o %d %06o %06o %06o %012o %012o %012o %d',P['check']),
}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','linked','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin=prefix/'bin';require(sha(a.linked)=='056cdf84facf7910fc8acf58da2dd31487e5d2c6c87f4b65eede62fa9d3a0a2d','linked report');r=json.loads(a.linked.read_text());sources={}
    for n,h in ANCHORS.items():
        path=M/n;require(sha(path)==h,'oracle anchor '+n)
        if path.suffix=='.json':
            for k,v in json.loads(path.read_text())['source_sha256'].items():require(k not in sources or sources[k]==v,'source identity conflict '+k);sources[k]=v
    def bind():
        for k,h in r['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
        for k,h in r['installed_sha256'].items():require(sha(prefix/k)==h,'installation drift '+k)
        for k,h in sources.items():require(sha(ROOT.parent/k)==h,'oracle source drift '+k)
    bind();model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'));ea=runpy.run_path(str(B['EA']));bm=runpy.run_path(str(B['MODEL']));components={(int(op,8),p,d,o,i,r):(a,b) for op,p,d,o,i,r,a,b in bm['derive']()};require(len(components)==400,'byte component domain')
    with D['FIXED'].open() as f:fixed={(int(x['opcode_octal'],8),x['operand']):int(x['base_ticks']) for x in csv.DictReader(f,delimiter='\t') if x['address_form']=='0'}
    carry=ea['transfer'].carry_extra;forms={tuple(f):n for f,n in r['callers']['unmatched_linked_forms']};examples={tuple(f):v for f,v in r['callers']['unmatched_examples']};require(len(forms)==62 and set(forms)==set(examples)=={tuple(f) for f,n in r['dependency']['unmatched_linked_forms']},'form domain')
    groups=defaultdict(list);expected=defaultdict(dict);joins=[]
    def add(kind,v,want):
        k=len(groups[kind]);groups[kind].append((k,*v[1:]));expected[kind][k]=want
    for f,n in sorted(forms.items()):
        code,ac,ind,x,loc,alias,rel=f;op=int(code,8);require(not ind,'unexpected indirect form');word=int(examples[f][-1],8);y=word&HALF;require(word>>27==op and (word>>23)&15==ac and (word>>18)&15==x,'representative word')
        kind='control' if 0o300<=op<=0o377 or 0o600<=op<=0o677 else 'byte' if op==0o133 else 'muldiv' if 0o220<=op<=0o237 else 'stack' if op==0o261 else 'word';first=len(groups[kind]);exact_count=0
        if kind=='control':
            for v,steps in C['cases']([f]):
                take,t=C['prediction'](model,v[1],v[2],v[8],v[9],steps,v[-1]);add(kind,v,(op,int(take),t));exact_count+=v[5]==y
        elif kind=='byte':
            for v,inner in B['cases']([f]):add(kind,v,(op,B['predict'](v,inner,components,ea)));exact_count+=v[4]==y
        elif kind=='muldiv':
            for v in D['cases']([f],fixed,ea):
                _,_,_,_,_,_,base,h,l,b,index,q,rem=v
                if op>=0o230:
                    oq,orr,t=D['division'](h,l,b,op>=0o234,carry);require((oq,orr)==(q,rem),'division oracle')
                else:t=D['booth'](h,b,carry)
                add(kind,v,(op,base+t));exact_count+=v[4]==y
        elif kind=='stack':
            for v in P['cases']([f]):
                take,t=P['predict'](v,ea);add(kind,v,(op,take,t));exact_count+=v[3]==y
        else:
            imm=S['immediate'](op);seen=set()
            # Keep the actual representative Y for indexed and direct
            # contexts. For indexed memory forms vary the resolved EA
            # and dirty high index halves, including operand aliases.
            targets=(y,) if not x else (0,1,HALF,0o525252) if imm else tuple(range(16))+S['CORE']
            for target in targets:
                for high in (0,1<<35,WORD^HALF) if x else (0,):
                    index=((target-y)&HALF)|high if x else 0
                    for i,av in enumerate(VALUES):
                        bv=VALUES[(i+3)%len(VALUES)];av=index if x==ac and x else av;bv=target if imm else av if target==ac else index if x and target==x else bv
                        if not imm:require(target<0o40000 and target not in (0o1000,0o1001,0o1002),'representative core context outside probe')
                        v=(0,op,ac,x,0,y,target,0,av,bv,index)
                        if v in seen:continue
                        seen.add(v);add(kind,v,(op,0,model['word_ticks'](op,ac,av,bv,[(y,index if x else None,False)])));exact_count+=1
        last=len(groups[kind])-1;require(last>=first,'empty form');joins.append(dict(form=list(f),instances=n,representative=examples[f],kind=kind,first=first,last=last,samples=last-first+1,representative_y_samples=exact_count,scope='selected historical isolated contexts; no universal timing or application execution claim'))
    require(len(joins)==62,'join extent');cpu=ROOT.parent/'pdp6';cc=Path(shutil.which('cc')).resolve();print('Generated',dict((k,len(v)) for k,v in groups.items()),flush=True)
    def job(kind):
        src,fmt,check=SPECS[kind];d=w/kind;d.mkdir();vec=d/'vectors.tsv';data=d/'samples.tsv';exe=d/'probe';log=d/'probe.log'
        with vec.open('x') as out:
            for v in groups[kind]:out.write((fmt+'\n')%v)
        with (d/'build.log').open('wb') as out:subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),src,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],stdout=out,stderr=subprocess.STDOUT,check=True,timeout=180)
        for f in (data,d/'repeat.tsv'):
            with vec.open('rb') as i,f.open('xb') as o,log.open('ab') as e:subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=240)
        require(sha(data)==sha(d/'repeat.tsv'),'repeat mismatch '+kind);rows=list(csv.DictReader(data.open(),delimiter='\t'));check(rows,expected[kind]);require(len(rows)==len(groups[kind]),'sample extent')
        for bad in (rows[:-1],rows+[rows[0]],[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:]):
            try:check(bad,expected[kind])
            except ValueError:pass
            else:raise ValueError('negative accepted '+kind)
        print('PASS',kind,len(rows),'intervals, exact repeat, three negatives',flush=True);return kind,dict(samples=len(rows),vectors_sha256=sha(vec),samples_sha256=sha(data),probe_sha256=sha(exe),repeat_identical=True,negative_controls=3,log_sha256=sha(log))
    with ThreadPoolExecutor(max_workers=2) as pool:results=dict(pool.map(job,sorted(groups)))
    bind();out=dict(schema='gcc-pdp6-runtime-price-v347',script_sha256=sha(__file__),linked_sha256=sha(a.linked),oracle_anchors=ANCHORS,source_sha256=sources,tool_sha256=r['tool_sha256'],installed_sha256=r['installed_sha256'],joins=joins,results=results,forms=62,samples=sum(x['samples'] for x in results.values()),negative_controls=3*len(results),full_cost_complete=False,classification_changed=False,guest_runs=0)
    with a.output.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',out['forms'],'forms',out['samples'],'bounded intervals',flush=True)

if __name__=='__main__':main()
