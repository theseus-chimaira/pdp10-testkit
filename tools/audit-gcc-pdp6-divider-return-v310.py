#!/usr/bin/env python3
"""Verify the exact two-word divider return sequence and ordered requests.

Compose independent single-instruction prices with the existing core
occupancy model. The probe checks the complete conditional sequence,
all ACs and the immutable instruction words.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
WORD=(1<<36)-1
SIGN=1<<35
MASK=1<<17
ENTRY=0o1000
WORDS=(0o603040400000,0o661100400000)
PARENT='fa2f0646dc5ad6815d117945743d7c51d1c1db9ff01405255f95d0ecdecd79e5'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def check(lines,expected):
    """Compare every pulse record in order, not an unordered population."""
    got=lines.splitlines()
    require(got==expected,'ordered requests, intervals or case extent differ')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    p=M/'PDP6-GCC-HOOK-DIVIDER-PRICE-20261207-V308.json'
    require(sha(p)==PARENT,'parent')
    prior=json.loads(p.read_text())
    cc1=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc1)==prior['cc1_sha256'],'compiler')
    repair_path=M/'PDP6-GCC-V300-FAILURE-REPAIR-20261207-V303.json'
    require(sha(repair_path)=='30ea36876a291acc59e47ee35ee578a52dec11daace6aa08f3933f43c2451055','repair')
    repair=json.loads(repair_path.read_text())
    O=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
    oldprefix=Path((ROOT/'workdir/phase-g-coverage-v287-path.txt').read_text().strip())/'prefix-v287'
    joins=[]
    for arch,key in (('base','libgcc.a'),('pdp6','pdp6/libgcc.a')):
        p=cc1.parent/key
        require(sha(p)==repair['archive_replacement'][arch]['new_sha256'],'archive')
        arc=O['archive'](p)
        off=arc['index']['__udivdi3'];obj=arc['members'][off]
        require(off==arc['index']['__umoddi3'],'divider member')
        sites=[i for i in range(len(obj['text'])-1)
               if tuple(obj['text'][i:i+2])==WORDS]
        oldpath=oldprefix/'lib/gcc-lib/pdp10-dec-none/3.2'/key
        require(sha(oldpath)==repair['archive_replacement'][arch]['old_sha256'],'prior archive')
        old=O['archive'](oldpath);before=old['members'][old['index']['__udivdi3']]
        prior_sites=[i for i in range(len(before['text'])-1)
                     if tuple(before['text'][i:i+2])==WORDS]
        # The signed return path already used this sequence. The two
        # new public unsigned return sites precede it in the module.
        require(prior_sites==[81] and sites==[5,19,85],'actual sequence extent')
        require(not any(sec==1 and i in {j+k for j in sites for k in (0,1)}
                        for sec,typ,target,i,sym,add in obj['relocs']),'sequence relocation')
        joins.append(dict(archive=key,archive_sha256=sha(p),member_offset=off,
                          text_offsets=sites,added_offsets=sites[:2],prior_text_offsets=prior_sites,words=['%012o'%w for w in WORDS]))
    # Derive the carry-over from the original core fetch acceptance
    # and occupancy constants. No measured sequence price is an input.
    model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
    memory=model['ea_model'].transfer.Memory()
    ready=memory.ready
    require(ready==4950,'core initial ready')
    high={0,1,WORD,SIGN,SIGN-1,0o525252525252,0o252525252525,0o777777}
    high.update(1<<n for n in range(36))
    high.update(WORD^(1<<n) for n in range(36))
    low={0,1,SIGN-1,1<<34,(1<<34)-1,0o125252525252,0o252525252525,0o777777}
    basis={0,SIGN-1}|{1<<n for n in range(35)}|{(SIGN-1)^(1<<n) for n in range(35)}
    pairs=sorted({(h,l) for h in high for l in low}|{(h,l) for h in (0,SIGN) for l in basis})
    expected=[];population=Counter();intervals=Counter()
    def request(i,n,stage,addr,fast,rd,wr):
        expected.append('REQ %d %d %d %06o %d %d %d'%(i,n,stage,addr,fast,rd,wr))
    def interval(i,stage,pc,nextpc,ticks):
        expected.append('INTERVAL %d %d %06o %06o %d'%(i,stage,pc,nextpc,ticks))
        intervals[ticks]+=1
    vec=a.work/'vectors.tsv'
    with vec.open('x') as out:
        for i,(h,l) in enumerate(pairs):
            out.write('%d %012o %012o\n'%(i,h,l))
            first=model['word_ticks'](0o603,1,h,MASK,[(MASK,None,False)])
            second=model['word_ticks'](0o661,2,l,MASK,[(MASK,None,False)])
            # Fresh fetch acceptance is IT0+250; the previous bank
            # remains occupied until IT0(first)+Memory.ready.
            wait=max(0,ready-(first+250))
            request(i,0,0,ENTRY,0,1,0)
            request(i,1,0,1,1,1,0)
            if h&SIGN:
                request(i,2,1,ENTRY+1,0,1,0)
                request(i,3,1,2,1,1,0)
                request(i,4,1,2,1,0,1)
                interval(i,0,ENTRY,ENTRY+1,first)
                interval(i,1,ENTRY+1,ENTRY+2,second+wait)
                expected.append('DONE %d 5'%i)
                population['execute_tlo']+=1
                population['requests']+=5
            else:
                interval(i,0,ENTRY,ENTRY+2,first)
                expected.append('DONE %d 2'%i)
                population['skip_tlo']+=1
                population['requests']+=2
    require(population['execute_tlo'] and population['skip_tlo'],'both paths')
    (a.work/'expected.txt').write_text('\n'.join(expected)+'\n')
    sources={}
    for n in ('PDP6-GCC-CONTROL-PRICE-20261206-V210.json','PDP6-GCC-STATIC-WORD-20261206-V231.json'):
        for name,h in json.loads((M/n).read_text())['source_sha256'].items():
            require(sha(ROOT.parent/name)==h,'model source '+name)
            require(name not in sources or sources[name]==h,'conflicting source')
            sources[name]=h
    src=ROOT/'misc/compat/test-aap-divider-return-v310.c'
    cpu=ROOT.parent/'pdp6';cc=Path(shutil.which('cc')).resolve();exe=a.work/'probe'
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),src,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    for n in ('samples.txt','repeat.txt'):
        with vec.open('rb') as i,(a.work/n).open('xb') as o,(a.work/'probe.log').open('ab') as e:
            subprocess.run([exe],stdin=i,stdout=o,stderr=e,check=True,timeout=120)
        check((a.work/n).read_text(),expected)
    require(sha(a.work/'samples.txt')==sha(a.work/'repeat.txt')==sha(a.work/'expected.txt'),'exact repeat')
    bads=[expected[1:],expected[:1]+[expected[0]]+expected[1:],
          [expected[1],expected[0]]+expected[2:],
          [x.replace(' 4630',' 4631') if x.startswith('INTERVAL ') else x for x in expected]]
    for bad in bads:
        try:check('\n'.join(bad)+'\n',expected)
        except ValueError:pass
        else:raise ValueError('negative accepted')
    for n,h in sources.items():require(sha(ROOT.parent/n)==h,'source drift')
    require(sha(cc1)==prior['cc1_sha256'],'compiler drift')
    r=dict(schema='gcc-pdp6-divider-return-v310',parent_sha256=PARENT,
           cc1_sha256=sha(cc1),script_sha256=sha(__file__),source_sha256=sha(src),
           model_source_sha256=sources,joins=joins,cases=len(pairs),
           paths=dict(population),intervals={str(k):v for k,v in sorted(intervals.items())},
           skip_ticks=4630,execute_ticks=9850,core_carry_ticks=70,
           negative_controls=len(bads),repeat_identical=True,
           vectors_sha256=sha(vec),samples_sha256=sha(a.work/'samples.txt'),
           expected_sha256=sha(a.work/'expected.txt'),probe_sha256=sha(exe),
           scope='single private noninterleaved core; fast ACs; clear input low redundant bit',
           whole_divider_timing_complete=False,source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(r,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',len(pairs),'pairs',dict(population),dict(intervals))


if __name__=='__main__':main()
