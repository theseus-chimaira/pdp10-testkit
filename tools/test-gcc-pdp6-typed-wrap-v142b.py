#!/usr/bin/env python3
"""Exercise actual typed compiler output with synthetic local pointer words.

The assembly caller supplies raw canonical slots and counts without
accessing the pointed-to storage. Independent Python divmod arithmetic
checks P/S, preserved I/X and modulo-18-bit Y. These are lowering-level
controls, not defined C arithmetic outside an object. Existing C
fixtures separately cover ordinary object accesses.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
REG=ROOT/'tests/semantic/regression'
PROBE=REG/'gcc-pdp6-typed-wrap-v142b.c'
SUPPORT=[ROOT/'support'/n for n in ('crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]
FIXTURES=[REG/n for n in ('pdp10-byte-pointer-torture-v1.c',
    'gcc-packed-logical-adjbp-signed-v128.c','gcc-packed-logical-adjbp-exact32-v128.c',
    'gcc-packed-pointer-continuous-v60c.c','gcc-packed-pointer-words-v60c.c',
    'gcc-same-base-pointer-units-v60x.c')]
MASK=(1<<36)-1
Y=(1<<18)-1


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def word(width,slot,address,ix):
    return ((36-(slot+1)*width)<<30)|(width<<24)|(ix<<18)|(address&Y)


def case(name,width,slot,address,ix,n,scale=1,mismatch=False):
    q,r=divmod(slot+n*scale,36//width)
    return dict(function=name,input=word(width,slot,address,ix),count=n,
                expected=word(width,r,address+q,ix),mismatch=mismatch,
                width=width,slot=slot,address=address,ix=ix,scale=scale)


def cases(old):
    if old:
        return [case('dyn6',6,1,0,0,-1,mismatch=True),
                case('dyn9',9,1,0,0,-1,mismatch=True),
                case('word9',9,0,Y,0,4,mismatch=True),
                case('pos6',6,5,Y,0,1,mismatch=True),
                case('neg7',7,1,0,0,-1,mismatch=True)]
    result=[]
    # All canonical slot positions at both address boundaries and one
    # ordinary interior location; preserve all six non-address LH bits.
    for w in (6,7,8,9,16,18):
        slots=36//w
        for s,a,ix,n in itertools.product(range(slots),(0,1,100,Y-1,Y),(0,1,0o77),
                (-slots-1,-slots,-1,0,1,slots,slots+1,-(1<<35),(1<<35)-1)):
            result.append(case('dyn%d'%w,w,s,a,ix,n))
        for s,a,ix in itertools.product(range(slots),(0,100,Y),(0,0o77)):
            for k,n in (('pos',1),('neg',-1),('word',slots),('largepos',slots*131071),
                        ('largeneg',-slots*131072),('largewrap',slots*262143)):
                result.append(case(k+str(w),w,s,a,ix,n))
    # Logical exact16 and exact32 pointers use S=1, with element counts
    # scaled by the logical width modulo a signed target word.
    for t in (16,32):
        for s,a,ix,n in itertools.product((0,1,15,16,31,35),(0,100,Y),(0,0o77),(-3,-1,0,1,3,-(1<<28),(1<<28))):
            result.append(case('dyn%d'%t,1,s,a,ix,n,t))
        for s,a,ix in itertools.product((0,1,15,16,31,35),(0,100,Y),(0,0o77)):
            for k,n in (('pos',1),('neg',-1),('word',2 if t==16 else 1),
                        ('largepos',(2 if t==16 else 1)*131071),
                        ('largeneg',-(2 if t==16 else 1)*131072),
                        ('largewrap',(2 if t==16 else 1)*262143)):
                result.append(case(k+str(t),1,s,a,ix,n,t))
    return result


def assembly(rows):
    lines=['.text','.global main','.global fail_id','main:']
    for i,c in enumerate(rows,1):
        lines += [' movei 1,%o'%i,' movem 1,fail_id',
                  ' move 1,[.long 0%012o]'%c['input'],
                  ' move 2,[.long 0%012o]'%(c['count']&MASK),
                  ' pushj 17,'+c['function'],
                  ' %s 1,[.long 0%012o]'%('camn' if c['mismatch'] else 'came',c['expected']),
                  ' jrst fail_v142']
    lines += [' setzm fail_id',' setz 1,',' popj 17,','fail_v142:',
              ' movei 1,1',' popj 17,','.bss','fail_id:','.block 1']
    return '\n'.join(lines)+'\n'


def compile_source(prefix,source,asm,arch,bits,opt,d,log):
    abi='-mlong-long-%dbit'%bits
    subprocess.run([prefix/'bin/pdp10-dec-none-gcc','-march='+arch,abi,'-'+opt,
        '-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-I'+str(ROOT/'support/include'),
        '-S',source,'-o',asm],cwd=d,env=dict(os.environ,PDP10_PREFIX=str(prefix)),
        stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)


def guest(prefix,d,arch,bits,emu,inputs,log,startup=None,expected=(0,0)):
    subprocess.run([prefix/'bin/p10run','--machine','pdp6','--emulator',emu,'--gcc-extra',
        '-mlong-long-%dbit'%bits,'--gcc-extra','-march='+arch,'--mode','deposit','--exec-mode','step',
        '--step-limit','10000000','--timeout','45','--workdir',d/emu,'--name','typed-wrap-v142',
        '--expect','__test_exit=%o'%expected[0],'--expect','fail_id=%o'%expected[1],SUPPORT[0] if startup is None else startup,*inputs,*SUPPORT[1:]],
        env=dict(os.environ,PDP10_PREFIX=str(prefix)),stdout=log,stderr=subprocess.STDOUT,check=True,timeout=65)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix','prefix','work'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--quick',action='store_true',help='one new and one negative compiler cell')
    a=p.parse_args();old,new,work=(v.resolve() for v in (a.old_prefix,a.prefix,a.work))
    work.mkdir(parents=True,exist_ok=False)
    cc1=lambda p:p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    prior=json.loads((ROOT/'manifests/PDP6-GCC-MD-INVENTORY-20261205-V141A.json').read_text())
    if sha(cc1(old))!=prior['cc1_sha256'] or sha(cc1(new))==sha(cc1(old)):
        raise ValueError('wrong compiler pair')
    # Divide the synthetic domain into compact images to remain below
    # physical emulator memory limits. Each shard is executed separately.
    shards={}
    for mode in ('old','new'):
        rows=cases(mode=='old')
        shards[mode]=[]
        for i in range(0,len(rows),960):
            part=rows[i:i+960];path=work/('%s-%d.s'%(mode,i//960));path.write_text(assembly(part),encoding='ascii')
            shards[mode].append((path,part))
    def run(task):
        mode,arch,bits,opt=task;prefix=old if mode=='old' else new
        name='%s-%s-%d-%s'%(mode,arch,bits,opt);d=work/name;d.mkdir();asm=d/'probe.s'
        result=dict(name=name,mode=mode,arch=arch,bits=bits,opt=opt,status='FAIL',checks=[])
        with (d/'run.log').open('w') as log:
            try:
                compile_source(prefix,PROBE,asm,arch,bits,opt,d,log)
                result['assembly_sha256']=sha(asm)
                for i,(caller,rows) in enumerate(shards[mode]):
                    run_dir=d/('shard-%d'%i);run_dir.mkdir()
                    for emu in ('aap','simh'):
                        guest(prefix,run_dir,arch,bits,emu,[asm,caller],log)
                        result['checks'].append(dict(shard=i,emulator=emu,cases=len(rows)))
                result['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as e:result['error']=str(e)
        print(name,result['status'],len(result['checks']),flush=True);return result
    tasks=[('old','pdp6',71,'O2')]
    tasks+= [('new','pdp6',71,'O2')] if a.quick else list(itertools.product(('new',),('base','pdp6'),(71,72),('O0','O2','Os')))
    with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(run,tasks))
    def c_replay(task):
        src,arch,bits,opt=task;name='%s-%s-%d-%s'%(src.stem,arch,bits,opt)
        d=work/name;d.mkdir();asm=d/'test.s';before=d/'before.s'
        result=dict(name=name,fixture=src.name,arch=arch,bits=bits,opt=opt,status='FAIL',checks=[])
        with (d/'run.log').open('w') as log:
            try:
                compile_source(old,src,before,arch,bits,opt,d,log)
                compile_source(new,src,asm,arch,bits,opt,d,log)
                result.update(before_sha256=sha(before),after_sha256=sha(asm),identical=sha(before)==sha(asm))
                for emu in ('aap','simh'):
                    guest(new,d,arch,bits,emu,[asm],log);result['checks'].append(emu)
                result['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as e:result['error']=str(e)
        print(name,result['status'],flush=True);return result
    c_results=[]
    if not a.quick and all(r['status']=='PASS' for r in results):
        with ThreadPoolExecutor(max_workers=4) as pool:
            c_results=list(pool.map(c_replay,itertools.product(FIXTURES,('base','pdp6'),(71,72),('O0','O2','Os'))))
    evidence=dict(schema='gcc-pdp6-typed-wrap-v142b',quick=a.quick,old_cc1_sha256=sha(cc1(old)),cc1_sha256=sha(cc1(new)),
        tool_sha256=sha(Path(__file__)),probe_sha256=sha(PROBE),fixture_sha256={f.name:sha(f) for f in FIXTURES},
        support_sha256={f.name:sha(f) for f in SUPPORT},
        tools_sha256={n:sha(new/'bin'/n) for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','p10run','dlink','pdp6','pdp6-aap','pdp6-aap-batch-v1')},
        shards={m:[dict(sha256=sha(p),cases=r) for p,r in v] for m,v in shards.items()},
        results=results,c_results=c_results)
    with (work/'results-v142b.json').open('x',encoding='ascii') as f:json.dump(evidence,f,indent=2,sort_keys=True);f.write('\n')
    print('synthetic %d/%d cells; %d guest case checks; C %d/%d cells; %d guest checks'%(sum(r['status']=='PASS' for r in results),len(results),sum(c['cases'] for r in results for c in r['checks']),sum(r['status']=='PASS' for r in c_results),len(c_results),sum(len(r['checks']) for r in c_results)))
    return 0 if all(r['status']=='PASS' for r in results+c_results) else 1


if __name__=='__main__':raise SystemExit(main())
