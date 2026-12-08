#!/usr/bin/env python3
"""Check repaired native71 division ABI and valid scalar count contexts."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import random
import re
import runpy
import subprocess
import threading

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT/'workdir/phase-g-coverage-v300'
WORD=(1<<36)-1
SIGN=1<<35
CC_HASH='61203e355aae2fe34b1d137d675de0dc5370b1d20ac2b24f9f9d448330ba1c3d'
LOCK=threading.Lock()


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def pair(n,bits):
    n&=(1<<bits)-1
    if bits==72:return n>>36,n&WORD
    hi,lo=divmod(n,1<<35)
    return hi,lo|(hi&SIGN)


def div_vectors(bits):
    mask=(1<<bits)-1;sign=1<<(bits-1)
    rng=random.Random(30200+bits)
    vals=(0,1,2,3,7,(1<<35)-1,1<<35,(1<<35)+1,
          sign-1,sign,sign+1,mask-1,mask)
    pairs=[(x,y) for x in vals for y in vals if y]
    pairs.extend((rng.randrange(mask+1),rng.randrange(1,mask+1)) for _ in range(64))
    out={n:[] for n in ('__udivdi3','__umoddi3','__divdi3','__moddi3')}
    for x,y in pairs:
        args=pair(x,bits)+pair(y,bits)
        q,r=divmod(x,y)
        out['__udivdi3'].append((args,pair(q,bits)))
        out['__umoddi3'].append((args,pair(r,bits)))
        # Retain coverage of direct unsigned inputs with clear sign-copy,
        # although ordinary compiled C uses canonical physical pairs.
        if bits==71 and (args[1]&SIGN or args[3]&SIGN):
            clear=(args[0],args[1]&~SIGN,args[2],args[3]&~SIGN)
            out['__udivdi3'].append((clear,pair(q,bits)))
            out['__umoddi3'].append((clear,pair(r,bits)))
        a=x-(mask+1) if x&sign else x
        b=y-(mask+1) if y&sign else y
        if b and not(a==-sign and b==-1):
            q=abs(a)//abs(b)
            if (a<0)!=(b<0):q=-q
            out['__divdi3'].append((args,pair(q,bits)))
            out['__moddi3'].append((args,pair(a-q*b,bits)))
    return out


def count_harness(c,seq):
    """Use only the defined count domain and check every physical AC."""
    code=c['code'];ops=c['ops'];right=code in (233,234,247,248)
    rotate=code in (245,246,247,248)
    data=(0,1,WORD,SIGN,SIGN-1,0o525252525252,0o123456701234)
    countkind,countval=ops['2']
    offset=ops['3'][1] if '3' in ops else 0
    dest=ops['0'][1];src=ops['1'][1]
    require(dest==src,'tied data register')
    values=[(x,n) for x in data for n in (0,1,7,17,18,34,35)]
    if countkind=='const':values=[(x,abs(countval)) for x in data]
    out=['.text','.globl main','main:',' movem 17,saved_sp'];n=0
    for value,count in values:
        n+=1;regs=[(0o123456701234+j*0o10203)&WORD for j in range(15)];regs[src]=value
        mem={}
        raw=(-count if right else count)-offset
        if countkind=='reg':
            require(countval!=src,'count/data overlap');regs[countval]=raw&WORD
        elif countkind=='mem':mem[countval]=raw&WORD
        else:require(countval==raw,'immediate count')
        want=regs[:]
        if rotate:
            shift=(-count if right else count)%36
            result=((value<<shift)|(value>>(36-shift)))&WORD if shift else value
        elif right:result=((value-(1<<36) if value&SIGN else value)>>count)&WORD
        else:result=(value<<count)&WORD
        want[dest]=result
        out+=[' movei 0,%o'%n,' movem 0,fail_id']
        for addr,v in mem.items():out+=[' move 0,[0%o]'%v,' movem 0,0%o'%addr]
        out+=[' move %o,[0%o]'%(i,v) for i,v in enumerate(regs)]
        out+=[seq]
        for i,v in enumerate(want):out+=[' came %o,[0%o]'%(i,v),' jrst failed']
        out+=[' came 17,saved_sp',' jrst failed']
        for addr,v in mem.items():out+=[' move 0,0%o'%addr,' came 0,[0%o]'%v,' jrst failed']
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' movei 1,1',' popj 17,',
          '.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(out)+'\n',n


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';require(sha(cc)==CC_HASH,'compiler')
    prior=OLD/'results-v300.jsonl';old_hash=sha(prior);records=list(map(json.loads,prior.read_text().splitlines()))
    V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
    R=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-abi-v30.py'))
    S=runpy.run_path(str(OLD/'scalar-r2-v300.py'))
    O,C,L,guest=V['O'],V['C'],V['L'],V['guest']
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    tasks=[];arcs={}
    for bits in (71,72):
        for arch in ('base','pdp6'):
            key=('pdp6/' if arch=='pdp6' else '')+('raw72/' if bits==72 else '')+'libgcc.a'
            path=cc.parent/key;arcs[key]=O['archive'](path)
            for sym,rows in div_vectors(bits).items():
                for j in range(0,len(rows),64):
                    name='%s-%d-%s-%03d'%(arch,bits,sym,j)
                    tasks.append((name,bits,key,sym,R['assembly'](sym,rows[j:j+64]),len(rows[j:j+64])))
    # Reconstruct the original failed scalar count patterns with legal
    # immediate values. No source/compiler repair is needed for UB cases.
    codes={232,233,234,245,246,247,248}
    originals=[r for r in records if r['phase']=='direct-scalar' and r['status']=='FAIL' and r['row']['code'] in codes]
    require(len(originals)==19,'shift/rotate extent')
    rows=[]
    for r in originals:
        c=json.loads(json.dumps(r['row']))
        if c['ops']['2'][0]=='const':
            c['ops']['2'][1]=-7 if c['code'] in (233,247) else 7
        rows.append(c)
    for bits in (71,72):
        d=a.work/('count-printer-%d'%bits);d.mkdir()
        (d/'seed.c').write_text('unsigned f(unsigned x){return x<<3;}\n')
        s=S['probe'](rows).replace('-mlong-long-71bit','-mlong-long-%dbit'%bits)
        (d/'probe.gdb').write_text(s)
        with (d/'gdb.log').open('xb') as f:
            p=subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=240)
        log=(d/'gdb.log').read_text();marks=[list(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
        require(p.returncode==0 and 'DONE' in log and 'ERROR ' not in log and len(marks)==len(rows),'count printer '+str(bits))
        for i,code,alt,length in marks:
            seq=(d/('seq-%03d.s'%i)).read_text();require(code==rows[i]['code'] and alt==rows[i]['alt'],'count recognition')
            text,n=count_harness(rows[i],seq)
            tasks.append(('count-%d-%s'%(bits,originals[i]['id']),bits,None,None,text,n))
    def execute(t):
        name,bits,key,sym,text,n=t;d=a.work/name;d.mkdir()
        r=dict(id=name,bits=bits,archive=key,symbol=sym,checks=n,status='FAIL')
        try:
            src=d/'oracle.s';src.write_text(text);objs=[]
            for i,f in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
                obj=d/('%d.dobj'%i);L['run']([a.prefix/'bin/das','-c','-o',obj,f],d/('%d-as.log'%i),env);objs.append(obj)
            libs=[cc.parent/key] if key else []
            L['run']([a.prefix/'bin/dlink','--integer-abi='+str(bits),'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs,*libs],d/'link.log',env)
            addr,link=C['replay'](objs,{key:arcs[key]} if key else {},d,(sym,) if sym else (),False)
            logs=guest(a.prefix/'bin',d,addr,env,(0,0),False)
            r.update(status='PASS',source_sha256=sha(src),objects=[sha(f) for f in objs],**link,**logs)
        except Exception as e:r['error']=str(e)
        with LOCK:
            print(name,r['status'],r.get('error',''),flush=True)
            with (a.work/'results-v302.jsonl').open('a') as f:f.write(json.dumps(r,sort_keys=True)+'\n');f.flush()
        return r
    with ThreadPoolExecutor(max_workers=8) as pool:results=list(pool.map(execute,tasks))
    require(sha(prior)==old_hash and sha(cc)==CC_HASH,'input drift')
    counts=Counter(r['status'] for r in results)
    out=dict(schema='gcc-pdp6-repair-context-v302',cc1_sha256=CC_HASH,script_sha256=sha(__file__),original_results_sha256=old_hash,
             counts=dict(counts),planned_tasks=len(tasks),positive_checks=2*sum(r['checks'] for r in results if r['status']=='PASS'),
             rows=results,source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',dict(counts),out['positive_checks'],'checks',flush=True)
    require(not counts['FAIL'],'failed tests retained')


if __name__=='__main__':main()
