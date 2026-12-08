#!/usr/bin/env python3
"""Replay actual v301 range printer sequences with ordered pulse oracles.

Derive direct addressing, control, and bank occupancy independently.
Bind the printer sequences to their executed v301 guest source.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
WORD=(1<<36)-1
SIGN=1<<35
HALF=(1<<18)-1
ENTRY=0o1000
DATA=0o40000
OPS={'movei':0o201,'cail':0o301,'caml':0o311,'camge':0o315,
     'skipl':0o331,'skipge':0o335,'trna':0o604,'tdza':0o634,'jrst':0o254}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def signed(v):
    return v-(1<<36) if v&SIGN else v


def predict(image,regs,data,fall,taken,model):
    """Simulate only the verified direct forms, preserving bank state.

    Timing equations are the direct paths of word-price-v1 and
    control-price-v210, with separate physical bank availability.
    """
    regs=list(regs);pc=ENTRY;t=0;ready=[0,0];requests=[];intervals=[]
    def request(addr,rd,wr):
        requests.append((len(intervals),addr,int(addr<16),rd,wr))
    def read(tick,addr,rmw=False):
        request(addr,1,int(rmw))
        if addr<16:return tick+380
        bank=addr//DATA
        start=max(tick+50,ready[bank]);ready[bank]=start+4700
        return start+2700
    def store(tick,addr):
        require(addr<16,'unexpected core store')
        request(addr,0,1)
        return tick+420
    def operand(y):
        return regs[y] if y<16 else data if y==DATA else image[y-ENTRY]
    while pc not in (fall,taken):
        require(ENTRY<=pc<fall and len(intervals)<12,'unexpected PC')
        w=image[pc-ENTRY];op=w>>27;ac=(w>>23)&15;y=w&HALF
        require(not w&0o37000000,'indexed/indirect word')
        request(pc,1,0)
        start=max(t+250,ready[0]);ready[0]=start+4700
        u=start+2900;nextpc=pc+1
        if op==0o201:
            regs[ac]=y;u=store(u+401,ac)
        elif op in (0o301,0o311,0o315):
            a=regs[ac];b=y if op==0o301 else operand(y)
            u=read(u,ac)+100
            if op!=0o301:u=read(u,y)
            u+=1365+model['carry_extra'](~a&WORD,b)
            skip=signed(a)>=signed(b) if op==0o315 else signed(a)<signed(b)
            nextpc+=int(skip)
        elif op in (0o331,0o335):
            b=operand(y);u=read(u,y,True)+1265
            if ac:regs[ac]=b;u=store(u+100,ac)
            nextpc+=int(signed(b)>=0 if op==0o335 else signed(b)<0)
        elif op in (0o604,0o634):
            u=read(u,ac)+100
            if op==0o634:
                b=operand(y);u=read(u,y);regs[ac]&=~b&WORD
                u=store(u+1100,ac)
            else:u+=1000
            nextpc+=1
        elif op==0o254:
            require(ac==0 and y==taken,'branch target')
            u+=1000;nextpc=y
        else:raise ValueError('unexpected opcode %03o'%op)
        intervals.append((pc,nextpc,u-t));t=u;pc=nextpc
    return regs,pc,requests,intervals


def check(actual,expected):
    require(len(actual)==len(expected),'record extent')
    for i,(x,y) in enumerate(zip(expected,actual)):
        require(x==y,'record %d expected %s actual %s'%(i,x,y))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    parent=M/'PDP6-GCC-RUNTIME-CONTEXT-20261208-V311.json'
    require(sha(parent)=='36fd05e55b9c6561ece1f004ab3b4d07cc8e8734d07369f0ccdd718da6b52c4c','parent')
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    p=M/'PDP6-GCC-V300-FAILURE-REPAIR-20261207-V303.json'
    require(sha(p)=='30ea36876a291acc59e47ee35ee578a52dec11daace6aa08f3933f43c2451055','repair')
    repair=json.loads(p.read_text());require(sha(cc)==repair['cc1_sha256'],'compiler')
    prior=Path(repair['private_work'])/'replay-r3-v301';p=prior.with_suffix('.json')
    require(sha(p)==repair['reports'][p.name],'repair report')
    report=json.loads(p.read_text());byid={r['id']:r for r in report['results']}
    old=ROOT/'workdir/phase-g-coverage-v300'
    require(sha(old/'results-v300.jsonl')==report['original_results_sha256'],'original ledger')
    records=[json.loads(l) for l in (old/'results-v300.jsonl').read_text().splitlines()]
    R=runpy.run_path(str(old/'range-direct-r4-v300.py'))
    O=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
    model=runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
    sources={}
    for n in ('PDP6-GCC-CONTROL-PRICE-20261206-V210.json','PDP6-GCC-STATIC-WORD-20261206-V231.json'):
        for name,h in json.loads((M/n).read_text())['source_sha256'].items():
            require(sha(ROOT.parent/name)==h,'model source '+name)
            require(name not in sources or sources[name]==h,'conflicting source')
            sources[name]=h
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    expected=[];rows=[];cases=0;request_count=0;interval_count=0;prices=Counter()
    for bits in (71,72):
        group=[r for r in records if r['phase']=='direct-range' and ('-%d-'%bits) in r['id']]
        require(len(group)==98,'range extent')
        folder=prior/('range-printer-%d'%bits)
        require(sha(folder/'gdb.log')==byid[folder.name]['log_sha256'],'printer log')
        marks=[list(map(int,l.split()[1:])) for l in (folder/'gdb.log').read_text().splitlines() if l.startswith('CASE ')]
        require(len(marks)==98,'printer extent')
        with (a.work/('vectors-%d.tsv'%bits)).open('x') as vec:
            for i,r in enumerate(group):
                c=r['row'];id=r['id'];q=byid[id];d=a.work/id;d.mkdir()
                seq=(folder/('seq-%03d.s'%i)).read_text()
                text,ev=R['harness'](c,seq)
                require(q['status']=='PASS' and q['row']==c and q['vectors']==len(ev),'semantic join')
                require(hashlib.sha256(text.encode()).hexdigest()==sha(prior/id/'oracle.s')==q['source_sha256'],'emitted source join')
                asm=d/'seq.s';obj=d/'seq.dobj'
                asm.write_text('.text\n.globl main\n.globl fall\n.globl taken\nmain:\n'+re.sub(r'%L\d+','taken',seq)+'fall:\n setz 0,\ntaken:\n setz 0,\n')
                subprocess.run([a.prefix/'bin/das','-F','-C','-O',obj,asm],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=True)
                objects,selected,defs=O['resolve']([O['object_data'](O['words'](obj))],{})
                tw,dw,bw,addr,image=O['replay_image'](objects,defs,ENTRY)
                fall,taken=addr['fall'],addr['taken']
                require(not selected and addr['main']==ENTRY and fall-ENTRY==marks[i][3],'linked sequence extent')
                # Verify every actual word against the mnemonic and operands,
                # including relocated literal contents and branch targets.
                for j,line in enumerate(l for l in seq.splitlines() if l.strip()):
                    parts=line.split();op=OPS[parts[0]];ac=0;y=0
                    if len(parts)>1:
                        if parts[0]=='jrst':y=taken
                        else:
                            ac_s,y_s=parts[1].split(',');ac=int(ac_s,8)
                            if y_s.startswith('['):
                                y=image[j]&HALF
                                require(fall+2<=y<ENTRY+len(image) and image[y-ENTRY]==int(y_s[1:-1],8)&WORD,'literal contents')
                            else:y=int(y_s,8)&HALF
                    require(image[j]==(op<<27)|(ac<<23)|y,'exact encoded word')
                start=cases
                for e in ev:
                    regs=e['initial_registers']+[0o123456701234]
                    data=e['input'] if c['memory'] else 0o7654321
                    result,pc,req,intervals=predict(image,regs,data,fall,taken,model)
                    require(pc==(taken if c['branch'] and e['expected'] else fall),'independent branch')
                    require(all(v is None or v==result[j] for j,v in enumerate(e['expected_registers'])) and result[15]==regs[15],'independent result')
                    vec.write('%d %d %o %o %o '%(cases,len(image),fall,taken,data)+' '.join('%o'%x for x in regs+image)+'\n')
                    for j,(stage,address,fast,rd,wr) in enumerate(req):expected.append('REQ %d %d %d %06o %d %d %d'%(cases,j,stage,address,fast,rd,wr))
                    for j,(pc0,pc1,t) in enumerate(intervals):expected.append('INTERVAL %d %d %06o %06o %d'%(cases,j,pc0,pc1,t))
                    expected.append('REG %d %06o '%(cases,pc)+' '.join('%012o'%v for v in result))
                    expected.append('DONE %d %d'%(cases,len(req)))
                    prices[sum(x[2] for x in intervals)]+=1
                    cases+=1;request_count+=len(req);interval_count+=len(intervals)
                rows.append(dict(id=id,code=c['code'],bits=bits,cases=cases-start,
                                 first_case=start,sequence_sha256=sha(folder/('seq-%03d.s'%i)),
                                 object_sha256=sha(obj),words=['%012o'%v for v in image]))
    require(cases==2180 and len(rows)==196,'case extent')
    (a.work/'expected.txt').write_text('\n'.join(expected)+'\n')
    cpu=ROOT.parent/'pdp6';src=ROOT/'misc/compat/test-aap-range-sequence-v312.c';exe=a.work/'probe'
    subprocess.run(['cc','-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),src,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    for n in ('samples.txt','repeat.txt'):
        with (a.work/n).open('xb') as out:
            for bits in (71,72):
                with (a.work/('vectors-%d.tsv'%bits)).open('rb') as inp:
                    subprocess.run([exe],stdin=inp,stdout=out,check=True,timeout=120)
        actual=(a.work/n).read_text().splitlines()
        check(actual,expected)
    require(sha(a.work/'samples.txt')==sha(a.work/'repeat.txt')==sha(a.work/'expected.txt'),'repeat')
    changed=expected[:]
    i=next(i for i,l in enumerate(changed) if l.startswith('INTERVAL '))
    words=changed[i].split();words[-1]=str(int(words[-1])+1);changed[i]=' '.join(words)
    reg=expected[:];i=next(i for i,l in enumerate(reg) if l.startswith('REG '))
    words=reg[i].split();words[-1]='%012o'%(int(words[-1],8)^1);reg[i]=' '.join(words)
    bads=(expected[1:],expected[:1]+expected, [expected[1],expected[0]]+expected[2:],changed,reg)
    for bad in bads:
        try:check(bad,expected)
        except ValueError:pass
        else:raise ValueError('negative accepted')
    for n,h in sources.items():require(sha(ROOT.parent/n)==h,'model source drift')
    require(sha(cc)==repair['cc1_sha256'],'compiler drift')
    result=dict(schema='gcc-pdp6-range-sequence-v312',parent_sha256=sha(parent),
                cc1_sha256=sha(cc),script_sha256=sha(__file__),source_sha256=sha(src),
                cases=cases,groups=len(rows),requests=request_count,intervals=interval_count,
                model_source_sha256=sources,negative_controls=len(bads),repeat_identical=True,
                prices=dict(sorted(prices.items())),rows=rows,samples_sha256=sha(a.work/'samples.txt'),
                expected_sha256=sha(a.work/'expected.txt'),probe_sha256=sha(exe),
                vectors_sha256={str(b):sha(a.work/('vectors-%d.tsv'%b)) for b in (71,72)},
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',cases,'cases',request_count,'requests',interval_count,'intervals')


if __name__=='__main__':main()
