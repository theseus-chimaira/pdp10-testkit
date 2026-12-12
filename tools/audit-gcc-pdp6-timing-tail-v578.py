#!/usr/bin/env python3
"""Expand the final DPB/SKIP timing domain and measure ADJBP sequences.

Use a separate state oracle for the emitted instructions. A comparison
with summed isolated instruction costs is exploratory until the actual
consecutive intervals agree. Keep every failing case in the report.
"""
import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT/'manifests'
WORD = (1<<36)-1
HALF = (1<<18)-1
SIGN = 1<<35
ENTRY = 0o1000
SP = 0o777700002000
VALUES = (0,1,WORD,SIGN,SIGN-1,0o525252525252,0o123456701234)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok, message):
    if not ok: raise ValueError(message)


def load(p, h):
    require(sha(p)==h,'identity '+str(p))
    return json.loads(Path(p).read_text())


def signed(x):
    return x-(1<<36) if x&SIGN else x


def ins(op, ac, x, y):
    return (op<<27)|(ac<<23)|(x<<18)|y


EA = runpy.run_path(str(ROOT/'tools/derive-pdp6-ea-price-v1.py'))
WM = runpy.run_path(str(ROOT/'tools/derive-pdp6-word-price-v1.py'))
CTL = runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-control-price-v210.py'))
ST = runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-stack-price-v215.py'))
OLD = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-adjbp-v127.py'))
with (M/'PDP6-PRICE-BYTE-DOMAIN-MODEL-20261203-V1.tsv').open() as f:
    COMPONENTS={(int(r['opcode_octal'],8),r['pointer'],r['data'],int(r['outer']),int(r['inner']),int(r['rollover'])):(int(r['width_base_ticks']),int(r['overlap_floor_ticks'])) for r in csv.DictReader(f,delimiter='\t')}


def byte_ticks(op, ptr, bp, dest, y, ix, inner):
    """Existing endpoint components, full actual inner index value."""
    s=(bp>>24)&63;p=(bp>>30)&63;roll=int(op==0o133 and p<s)
    pc='ac' if ptr<16 else 'core';dc='-' if op==0o133 else 'ac' if dest<16 else 'core'
    base,floor=COMPONENTS[op,pc,dc,0,0,roll]
    if inner is not None:base+=645+EA['transfer'].carry_extra(bp&HALF,inner)
    _,t,mem=EA['address_ticks']([(y,ix,False)]);delay=t-3150
    if pc=='core':delay=max(t+50,mem.ready)-max(3200,mem.ready)
    if op==0o133:
        return base+delay+(WM['increment_ticks'](bp&HALF)-WM['increment_ticks'](0) if roll else 0)
    return 75*p+max(base+75*(s-1)+delay,floor+(delay if pc=='core' else 0))


def bank(addr, interleaved):
    return addr&1 if interleaved else addr>>14


def skip_ticks(start, ea, ac, interleaved):
    # IT0, instruction fetch at 250; direct FT0 at 3150.
    # Operand read/modify/write uses the second half of its core cycle.
    ready=4950 if bank(start,interleaved)==bank(ea,interleaved) else 0
    t=max(3200,ready)+2700+1000+265
    return t+(100+420 if ac else 0)


def step(mem, pc):
    w=mem[pc];op=w>>27;ac=(w>>23)&15;x=(w>>18)&15;y=w&HALF
    require(not w&(1<<22),'unexpected indirection')
    a=mem[ac];ix=mem[x] if x else None;addr=(y+(ix or 0))&HALF
    steps=[(y,ix,False)];n=pc+1
    if op in (0o133,0o135,0o137):
        bp=mem[addr];p=(bp>>30)&63;s=(bp>>24)&63
        require(1<=s<=36,'invalid size')
        if op==0o133:
            new=OLD['forward'](bp,1);t=byte_ticks(op,addr,bp,0,y,ix,None);mem[addr]=new
        else:
            require(p+s<=36 and not bp&(1<<22),'invalid field')
            bx=(bp>>18)&15;inner=mem[bx] if bx else None;dest=((bp&HALF)+(inner or 0))&HALF
            t=byte_ticks(op,addr,bp,dest,y,ix,inner);mask=(1<<s)-1
            if op==0o135:mem[ac]=(mem[dest]>>p)&mask
            else:mem[dest]=(mem[dest]&~(mask<<p))|((a&mask)<<p)
    elif op in (0o261,0o262):
        sp=mem[15];base=sp if op==0o261 else (sp-0o1000001)&WORD
        value=mem[addr] if op==0o261 else mem[sp&HALF]
        _,t=ST['predict']((0,op,x,y,addr,n,base,ix or 0,value,0),EA)
        if op==0o261:mem[15]=(sp+0o1000001)&WORD;mem[mem[15]&HALF]=value
        else:mem[addr]=value;mem[15]=base
    elif op in (0o254,0o322,0o327,0o367,0o355,0o307,0o311):
        b=mem[addr] if op in (0o355,0o311) else addr
        taken,t=CTL['prediction'](WM,op,ac,a,b,steps,0)
        if op==0o367:mem[ac]=(a-1)&WORD
        if op==0o355:
            mem[addr]=(b+1)&WORD
            if ac:mem[ac]=mem[addr]
        if taken:n=addr if op in (0o254,0o322,0o327,0o367) else n+1
    else:
        require(op in (0o200,0o270,0o274,0o275,0o550,0o542),'unexpected opcode %03o'%op)
        b=addr if op==0o275 else mem[addr];t=WM['word_ticks'](op,ac,a,b,steps)
        if op==0o200:mem[ac]=b
        elif op==0o270:mem[ac]=(a+b)&WORD
        elif op in (0o274,0o275):mem[ac]=(a-b)&WORD
        elif op==0o550:mem[ac]=b&HALF
        else:mem[addr]=(b&~HALF)|(a&HALF)
    return n,t


def regs():
    m={i:(0o12345670123+i*0o10203)&WORD for i in range(16)};m[15]=SP;return m


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work','output','probe'):ap.add_argument('--'+k,type=Path,required=True)
    args=ap.parse_args();w=args.work;w.mkdir()
    deploy=load(M/'PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json','e14c16ca7660a7f74e2dce038b1317cec7ff52f73849eaf5bd61d15586a096d4')
    tail=load(M/'PDP6-GCC-PHASE-G-TAIL-POLICY-20261209-V576.json','bf6b8dc7eb1617a49eb2d634541749d2667c1eb2bb632f355d4a81169f018aa2')
    static=load(M/'PDP6-GCC-PHASE-G-STATIC-APPLICABILITY-20261209-V577.json','16bb748cd6ef19b9126a5b7c817218ba2c88fdff0a9e8828bbfb74add1c62011')
    for base,files in ((args.prefix,deploy['installed_files']),(ROOT.parent/'pdp10-gcc',deploy['source_sha256'])):
        for n,h in files.items():require(sha(base/n)==h,'identity '+n)
    ref=deploy['reports']['index-v567'];index=load(ref['path'],ref['sha256'])
    O=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
    cpu=ROOT.parent/'pdp6'
    source=ROOT/'misc/compat/test-aap-price-sequence-v578.c';sources=[source,Path(__file__),ROOT/'misc/compat/test-aap-price-control-v1.c',ROOT/'misc/compat/test-aap-price-operands-v1.c',ROOT/'tools/derive-pdp6-ea-price-v1.py',ROOT/'tools/derive-pdp6-word-price-v1.py',ROOT/'tools/derive-pdp6-transfer-price-v1.py',ROOT/'tools/audit-gcc-pdp6-control-price-v210.py',ROOT/'tools/audit-gcc-pdp6-stack-price-v215.py',ROOT/'tools/test-gcc-pdp6-adjbp-v127.py',M/'PDP6-PRICE-BYTE-DOMAIN-MODEL-20261203-V1.tsv',cpu/'emu/apr.c',cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c']+list((cpu/'emu').glob('*.h'))+list((cpu/'tools').glob('*.h'))
    hashes={str(p.relative_to(ROOT.parent)):sha(p) for p in sources}
    # Freshly build the probe from the identified sources.
    exe=args.probe
    subprocess.run(['cc','-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections','-I'+str(cpu/'emu'),source,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c','-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    cases=[]
    def add(group,m,start,end,expected,path,banks=1,interleaved=0,meta=None):
        cases.append(dict(group=group,mem=m,start=start,end=end,expected=expected,path=path,banks=banks,interleaved=interleaved,meta=meta or {}))
    # Reprice exact previously unqualified DPB cases from retained vectors.
    for i in (11,12,13):
        r=tail['forms'][i];d=Path(tail['work'])/('form-%02d'%i);require(sha(d/'vectors.txt')==r['vectors_sha256'],'retained vectors')
        for line in (d/'vectors.txt').read_text().splitlines():
            q=line.split();ac=int(q[3]);y=int(q[6],8);m={int(q[j],8):int(q[j+1],8) for j in range(9,len(q),2)};bp=m[y];ix=(bp>>18)&15
            if not ix or m[ix]==1:continue
            m[ENTRY]=ins(0o137,ac,0,y);e=dict(m);n,t=step(e,ENTRY);add('DPB-retained',m,ENTRY,ENTRY+1,e,[(ENTRY,n,t)],meta={'form':r['form']})
    # Full 18-bit Y plus full-width X, both final core and fast AC
    # classes, each carry propagation length and independent held-out values.
    for ac in (1,4,14):
        ix=5 if ac!=5 else 6
        for y in (0,1,0o777777,0o177777,0o377777,0o525252,0o123456,*[(1<<n)-1 for n in range(1,19)]):
            for dest in (ac,3,0o1500,0o37777):
                if dest==ix:continue
                for high in (0,0o777777000000,0o525252000000,0o400000000000):
                    for p,s in ((0,6),(30,6),(0,9),(27,9),(0,36)):
                        m=regs();m[ac]=0o525252123456;m[ix]=high|((dest-y)&HALF);m[0o1200]=(p<<30)|(s<<24)|(ix<<18)|y
                        if dest>=16:m[dest]=0o123456701234
                        m[ENTRY]=ins(0o137,ac,0,0o1200);e=dict(m);n,t=step(e,ENTRY);add('DPB-carry',m,ENTRY,ENTRY+1,e,[(ENTRY,n,t)],meta={'carry':EA['transfer'].carry_extra(y,m[ix])})
    for start in (ENTRY,ENTRY+1,0o41000,0o41001):
        for y in (0o1200,0o1201,0o40000,0o40001,0o77776,0o77777):
            for inter in (0,1):
                for op in (0o331,0o335):
                    for ac in (1,14):
                        for b in VALUES:
                            m=regs();m[start]=ins(op,ac,0,y);m[y]=b;e=dict(m);e[ac]=b;n=start+1+int(bool(b&SIGN) if op==0o331 else not bool(b&SIGN));t=skip_ticks(start,y,ac,inter)
                            add('SKIP-bank',m,start,start+1,e,[(start,n,t)],2,inter,{'target':n,'same_bank':bank(start,inter)==bank(y,inter)})
    # Current source-bound static templates, instantiated and linked by
    # the installed DAS/DLINK. The source contracts were checked in V577.
    templates=[r for r in index['static_paths'] if r.get('v531_static_cost_contract',{}).get('has_local_loop')]
    require(len(templates)==4,'loop extent');images={}
    def image(r,operand):
        key=(r['current_id'],operand)
        if key in images:return images[key]
        d=w/('template-%03d'%len(images));d.mkdir();src=d/'template.s'
        seq=r['current_static_contract']['template'].replace('\\;','\n').replace('%0','3').replace('%1',operand).replace('%2','10').splitlines()
        src.write_text('.text\n.global __start\n.global seq_end\n__start:\n'+'\n'.join(' '+l for l in seq)+'\nseq_end:\n jrst 4,0\n')
        with (d/'link.log').open('wb') as log:
            subprocess.run([args.prefix/'bin/das','-c','-o',d/'template.dobj',src],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=15)
            subprocess.run([args.prefix/'bin/dlink','--integer-abi=71','-b','1000','-o',d/'template.dxr','-M',d/'template.map',d/'template.dobj'],stdout=log,stderr=subprocess.STDOUT,check=True,timeout=15)
        mp={n:int(v,8) for n,v in (l.split() for l in (d/'template.map').read_text().splitlines())};words=O['words'](d/'template.dxr');n=words[1]>>18;require(mp['__start']==ENTRY and mp['seq_end']==ENTRY+len(seq),'template length');m={ENTRY+i:v for i,v in enumerate(words[3:3+n])};images[key]=(m,mp['seq_end']);return images[key]
    for r in templates:
        name=r['current_id'];alt=r['current_alternative'];dynamic='dynamic' in name
        for size in (1,2,6,7,9,16,18,35,36):
            for pos in sorted({0,(36-size)//2,36-size}):
                for n in ((-19,-5,-2,-1,0,1,2,5,19,37) if dynamic else (-1,)):
                    bp=(pos<<30)|(size<<24)|0o24000
                    for mode in ('reg','stack') if alt==0 and dynamic or alt==1 and not dynamic else ('literal',) if dynamic and alt==1 else ('tied',):
                        operand='0%o'%bp if mode=='literal' else '(17)' if mode=='stack' else '4'
                        m,end=image(r,operand);m=dict(m);m.update(regs());m[3]=bp if mode=='tied' else 0o1234567;m[4]=bp;m[8]=n&WORD;m[SP&HALF]=bp
                        for a in range((SP&HALF)+1,(SP&HALF)+5):m[a]=0o123456701234
                        e=dict(m);path=[];pc=ENTRY
                        try:
                            while ENTRY<=pc<end and len(path)<2000:
                                nextpc,t=step(e,pc);path.append((pc,nextpc,t));pc=nextpc
                            want=OLD['previous'](bp,n) if n<0 else OLD['forward'](bp,n)
                            require(pc==end and e[3]==want and e[0]==m[0] and e[15]==m[15] and e[8]==m[8],'independent template oracle '+name)
                        except Exception as exc:
                            # Still execute the emitted sequence, compare
                            # independent pointer result and preservation.
                            e=dict(m);e[3]=OLD['previous'](bp,n) if n<0 else OLD['forward'](bp,n);path=[]
                            meta={'oracle_error':str(exc)}
                        else:meta={}
                        meta.update(form=name,mode=mode,size=size,position=pos,count=n)
                        add('ADJBP',m,ENTRY,end,e,path,meta=meta)
    print('CASES',dict(collections.Counter(c['group'] for c in cases)),'templates',len(images),flush=True)
    # Run groups separately; an individual semantic or timing mismatch
    # never prevents the other families from being processed.
    stats={};failures=[];details=[]
    for group in sorted({c['group'] for c in cases}):
        d=w/group;d.mkdir();ids=[i for i,c in enumerate(cases) if c['group']==group]
        with (d/'vectors.txt').open('x') as out:
            for i in ids:
                c=cases[i];m=c['mem'];out.write('%d %d %d %o %o %d %d '%(i,c['banks'],c['interleaved'],c['start'],c['end'],2001,len(m))+' '.join('%o %012o'%(a,v) for a,v in m.items())+'\n')
        with (d/'vectors.txt').open('rb') as inp,(d/'samples.txt').open('wb') as out,(d/'probe.log').open('wb') as err:
            proc=subprocess.run([exe],stdin=inp,stdout=out,stderr=err,timeout=240)
        paths=collections.defaultdict(list);result={};done={}
        with (d/'samples.txt').open() as inp:
            for line in inp:
                q=line.split();i=int(q[1]);
                if q[0]=='I':paths[i].append((int(q[3],8),int(q[4],8),int(q[5])))
                elif q[0]=='R':result[i]=(int(q[2],8),int(q[3]),list(map(lambda v:int(v,8),q[4:])))
                elif q[0]=='DONE':done[i]=int(q[2])
        count=collections.Counter();deltas=collections.Counter();worst=[]
        for i in ids:
            c=cases[i];got=paths[i];r=result.get(i);pred=c['path'];count['cases']+=1;count['intervals']+=len(got)
            if not r or done.get(i)!=1:
                failures.append(dict(key=i,group=group,meta=c['meta'],error='missing/unfinished execution'));count['semantic_fail']+=1;continue
            actual=dict(zip(c['mem'],r[2]));target=c['meta'].get('target',c['end']);e=c['expected'];watch=set(c['mem']) if pred else (set(range(16))|{a for a in c['mem'] if a<=SP&HALF or a>=ENTRY and a<c['end']})
            bad=[(a,e[a],actual.get(a)) for a in watch if actual.get(a)!=e[a]]
            if bad or r[0]!=target:
                count['semantic_fail']+=1;failures.append(dict(key=i,group=group,meta=c['meta'],error='result',cells=bad[:8],pc=r[0],expected_pc=target))
            else:count['semantic_pass']+=1
            if not pred:count['oracle_gap']+=1;failures.append(dict(key=i,group=group,meta=c['meta'],error='path oracle unavailable'));continue
            if len(pred)!=len(got) or any(p[:2]!=g[:2] for p,g in zip(pred,got)):
                count['path_fail']+=1;failures.append(dict(key=i,group=group,meta=c['meta'],error='path mismatch',predicted=len(pred),actual=len(got)));continue
            count['path_pass']+=1
            diff=0
            for p,g in zip(pred,got):
                delta=g[2]-p[2];deltas[delta]+=1;diff+=delta
                if delta and len(worst)<20:worst.append(dict(key=i,pc=p[0],opcode='%03o'%(c['mem'][p[0]]>>27),predicted=p[2],observed=g[2]))
            count['timing_exact']+=diff==0 and all(p[2]==g[2] for p,g in zip(pred,got));count['timing_different']+=any(p[2]!=g[2] for p,g in zip(pred,got))
            details.append(dict(key=i,group=group,meta=c['meta'],intervals=len(got),predicted=sum(p[2] for p in pred),observed=sum(g[2] for g in got),difference=diff))
        stats[group]=dict(counts=dict(count),interval_deltas=dict(deltas),examples=worst,returncode=proc.returncode,vectors_sha256=sha(d/'vectors.txt'),samples_sha256=sha(d/'samples.txt'),probe_log_sha256=sha(d/'probe.log'))
        print(group,dict(count),'deltas',deltas.most_common(8),flush=True)
    for n,h in hashes.items():require(sha(ROOT.parent/n)==h,'source drift '+n)
    report=dict(schema='gcc-pdp6-timing-tail-v578',compiler_sha256=deploy['compiler_sha256'],source_commit=deploy['source_commit'],work=str(w),source_sha256=hashes,probe_sha256=sha(exe),groups=stats,failures=failures,details=details,scope='Actual AAP consecutive IT0 timings; isolated model sum compared, not assumed exact. Independent result and PC oracles. No compiler modification.',source_complete=False,full_phase_g_complete=False,release_ready=False)
    with args.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('FAILURES',len(failures),failures[:3],flush=True)

if __name__=='__main__':main()
