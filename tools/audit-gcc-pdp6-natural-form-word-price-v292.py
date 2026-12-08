#!/usr/bin/env python3
"""Measure five new ordinary word/control forms at exact linked Y fields.

The sixth form ILDB is deliberately excluded: its incrementing byte
pointer, aliases and ordered memory requests need a separate oracle.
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
WORD=(1<<36)-1
HALF=(1<<18)-1
SIGN=1<<35
ANCHOR='2517c8b2899d38c74ab57c8d56d195f216b3bf7ad46c25102f16d0156643f906'
VALUES=(0,1,WORD,SIGN,SIGN-1,HALF,0o123456543210,0o525252525252,0o252525252525)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('words-report','prefix','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args()
    a.work.mkdir()
    require(sha(a.words_report)==ANCHOR,'exact word evidence')
    report=load(a.words_report)
    cc1=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc1)==report['cc1_sha256'],'compiler identity')
    W=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-word-v231.py'))
    C=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-control-price-v210.py'))
    model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
    manifests=[M/'PDP6-GCC-STATIC-WORD-20261206-V231.json',M/'PDP6-GCC-CONTROL-PRICE-20261206-V210.json']
    sources={}
    for p in manifests:
        for n,h in load(p)['source_sha256'].items():
            require(sha(ROOT.parent/n)==h,'model source drift '+n)
            require(n not in sources or sources[n]==h,'conflicting source identity')
            sources[n]=h
    groups={'word':[], 'control':[]}; expected={k:{} for k in groups}
    joins=[];pending=[]
    for j in report['joins']:
        f=j['form'];op=int(f[0],8);ac,ind,x=f[1:4]
        if op==0o134:
            pending.append(j);continue
        require(not ind and op in (0o200,0o325,0o603,0o607),'unexpected form')
        kind='word' if op==0o200 else 'control'
        first=len(groups[kind]);seen=set();outcomes=set()
        for word,_ in j['words']:
            y=int(word,8)&HALF
            if op==0o200:
                require(x==14 and ac==0,'indexed move domain')
                # Actual Y, every fast-memory E, representative core and
                # wraparound addresses, and dirty high index halves.
                for ea in (*range(16),0o20,0o77,0o1200,0o37777):
                    for high in (0,SIGN,WORD^HALF):
                        idx=((ea-y)&HALF)|high
                        for av,bv in ((0,WORD),(WORD,0),(SIGN,SIGN-1),(0o123456543210,0o525252525252)):
                            b=av if ea==ac else idx if ea==x else bv
                            v=(op,ac,x,0,y,ea,0,av,b,idx)
                            if v in seen:continue
                            seen.add(v);key=len(groups[kind])
                            expected[kind][key]=(op,0,model['word_ticks'](op,ac,av,b,[(y,idx,False)]))
                            groups[kind].append(v)
            else:
                require(not x,'direct control domain')
                mask=y<<18 if op&1 else y
                vals=set(VALUES)|{mask,mask^WORD}
                vals.update(1<<i for i in range(36))
                for av in sorted(vals):
                    v=(op,ac,0,0,y,y,0,av,y,0,0)
                    if v in seen:continue
                    seen.add(v);key=len(groups[kind])
                    take,ticks=C['prediction'](model,op,ac,av,y,[(y,None,False)],0)
                    expected[kind][key]=(op,int(take),ticks)
                    outcomes.add(int(take));groups[kind].append(v)
                require(outcomes=={0,1},'both control outcomes required')
        joins.append(dict(form=f,instances=j['instances'],words=j['words'],group=kind,
                          first=first,last=len(groups[kind])-1,samples=len(groups[kind])-first,
                          outcomes=sorted(outcomes),policy='bounded exact-word and selected operand/address contexts'))
    require(len(joins)==5 and len(pending)==1,'scope')
    cpu=ROOT.parent/'pdp6';cc=Path(shutil.which('cc')).resolve()
    results={}
    for kind,src,check in (('word',W['SOURCE'],W['compare']),('control',ROOT/'misc/compat/test-aap-price-control-v210.c',C['check'])):
        d=a.work/kind;d.mkdir()
        vec=d/'vectors.tsv';data=d/'samples.tsv';exe=d/'probe'
        with vec.open('x') as out:
            for i,v in enumerate(groups[kind]):
                fmt='%d %03o %d %d %d %06o %06o %06o %012o %012o %012o'
                if kind=='control':fmt+=' %d'
                out.write((fmt+'\n')%((i,)+v))
        subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),src,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
        for out in (data,d/'repeat.tsv'):
            with vec.open('rb') as i,out.open('xb') as o,(d/'probe.log').open('ab') as e:
                subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=120)
        require(sha(data)==sha(d/'repeat.tsv'),'sample repeat')
        with data.open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
        check(rows,expected[kind])
        for bad in (rows[:-1],rows+[rows[0]],[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:]):
            try:check(bad,expected[kind])
            except ValueError:pass
            else:raise ValueError('negative accepted')
        results[kind]=dict(samples=len(rows),vectors_sha256=sha(vec),samples_sha256=sha(data),
                           probe_sha256=sha(exe),repeat_identical=True,negative_controls=3)
    require(sha(cc1)==report['cc1_sha256'],'compiler drift')
    for n,h in sources.items():require(sha(ROOT.parent/n)==h,'source drift '+n)
    result=dict(schema='gcc-pdp6-natural-form-word-price-v292',words_report_sha256=ANCHOR,
                cc1_sha256=sha(cc1),script_sha256=sha(__file__),source_sha256=sources,
                source_manifest_sha256={p.name:sha(p) for p in manifests},host_cc_sha256=sha(cc),
                joins=joins,pending=pending,groups=results,samples=sum(r['samples'] for r in results.values()),
                negative_controls=6,source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 5 forms',result['samples'],'exact intervals; ILDB pending')


if __name__=='__main__':main()
