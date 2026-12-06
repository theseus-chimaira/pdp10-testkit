#!/usr/bin/env python3
"""Bind emitted multiply/divide forms to existing operand timing models.

Python arbitrary-precision arithmetic independently supplies result words.
The C Booth and non-restoring division timing models are retained, not
calibrated from these measurements. Only ordinary successful operations
are included; exceptional division and overflow paths require policy.
"""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import random
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-BYTE-PRICE-FINAL-20261206-V212A.json'
OLD=M/'PDP6-GCC-EMITTED-PRICE-FINAL-20261206-V208.json'
LEDGER=M/'PDP6-GCC-EMITTED-PRICE-20261206-V208.json.gz'
SOURCE=ROOT/'misc/compat/test-aap-price-muldiv-v213.c'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-address-price-v209.py'))
sha,require=V['sha'],V['require']
WORD,HALF=V['WORD'],V['HALF']
SIGN=1<<35
EA=ROOT/'tools/derive-pdp6-ea-price-v1.py'
FIXED=M/'PDP6-PRICE-MULDIV-MODEL-20261203-V1.tsv'


# Concurrent native-only Makefile addition. Prove the exact prior file
# by removing the new independent target and its help line.
MAKE='das/Makefile'
MAKE_NEW='44f136418f95b7171e0a2c7dd91c4902343434d2d270fcb3b93b9188749b9a2a'

def source_check(root,prior):
    for n,h in prior['source_sha256'].items():
        require(sha(root/n)==(MAKE_NEW if n==MAKE else h),'source drift '+n)
    make=(root/MAKE).read_text()
    start=make.index('# Standalone resident overlay loader.')
    end=make.index('${NATIVE_BUILD_DIR}/das-driver-v1.s:',start)
    recovered=make[:start]+make[end:]
    help_line='\t@echo "  make native-overlay-loader-v1    build the standalone resident loader object"\n'
    require(recovered.count(help_line)==1,'native loader help')
    recovered=recovered.replace(help_line,'')
    require(hashlib.sha256(recovered.encode('ascii')).hexdigest()==prior['source_sha256'][MAKE],'native-only Makefile delta')
    return dict(path=MAKE,old_sha256=prior['source_sha256'][MAKE],new_sha256=MAKE_NEW,classification='standalone native overlay loader target and help only')


def signed(w):
    return w-(1<<36) if w&SIGN else w


def pair(n):
    h=(n//SIGN)&WORD
    return h,(n&(SIGN-1))|(h&SIGN)


def operands(op):
    rng=random.Random(0x166213)
    vals=(0,1,-1,2,-2,3,-3,17,-17,HALF,-HALF,SIGN-1,1-SIGN,
          0o252525252525,-0o252525252525,0o123456701234,-0o123456701234)
    immediate=op&3==1
    bs=(0,1,2,3,7,17,HALF,0o252525,0o125252) if immediate else vals
    for a in vals:
        for b in bs:yield a,b
    for k in range(160):
        a=rng.randrange(1-SIGN,SIGN)
        b=rng.randrange(0,HALF+1) if immediate else rng.randrange(1-SIGN,SIGN)
        if op==0o221:a=rng.randrange(-131072,131073);b=rng.randrange(0,131072)
        yield a,b


def cases(forms,fixed,ea_model):
    key=0
    for code,ac,ind,x,loc,alias,rel in forms:
        op=int(code,8); low=(ac+1)&15; imm=op&3==1
        require(not ind and alias=='none' and op in (0o221,0o224,0o225,0o230,0o234,0o235),'shape')
        free=[r for r in range(16) if r not in (ac,low,x)]
        targets=[None] if imm else [0o1200] if loc=='core' else [free[0],low] if loc=='ac' else [free[0],low,0o1200]+([ac,x] if x else [])
        for addr in sorted(set(targets),key=lambda a:-1 if a is None else a):
            # Include successful full-width DIV with positive/negative
            # quotient and nonzero remainder, independently synthesized.
            for k,(a,b) in enumerate(operands(op)):
                if op>=0o230 and not b:continue
                if op==0o221 and not -SIGN<=a*b<SIGN:continue
                if op<0o230:
                    h=a&WORD;l=0o123456701234
                    if addr==ac:b=a
                    if addr==low:l=b&WORD
                    q,r=pair(a*b) if op>=0o224 else (a*b&WORD,l)
                elif op==0o230:
                    h=a&WORD;l=0o123456701234
                    if addr==low:l=b&WORD
                    q=abs(a)//abs(b)*(-1 if (a<0)!=(b<0) else 1);r=a-q*b
                    q&=WORD;r&=WORD
                else:
                    # a is desired quotient; choose remainder with the
                    # sign of the independently constructed dividend.
                    q=a;mag=abs(b);r=(k%mag)*(-1 if (a<0)!=(b<0) else 1) if a else 0
                    h,l=pair(q*b+r)
                    if addr==low and l!=b&WORD:
                        # Preserve the physical alias by using the exact
                        # canonical dividend b (quotient 1, remainder 0).
                        h,l=pair(b);q=1;r=0
                    q&=WORD;r&=WORD
                b&=WORD
                ea=b if imm else addr
                index=(0,1,WORD,0o123456543210)[k%4] if x else 0
                if x and x==ea:index=b
                if x and x==ac:index=h
                if x and x==low:index=l
                y=(ea-index)&HALF
                cls='immediate' if imm else 'ac' if ea<16 else 'core'
                _,t,mem=ea_model['address_ticks']([(y,index if x else None,False)])
                delta=t-3150
                if cls=='core':
                    # Operand fetch follows the AC read (and pair read
                    # for DIV), so preserve the initial core wait.
                    pre=960 if op>=0o234 else 480
                    delta=max(t+pre+50,mem.ready)-max(3150+pre+50,mem.ready)
                base=fixed[op,cls]+delta
                yield (key,op,ac,x,y,ea,base,h,l,b,index,q,r)
                key+=1


def check(rows,expected):
    remaining=dict(expected)
    for r in rows:
        k=int(r['parameter']);want=remaining.pop(k,None)
        got=(int(r['opcode_octal'],8),int(r['ticks']))
        require(r['form']=='muldiv-v213' and r['control_transfer']=='0' and want==got,
                'case %d: expected %r got %r'%(k,want,got))
    require(not remaining,'missing samples: %d'%len(remaining))


def booth(a,b,carry):
    p=0;prev=0;t=0
    for i in range(36):
        bit=(b>>i)&1
        if bit and not prev:t+=365+carry(~p&WORD,a);p=(p-a)&WORD
        elif prev and not bit:t+=165+carry(p,a);p=(p+a)&WORD
        prev=bit;p=(p>>1)|(p&SIGN)
    return t


def division(h,l,b,double,carry):
    ar,mq=h,l;negative=bool(ar&SIGN);bn=bool(b&SIGN);t=0
    def negate(a):
        nonlocal t
        x=~a&WORD;n=0
        while x&1:n+=1;x>>=1
        t+=100+max(65,50+20*n)
        return -a&WORD
    def step(a,sub):
        nonlocal t
        t+=(365 if sub else 165)+carry(~a&WORD if sub else a,b)
        return (a-b if sub else a+b)&WORD
    if negative:
        if double:
            mq=negate(mq)
            ar=~ar&WORD if mq&(SIGN-1) else negate(ar)
        else:ar=negate(ar)
    if not double:mq,ar=ar,0
    mq=((mq<<1)&WORD)|int(not ar&SIGN)
    ar=step(ar,not bn)
    require(ar&SIGN,'divide check outside success fixture')
    for i in range(36):
        old=ar;ar=((ar<<1)&WORD)|(mq>>35);mq=((mq<<1)&WORD)|int(not old&SIGN)
        if i!=35:ar=step(ar,bool(mq&1)!=bn)
    ar=(ar>>1)|(0 if mq&1 else SIGN)
    if ar&SIGN:ar=step(ar,bn)
    if negative:ar=negate(ar)
    if negative!=bn:mq=negate(mq)
    return mq,ar,t+((450 if double else 50) if negative else 0)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    args=p.parse_args();root=ROOT.parent
    prior,old=(json.loads(p.read_text()) for p in (PARENT,OLD))
    require(prior['parent_sha256']==sha(M/'PDP6-GCC-SHIFT-PRICE-FINAL-20261206-V211.json'),'v212a lineage')
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'v212a evidence drift '+n)
    require(sha(LEDGER)==old['manifests'][LEDGER.name],'ledger hash')
    raw=gzip.decompress(LEDGER.read_bytes());require(hashlib.sha256(raw).hexdigest()==old['emitted_uncompressed_sha256'],'ledger contents')
    emitted=json.loads(raw);del raw
    make_delta=source_check(root,prior)
    for n,h in prior['tools_sha256'].items():require(sha(args.prefix/'bin'/n)==h,'tool drift '+n)
    lib=args.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    require(sha(lib/'cc1')==emitted['cc1_sha256'],'cc1 drift')
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive drift '+n)
    for n,h in old['timing_manifest_sha256'].items():require(sha(M/n)==h,'timing drift '+n)
    forms=[r['form'] for r in emitted['forms'] if r['family']=='multiply-divide' and r['status']=='context-family']
    require(len(forms)==45 and len({tuple(f) for f in forms})==45,'muldiv inventory')
    cpu=root/'pdp6';cc=Path(shutil.which('cc')).resolve()
    inputs=[SOURCE,Path(__file__),ROOT/'tools/audit-gcc-pdp6-address-price-v209.py',
            ROOT/'misc/compat/test-aap-price-operands-v1.c',ROOT/'misc/compat/test-aap-price-control-v1.c',
            ROOT/'misc/compat/test-aap-price-muldiv-v1.c',ROOT/'misc/compat/test-aap-price-divide-v2.c',
            ROOT/'misc/compat/pdp6-divide-price-v1.h',ROOT/'misc/compat/test-aap-price-muldiv-v1.sh',
            ROOT/'misc/compat/test-aap-price-divide-v2.sh',EA,ROOT/'tools/derive-pdp6-transfer-price-v1.py',
            cpu/'emu/apr.c',cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c']
    inputs+=sorted((cpu/'emu').glob('*.h'))+sorted((cpu/'tools').glob('*.h'))
    sources={str(n.resolve().relative_to(root)):sha(n) for n in inputs}
    ea_model=runpy.run_path(str(EA));carry=ea_model['transfer'].carry_extra
    with FIXED.open() as f:
        fixed={(int(r['opcode_octal'],8),r['operand']):int(r['base_ticks']) for r in csv.DictReader(f,delimiter='\t') if r['address_form']=='0'}
    args.work.mkdir();exe,vectors,data,log=[args.work/n for n in ('probe-v213','vectors-v213.txt','samples-v213.tsv','probe-v213.log')]
    expected={}
    with vectors.open('x',encoding='ascii') as out:
        for v in cases(forms,fixed,ea_model):
            key,op,ac,x,y,ea,base,h,l,b,index,q,r=v
            if op>=0o230:
                oq,orr,t=division(h,l,b,op>=0o234,carry)
                require((oq,orr)==(q,r),'division independent result %d'%key)
            else:t=booth(h,b,carry)
            expected[key]=(op,base+t)
            out.write('%d %03o %d %d %06o %06o %d %012o %012o %012o %012o %012o %012o\n'%v)
    subprocess.run([cc,'-std=c99','-D_DEFAULT_SOURCE','-O2','-ffunction-sections','-fdata-sections',
                    '-I'+str(cpu/'emu'),SOURCE,cpu/'emu/mem.c',cpu/'emu/threading.c',cpu/'tools/pdp6common.c',
                    '-Wl,--gc-sections','-lpthread','-lm','-o',exe],check=True)
    with vectors.open('rb') as src,data.open('xb') as out,log.open('xb') as err:
        subprocess.run([exe],stdin=src,stdout=out,stderr=err,check=True,timeout=240)
    with data.open() as f:rows=list(csv.DictReader(f,delimiter='\t'))
    check(rows,expected)
    bad=dict(rows[0]);bad['ticks']=str(int(bad['ticks'])+1)
    controls=[('missing',rows[:-1]),('duplicate',rows+[rows[0]]),('wrong-tick',[bad]+rows[1:])]
    for name,corrupted in controls:
        try:check(corrupted,expected)
        except ValueError:pass
        else:raise ValueError('negative control accepted: '+name)
    for n in ('test-aap-price-muldiv-v1.sh','test-aap-price-divide-v2.sh'):
        subprocess.run(['sh',ROOT/'misc/compat'/n],check=True,timeout=120)
    for n,h in sources.items():require(sha(root/n)==h,'probe source drift '+n)
    source_check(root,prior)
    report=dict(schema='gcc-pdp6-muldiv-price-v213',parent_sha256=sha(PARENT),ledger_sha256=sha(LEDGER),
                cc1_sha256=emitted['cc1_sha256'],source_sha256=sources,host_cc_sha256=sha(cc),probe_sha256=sha(exe),
                vectors_sha256=sha(vectors),samples_sha256=sha(data),log_sha256=sha(log),forms=forms,
                samples=len(rows),makefile_delta=make_delta,historical_muldiv_samples=sum(1 for _ in (M/'PDP6-PRICE-MULDIV-20261203-V1.tsv').open())-1,
                historical_wide_divide_samples=5376,negative_controls=[n for n,_ in controls],
                scope='executive, core code, one 16K core bank, fast ACs; successful ordinary multiply/divide, canonical signed pairs, direct and emitted indexed MUL; no interrupts',
                source_complete=False,deployment_ready=False)
    with args.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'intervals;',len(forms),'forms')


if __name__=='__main__':main()
