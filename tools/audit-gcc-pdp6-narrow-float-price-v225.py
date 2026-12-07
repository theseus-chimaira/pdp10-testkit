#!/usr/bin/env python3
"""Reproduce the exact complete-sequence PDP-6 conversion sample prices."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'misc/compat/test-aap-narrow-float-v225.c'
HEADER=ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp6-inline-float-prices-v225.h'


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();a.work.mkdir();cpu=ROOT.parent/'pdp6';cc=Path(shutil.which('cc')).resolve();exe=a.work/'probe-v225';data=a.work/'samples-v225.tsv'
    inputs=[Path(__file__),SRC,HEADER,ROOT/'misc/compat/test-aap-price-round-v1.c',ROOT/'misc/compat/test-aap-price-operands-v1.c',ROOT/'misc/compat/test-aap-price-control-v1.c',cpu/'emu/apr.c',cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c'];inputs+=sorted((cpu/'emu').glob('*.h'))+sorted((cpu/'tools').glob('*.h'));sources={str(n.resolve().relative_to(ROOT.parent)):sha(n) for n in inputs}
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),SRC,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    with data.open('xb') as f:subprocess.run([exe],stdout=f,check=True,timeout=240)
    groups=defaultdict(list);seen=Counter()
    with data.open() as f:
        for r in csv.DictReader(f,delimiter='\t'):
            width,pair,ac,inp,ticks=int(r['width']),int(r['pair']),int(r['ac']),int(r['input_octal'],8),int(r['ticks']);require(width in (9,18) and pair in (0,1) and ac in (1,4,13) and ticks>0,'sample domain');groups[width,pair].append(ticks);seen[width,pair,ac,inp]+=1
    expected=Counter()
    for ac in (1,4,13):
        for pair in (0,1):
            for width in (9,18):
                mask=(1<<width)-1;values=list(range(0,mask+1,1 if width==9 else 257));values += [(1<<k)-1 for k in range(width+1)]+[1<<k for k in range(width)]
                for n in values:
                    for upper in (0,((1<<36)-1)^mask):expected[width,pair,ac,n|upper]+=1
    require(seen==expected and sum(seen.values())==19068,'sample domain missing or duplicated')
    # Retain exact sample maxima, not a universal bound. The DF low AC
    # is the zero operand and needs no extra literal pool entry.
    lines=['/* Measured complete Type 166 narrow unsigned conversion sequences.','   Generated from test-aap-narrow-float-v225.c; sample maxima only. */','#ifndef GCC_PDP6_INLINE_FLOAT_PRICES_V225_H','#define GCC_PDP6_INLINE_FLOAT_PRICES_V225_H']
    for width,pair in ((9,0),(18,0),(9,1),(18,1)):
        lines.append('#define PDP6_%s_%s_INLINE_SAMPLE_V225 %d'%('QI' if width==9 else 'HI','DF' if pair else 'SF',max(groups[width,pair])))
    require(HEADER.read_text()=='\n'.join(lines+['#endif','']),'generated price header')
    # Every repeated input and every tested register assignment must
    # give the same complete-sequence interval for a fixed form/value.
    prices={}
    with data.open() as f:
        for r in csv.DictReader(f,delimiter='\t'):
            width,pair=int(r['width']),int(r['pair']);key=(width,pair,int(r['input_octal'],8)&((1<<width)-1));t=int(r['ticks']);require(prices.setdefault(key,t)==t,'AC or irrelevant upper-bit timing difference')
    for n,h in sources.items():require(sha(ROOT.parent/n)==h,'source drift '+n)
    report=dict(schema='gcc-pdp6-narrow-float-price-v225',source_sha256=sources,host_cc_sha256=sha(cc),probe_sha256=sha(exe),samples_sha256=sha(data),samples=sum(seen.values()),distinct_cases=len(seen),old_defect_controls=6,groups=[dict(width=k[0],pair=k[1],samples=len(v),minimum=min(v),maximum=max(v)) for k,v in sorted(groups.items())],source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 19068 sequence intervals and six old-defect controls; generated header exact',flush=True)


if __name__=='__main__':main()
