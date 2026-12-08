#!/usr/bin/env python3
"""Check exact divider repair words using the independent control oracle.

These are isolated noninterleaved instruction intervals, not a claim
about total division time or a combined sequence/request trace.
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
PARENT='389b561518d15298077a2a04bd81bb677c8d91a29f429d97727179423cc0dc8b'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    p=M/'PDP6-GCC-PRODUCER-FLOATING-RUNTIME-REBIND-20261207-V307.json'
    require(sha(p)==PARENT,'parent');parent=json.load(p.open())
    cc1=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc1)==parent['cc1_sha256'],'compiler')
    prior=Path(parent['private_work']);p=prior/'floating-runtime-r2-v307.json'
    require(sha(p)==parent['reports'][p.name],'runtime report')
    rt=json.load(p.open());trace=prior/'runtime-prep-v306/divdi3-v306.trace'
    require(sha(trace)==rt['new_runtime_trace_sha256'],'trace')
    member=trace.with_suffix('.dobj')
    require(all(sha(member)==x['object_sha256'] for x in rt['runtime_rows'] if x['status']=='CHANGED_DIVIDER'),'member')
    O=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
    repair=json.load((M/'PDP6-GCC-V300-FAILURE-REPAIR-20261207-V303.json').open())
    obj=O['object_data'](O['words'](member))
    words=(0o603040400000,0o661100400000)
    oldprefix=Path((ROOT/'workdir/phase-g-coverage-v287-path.txt').read_text().strip())/'prefix-v287'
    joins=[]
    for arch,key in (('base','libgcc.a'),('pdp6','pdp6/libgcc.a')):
        lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
        arc=O['archive'](lib/key);old=O['archive'](oldprefix/'lib/gcc-lib/pdp10-dec-none/3.2'/key)
        require(sha(lib/key)==repair['archive_replacement'][arch]['new_sha256'],'current archive')
        require(arc['members'][arc['index']['__udivdi3']]==obj,'selected divider')
        before=old['members'][old['index']['__udivdi3']]
        delta=Counter(obj['text']);delta.subtract(before['text'])
        require(all(delta[w]==2 for w in words),'repair word population')
        joins.append(dict(archive=key,words=['%012o'%w for w in words],instances=4))
    C=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-control-price-v210.py'))
    model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
    sources={}
    for n in ('PDP6-GCC-CONTROL-PRICE-20261206-V210.json','PDP6-GCC-STATIC-WORD-20261206-V231.json'):
        for name,h in json.load((M/n).open())['source_sha256'].items():
            require(sha(ROOT.parent/name)==h,'model source '+name)
            require(name not in sources or sources[name]==h,'conflicting source')
            sources[name]=h
    vals={0,1,WORD,HALF,1<<35,(1<<35)-1,0o525252525252,0o252525252525}
    vals.update(1<<n for n in range(36))
    vals.update(WORD^(1<<n) for n in range(36))
    expected={};groups={};vec=a.work/'vectors.tsv'
    with vec.open('x') as out:
        for word in words:
            op,ac,y=word>>27,(word>>23)&15,word&HALF
            require(word==((op<<27)|(ac<<23)|y),'direct word')
            outcomes=set();ticks=set()
            for v in sorted(vals):
                i=len(expected)
                take,price=C['prediction'](model,op,ac,v,y,[(y,None,False)],0)
                outcomes.add(int(take));ticks.add(price)
                expected[i]=(op,int(take),price)
                out.write('%d %03o %d 0 0 %06o %06o 000000 %012o %012o 000000000000 0\n'%(i,op,ac,y,y,v,y))
            groups['%012o'%word]=dict(samples=len(vals),outcomes=sorted(outcomes),ticks=sorted(ticks))
    require(groups['603040400000']['outcomes']==[0,1] and groups['661100400000']['outcomes']==[0],'control outcomes')
    cpu=ROOT.parent/'pdp6';cc=Path(shutil.which('cc')).resolve();exe=a.work/'probe'
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),ROOT/'misc/compat/test-aap-price-control-v210.c',cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    for n in ('samples.tsv','repeat.tsv'):
        with vec.open('rb') as i,(a.work/n).open('xb') as o,(a.work/'probe.log').open('ab') as e:
            subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=120)
    require(sha(a.work/'samples.tsv')==sha(a.work/'repeat.tsv'),'sample repeat')
    with (a.work/'samples.tsv').open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
    C['check'](rows,expected)
    for bad in (rows[:-1],rows+[rows[0]],[dict(rows[0],ticks=str(int(rows[0]['ticks'])+1))]+rows[1:]):
        try:C['check'](bad,expected)
        except ValueError:pass
        else:raise ValueError('negative accepted')
    require(sha(cc1)==parent['cc1_sha256'],'compiler drift')
    for n,h in sources.items():require(sha(ROOT.parent/n)==h,'source drift')
    report=dict(schema='gcc-pdp6-divider-word-price-v308',parent_sha256=PARENT,
                cc1_sha256=sha(cc1),script_sha256=sha(__file__),source_sha256=sources,
                joins=joins,groups=groups,samples=len(rows),negative_controls=3,
                vectors_sha256=sha(vec),samples_sha256=sha(a.work/'samples.tsv'),
                probe_sha256=sha(exe),repeat_identical=True,
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'exact word intervals',groups)


if __name__=='__main__':main()
