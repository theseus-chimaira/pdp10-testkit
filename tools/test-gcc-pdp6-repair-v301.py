#!/usr/bin/env python3
"""Replay v300 comparison failures and verify native integer repairs.

Freeze the original diagnostic artifacts; do not modify their ledger.
Every independent guest is attempted even when another fails.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import threading
import time

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT/'workdir/phase-g-coverage-v300'
CC_HASH='61203e355aae2fe34b1d137d675de0dc5370b1d20ac2b24f9f9d448330ba1c3d'
WORD=(1<<36)-1
SIGN=1<<35
LOCK=threading.Lock()


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=8)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc)==CC_HASH,'compiler')
    prior=OLD/'results-v300.jsonl';old_hash=sha(prior)
    records=[json.loads(l) for l in prior.read_text().splitlines()]
    require(len(records)==637 and Counter(r['status'] for r in records)=={'PASS':411,'FAIL':132,'BLOCKED':94},'historical extent')
    R=runpy.run_path(str(OLD/'range-direct-r4-v300.py'))
    S=runpy.run_path(str(OLD/'scalar-r2-v300.py'))
    G=runpy.run_path(str(OLD/'guest-native-r2-v300.py'))['build_guest']
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    def command(cmd,d,log,timeout=90):
        cmd=list(map(str,cmd));t=time.monotonic()
        r=dict(command=cmd,cwd=str(d),log=str(log))
        try:
            with Path(log).open('xb') as f:
                p=subprocess.run(cmd,cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=timeout)
            r['returncode']=p.returncode
        except subprocess.TimeoutExpired:r['returncode']=None
        r.update(seconds=time.monotonic()-t,log_sha256=sha(log))
        with LOCK:
            with (a.work/'commands-v301.jsonl').open('a') as f:f.write(json.dumps(r)+'\n')
        return r
    G.__globals__.update(CC=cc,PREFIX=a.prefix,command=command)
    results=[]
    def record(r):
        with LOCK:
            results.append(r)
            with (a.work/'results-v301.jsonl').open('a') as f:f.write(json.dumps(r,sort_keys=True)+'\n');f.flush()
            print(r['id'],r['status'],r.get('error',''),flush=True)
    tasks=[]
    # Replay every accepted direct range row on the exact ABI.
    for bits in (71,72):
        rows=[];ids=[]
        for r in records:
            if r['phase']!='direct-range' or ('-%d-'%bits) not in r['id']:continue
            rows.append(r['row']);ids.append(r['id'])
        require(len(rows)==98,'range extent '+str(bits))
        d=a.work/('range-printer-%d'%bits);d.mkdir()
        (d/'seed.c').write_text('unsigned f(unsigned x){return x<<3;}\n')
        # The synthetic jump labels are not part of the live function.
        # Do not resume a compiler after deliberately injecting detached
        # RTL; real natural compilation is tested separately below.
        (d/'probe.gdb').write_text(R['probe'](bits,rows).replace('end\ncontinue\n','end\nkill\nquit\n'))
        c=command(['gdb','-nx','-batch','-x',d/'probe.gdb',cc],d,d/'gdb.log',240)
        log=(d/'gdb.log').read_text()
        got=[list(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
        require(c['returncode']==0 and 'DONE' in log and 'killed' in log and 'ERROR ' not in log and 'received signal' not in log and len(got)==len(rows),'range probe '+str(bits))
        for i,code,alt,n in got:
            require(code==rows[i]['code'] and alt==0,'range recognition')
            seq=(d/('seq-%03d.s'%i)).read_text()
            require(len([l for l in seq.splitlines() if l.strip() and not l.strip().endswith(':')])==n,'range length')
            tasks.append(('range',bits,ids[i],rows[i],seq))
        record(dict(id=d.name,status='PASS',phase='printer',cases=len(got),log_sha256=sha(d/'gdb.log')))
    # Replay the 64 completed natural range blocks and the isolated
    # reproductions, plus wide-arithmetic producers on both ABIs.
    for r in records:
        if ((r['phase']=='natural-range' and r['id'].startswith('natural-r2-')) or
            r['phase']=='isolated-natural' or
            (r['phase']=='targeted-producer' and r.get('family')=='wide-arithmetic')):
            d=OLD/r['id'];src=next((d/n for n in ('test-v300.c','producer-v300.c') if (d/n).is_file()),None)
            require(src is not None and sha(src)==r['source_sha256'],'source '+r['id'])
            bits=r.get('bits') or int(r['id'].split('-')[-2]);opt=r.get('optimization') or r['id'].split('-')[-1]
            tasks.append(('natural',bits,r['id'],r,src))
    # Verify that the four invalid IMUL folds no longer recognize
    # the exact previously accepted synthetic shapes. A different
    # valid recognized pattern is not automatically a failure.
    rows=[r['row'] for r in records if r['phase']=='direct-scalar' and r['status']=='FAIL' and r['row']['code'] in (168,169,170,171)]
    require(len(rows)==8,'IMUL extent')
    d=a.work/'imul-rejection';d.mkdir()
    (d/'seed.c').write_text('unsigned f(unsigned x){return x<<3;}\n')
    (d/'probe.gdb').write_text(S['probe'](rows))
    c=command(['gdb','-nx','-batch','-x',d/'probe.gdb',cc],d,d/'gdb.log',180)
    log=(d/'gdb.log').read_text()
    require(c['returncode']==0 and 'DONE' in log and 'ERROR ' not in log and 'CASE ' not in log and sum(l.startswith('REJECT ') for l in log.splitlines())==8,'IMUL rejection')
    record(dict(id='imul-rejection',phase='printer',status='PASS',cases=8,log_sha256=sha(d/'gdb.log')))
    # Natural modular multiply: direct register, masked EA, offset EA,
    # and result also stored to volatile memory. Independent constants.
    mul=a.work/'multiply-v301.c'
    out=['volatile unsigned fail_id, x, y, z;',
         '__attribute__((noinline)) unsigned f(unsigned a,unsigned b){return a*b;}',
         '__attribute__((noinline)) unsigned g(unsigned a,unsigned b){return a*(b&0777777U);}',
         '__attribute__((noinline)) unsigned h(unsigned a,unsigned b){return a*((b+7U)&0777777U);}',
         '__attribute__((noinline)) unsigned j(unsigned a){return z*=a;}',
         'int main(void){unsigned fails=0;']
    n=0
    vals=(0,1,7,0o777777,SIGN-1,SIGN,SIGN+1,WORD,0o525252525252,0o123456701234)
    for x in vals:
        for y in vals:
            n+=1
            lit=lambda v:'0%oU'%(v&WORD)
            out.append('x=%s;y=%s;z=y;if(f(x,y)!=%s||g(x,y)!=%s||h(x,y)!=%s||j(x)!=%s||z!=%s){++fails;if(!fail_id)fail_id=%d;}'
                       %(lit(x),lit(y),lit(x*y),lit(x*(y&0o777777)),lit(x*((y+7)&0o777777)),lit(x*y),lit(x*y),n))
    out.append('return fails!=0;}')
    mul.write_text('\n'.join(out)+'\n')
    for bits in (71,72):
        for opt in ('O0','O2','Os'):
            tasks.append(('natural',bits,'multiply-%d-%s'%(bits,opt),{'optimization':opt},mul))
    # Native unsigned results must be canonical at the public helper
    # boundary; verify quotient AND remainder over both sign halves.
    div=a.work/'division-v301.c'
    out=['volatile unsigned fail_id; volatile unsigned long long x,y;',
         '__attribute__((noinline)) unsigned long long q(unsigned long long a,unsigned long long b){return a/b;}',
         '__attribute__((noinline)) unsigned long long r(unsigned long long a,unsigned long long b){return a%b;}',
         'int main(void){unsigned fails=0;']
    n=0
    vals=(0,1,2,(1<<35)-1,1<<35,(1<<70)-1,1<<70,(1<<70)+1,(1<<71)-1)
    for x in vals:
        for y in vals[1:]:
            n+=1
            lit=lambda v:'0%oULL'%v
            out.append('x=%s;y=%s;if(q(x,y)!=%s||r(x,y)!=%s){++fails;if(!fail_id)fail_id=%d;}'%(lit(x),lit(y),lit(x//y),lit(x%y),n))
    out.append('return fails!=0;}');div.write_text('\n'.join(out)+'\n')
    for bits in (71,72):
        for opt in ('O0','O2','Os'):
            tasks.append(('natural',bits,'division-%d-%s'%(bits,opt),{'optimization':opt},div))
    def execute(t):
        kind,bits,ident,c,value=t;d=a.work/ident;d.mkdir()
        r=dict(id=ident,phase=kind,bits=bits,status='BLOCKED')
        try:
            if kind=='range':
                asm=d/'oracle.s';text,ev=R['harness'](c,value);asm.write_text(text)
                r.update(row=c,vectors=len(ev),source_sha256=sha(asm))
                r.update(G(d,asm,bits,symbols=['__test_exit','fail_id']+['case_%d'%i for i in range(len(ev))]))
            else:
                src=d/'oracle.c';shutil.copyfile(value,src);asm=d/'oracle.s'
                opt=c.get('optimization') or ident.split('-')[-1]
                x=command([cc,'-quiet','-march=pdp6','-mlong-long-%dbit'%bits,'-'+opt,src,'-o',asm],d,d/'compile.log',120)
                require(x['returncode']==0,'compile')
                r.update(source_sha256=sha(src),assembly_sha256=sha(asm),optimization=opt)
                r.update(G(d,asm,bits,extra=(ROOT/'support/exit-v1.s',ROOT/'support/abort-v1.s')))
        except Exception as e:r['error']=str(e)
        record(r)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:list(pool.map(execute,tasks))
    require(sha(prior)==old_hash and sha(cc)==CC_HASH,'input drift')
    counts=Counter(r['status'] for r in results)
    out=dict(schema='gcc-pdp6-repair-v301',cc1_sha256=CC_HASH,script_sha256=sha(__file__),original_results_sha256=old_hash,
             counts=dict(counts),planned_tasks=len(tasks),results=results,source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',dict(counts),flush=True)
    require(not counts['FAIL'] and not counts['BLOCKED'],'failed tests retained')


if __name__=='__main__':main()
