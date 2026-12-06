#!/usr/bin/env python3
"""Verify volatile physical pair accesses, initial RTL metadata and transport.

Ordinary RAM does not expose a discarded read to the C value oracle.
Use exact assembly/initial RTL controls for those failures, and separately
execute the pair data and adjacent-object oracle on both PDP-6 models.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
REG=ROOT/'tests/semantic/regression'
FIX=REG/'gcc-pdp6-volatile-pair-v140.c'
SUPPORT=[ROOT/'support'/n for n in ('crt0.s','crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(ok,message):
    if not ok: raise ValueError(message)


def body(text,name,rtl=False):
    if rtl:
        pattern=r'^;; Function '+name+r'\s*\n(.*?)(?=^;; Function |\Z)'
    else:
        pattern=r'^'+name+r':\n(.*?)(?=\n\s*\n|\Z)'
    m=re.search(pattern,text,re.M|re.S)
    require(m is not None,'missing function '+name)
    return m.group(1)


def data_accesses(asm,name):
    # Count actual word accesses through a data AC, not through SP/FP.
    # Indirection and stack accesses are checked separately in initial RTL.
    result=[]
    for op,ac,disp,index in re.findall(r'(?mi)^\s*(move|movem)\s+([0-7]+),([0-7]*)\(([0-7]+)\)',body(asm,name)):
        if int(index,8) not in (0o16,0o17):
            result.append((op,int(disp or '0',8),int(index,8)))
    return result


def checks(asm,rtl,opt,old):
    evidence={}
    for name,n in [('discard_di',1),('discard_df',1),('repeat_di',2),
                   ('load_di',1),('load_df',1),('low_di',1),
                   ('store_di',1),('store_df',1)]:
        section=body(rtl,name,True)
        q_count=len(re.findall(r'q\+0 S4 A36\]',section))
        accesses=data_accesses(asm,name)
        if not old:
            require(q_count==n+1,'volatile pointer evaluation count '+name)
            if name.startswith('store'):
                require([a[0] for a in accesses]==['movem','movem'],'missing pair stores '+name)
            else:
                require([a[0] for a in accesses]==['move']*(2*n),'missing pair reads '+name)
        elif opt=='O0' and name in ('discard_di','discard_df','repeat_di'):
            require(q_count==2*n+1,'old duplicate pointer evaluation not reproduced '+name)
        elif opt=='O2' and name in ('discard_di','discard_df','repeat_di'):
            require(not accesses,'old discarded pair reads not reproduced '+name)
        evidence[name]=dict(q_mentions=q_count,accesses=accesses)
    for name,n in [('discard_direct_di',1),('discard_direct_df',1),('copy_di',2),('copy_df',2)]:
        section=body(rtl,name,True)
        # Field-relative metadata must advance by 4 C storage units,
        # while the physical effective addresses advance by one word.
        fields=re.findall(r'\[(\d+) <variable>\.value(?:\.d)?\+(-?\d+) S4 A36\]',section)
        accesses=data_accesses(asm,name)
        if not old:
            require(len(fields)==2*n and sorted(int(f[1]) for f in fields)==[0]*n+[4]*n,'field offset/size metadata '+name)
            volatile=re.findall(r'\(mem(?:/[a-z]+)*?/v(?:/[a-z]+)*:SI\b',section)
            require(len(volatile)==2*n,'volatile field metadata '+name)
            require(len(set(f[0] for f in fields))==1,'split alias mismatch '+name)
            if n==1:
                require([a[0] for a in accesses]==['move','move'],'missing direct pair reads '+name)
            else:
                require([a[0] for a in accesses]==['move','move','movem','movem'],'pair read/store order '+name)
            for i in range(0,len(accesses),2):
                require(accesses[i+1][1]==accesses[i][1]+1 and accesses[i+1][2]==accesses[i][2],'physical word stride '+name)
        elif n==1:
            require(not accesses and not fields,'old missing direct reads/metadata not reproduced '+name)
        evidence[name]=dict(fields=fields,accesses=accesses)
    return evidence


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('old-prefix','prefix','work'):p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args(); work=a.work.resolve(); work.mkdir(parents=True,exist_ok=False)
    old,new=a.old_prefix.resolve(),a.prefix.resolve()
    cc1=lambda prefix:prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    prior=json.loads((ROOT/'manifests/PDP6-GCC-MD-INVENTORY-20261205-V139.json').read_text())
    require(sha(cc1(old))==prior['cc1_sha256'] and sha(cc1(new))!=sha(cc1(old)),'wrong compiler pair')
    fixtures=[(FIX,False),(REG/'gcc-df-reload-overlap-v60w.c',False),
              (REG/'gcc-pdp6-aggregate-copy-v133.c',False),
              (REG/'gcc-addressed-stack-parm-v60m.c',False),
              (REG/'gcc-pdp6-scalar-store-v138.c',False),
              (REG/'gcc-indexed-bitfield-words-v59z.c',False),
              (REG/'gcc-pdp6-assignment-combine-v139.c',False),
              (REG/'gcc-pdp6-wide-memory-v11.c',True)]
    def run(task):
        mode,(fixture,owns),bits,arch,opt=task
        prefix=old if mode=='old' else new
        name='%s-%s-%d-%s-%s'%(mode,fixture.stem,bits,arch,opt)
        d=work/name;d.mkdir();src=d/fixture.name;src.write_bytes(fixture.read_bytes())
        asm=d/'test-v140.s';abi='-mlong-long-%dbit'%bits;env=dict(os.environ,PDP10_PREFIX=str(prefix))
        result=dict(name=name,mode=mode,fixture=fixture.name,bits=bits,arch=arch,opt=opt,status='FAIL',checks=[])
        with (d/'run.log').open('w') as log:
            try:
                flags=['-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-march='+arch,abi,'-'+opt,'-da','-S',src.name]
                subprocess.run([prefix/'bin/pdp10-dec-none-gcc',*flags,'-o',asm],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
                rtl=list(d.glob('*.00.rtl'));require(len(rtl)==1,'missing initial RTL')
                result.update(assembly_sha256=sha(asm),initial_rtl_sha256=sha(rtl[0]))
                if fixture==FIX:result['access_controls']=checks(asm.read_text(),rtl[0].read_text(),opt,mode=='old')
                if mode=='new':
                    if fixture!=FIX:
                        # Compare adjacent fixtures, but semantic correctness
                        # is the gate; a changed assembly is not itself failure.
                        before=d/'before-v140.s'; bd=d/'before';bd.mkdir()
                        (bd/src.name).write_bytes(src.read_bytes())
                        subprocess.run([old/'bin/pdp10-dec-none-gcc',*flags,'-o',before],cwd=bd,env=dict(os.environ,PDP10_PREFIX=str(old)),stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
                        result.update(before_assembly_sha256=sha(before),identical=sha(before)==sha(asm))
                    for emu in ('aap','simh'):
                        subprocess.run([prefix/'bin/p10run','--machine','pdp6','--emulator',emu,'--gcc-extra',abi,'--gcc-extra','-march='+arch,'--mode','deposit','--exec-mode','step','--step-limit','10000000','--timeout','30','--workdir',d/emu,'--name','pair-v140','--expect','__test_exit=0','--expect','fail_id=0',SUPPORT[0 if owns else 1],asm,*SUPPORT[2:]],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=45)
                        result['checks'].append(emu)
                result['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired,ValueError) as exc:result['error']=str(exc)
        print(name,result['status'],result.get('error',''),flush=True);return result
    tasks=list(itertools.product(('old',),fixtures[:1],(71,72),('base','pdp6'),('O0','O2')))
    tasks+=list(itertools.product(('new',),fixtures[:1],(71,72),('base','pdp6'),('O0','O1','O2','Os')))
    tasks+=list(itertools.product(('new',),fixtures[1:-1],(71,72),('base','pdp6'),('O2','Os')))
    # The old wide-memory oracle has native71-specific arithmetic.
    tasks+=list(itertools.product(('new',),fixtures[-1:],(71,),('base','pdp6'),('O2','Os')))
    with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(run,tasks))
    tools=lambda prefix:{n:sha(prefix/'bin'/n) for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','dlink','p10run','pdp6','pdp6-aap','pdp6-aap-batch-v1')}
    evidence=dict(schema='gcc-pdp6-volatile-pair-v140',old_cc1_sha256=sha(cc1(old)),cc1_sha256=sha(cc1(new)),old_tools_sha256=tools(old),tools_sha256=tools(new),fixture_sha256={f.name:sha(f) for f,_ in fixtures},test_sha256=sha(Path(__file__)),support_sha256={f.name:sha(f) for f in SUPPORT},results=results)
    with (work/'results-v140.json').open('x',encoding='ascii') as f:json.dump(evidence,f,indent=2,sort_keys=True);f.write('\n')
    print('%d/%d cells; %d guest checks; %d adjacent assembly identical'%(sum(r['status']=='PASS' for r in results),len(results),sum(len(r['checks']) for r in results),sum(r.get('identical',False) for r in results)))
    return 0 if all(r['status']=='PASS' for r in results) else 1


if __name__=='__main__':raise SystemExit(main())
