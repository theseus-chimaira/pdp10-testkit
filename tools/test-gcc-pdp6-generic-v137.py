#!/usr/bin/env python3
"""Exercise generic fallback and reload paths; reject unsupported DFSC.

The DF comparison oracle uses host-derived masks for ordered, exactly
representable finite values. A successful guest result does not prove
that every generic route was selected.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT/'tests/semantic/regression'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def df_source():
    values = ('-2.0','-1.0','-0.5','0.0','0.5','1.0',
              '1.0000000000009094947017729282379150390625','2.0')
    ops = ('==','!=','<','<=','>','>=')
    lines = ['/* Exact dyadic DF inputs; expected relation masks generated on host. */',
             'volatile unsigned fail_id;', 'static volatile double a,b;',
             'static volatile unsigned sink;', '#define NI __attribute__((noinline))',
             'static unsigned NI value(double x,double y) { return '+
             ' | '.join('((x %s y) << %d)'%(op,i) for i,op in enumerate(ops))+'; }',
             'static unsigned NI branch(double x,double y) { sink=0;']
    lines += ['    if (x %s y) sink |= %dU;'%(op,1<<i) for i,op in enumerate(ops)]
    lines += ['    return sink; }','static unsigned NI zero(double x) { return '+
              ' | '.join('((x %s 0.0) << %d)'%(op,i) for i,op in enumerate(ops))+'; }',
              'static const double values[] = {'+', '.join(values)+'};',
              'static const unsigned expected[8][8] = {']
    def mask(i,j):return sum(int(x)<<k for k,x in enumerate((i==j,i!=j,i<j,i<=j,i>j,i>=j)))
    lines += ['    {'+', '.join(str(mask(i,j)) for j in range(8))+'},' for i in range(8)]
    lines += ['};','int main(void) { unsigned i,j;','    fail_id=0;',
              '    for(i=0;i<8;++i) { a=values[i]; ++fail_id;',
              '        if(zero(a)!=expected[i][3]) return 1;',
              '        for(j=0;j<8;++j) { b=values[j]; ++fail_id;',
              '            if(value(a,b)!=expected[i][j]) return 2;',
              '            ++fail_id; if(branch(a,b)!=expected[i][j]) return 3;',
              '        }','    }','    fail_id=0; return 0;','}']
    return '\n'.join(lines)+'\n'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('old-prefix','prefix','work'):p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args();work=a.work.resolve();work.mkdir(parents=True,exist_ok=False)
    before=a.old_prefix.resolve();after=a.prefix.resolve()
    cc1=lambda p:p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    prior=json.loads((ROOT/'manifests/PDP6-GCC-WRITERS-20261204-V135.json').read_text())
    if sha(cc1(before))!=prior['cc1_sha256'] or sha(cc1(after))==prior['cc1_sha256']:raise ValueError('wrong compiler pair')
    support=[ROOT/'support'/n for n in ('crt0.s','crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]
    df=work/'df-compare-v137.c';df.write_text(df_source(),encoding='ascii')
    probe=work/'dfsc-v137.c';probe.write_text('double f(double x,int n){return __builtin_dfsc(x,n);}\n',encoding='ascii')
    fixtures=[(df,False),(REG/'pdp10-wide-arithmetic-operators-v1.c',False),
              (REG/'gcc-df-reload-overlap-v60w.c',False),(REG/'gcc-addressed-stack-parm-v60m.c',False),
              (REG/'switch_nested_call_reloads_more.c',True),(REG/'gcc-packed-pointer-words-v60c.c',False)]
    # Use the same source name and compiler switches on both sides; keep
    # all RTL dumps, including reload and final machine reorganization.
    def run(task):
        (src,owns),bits,arch,opt=task;d=work/('%s-%d-%s-%s'%(src.stem,bits,arch,opt));d.mkdir();abi='-mlong-long-%dbit'%bits;r=dict(name=d.name,fixture=src.name,source_sha256=sha(src),status='FAIL',checks=[],assembly={})
        with (d/'run.log').open('w') as log:
            try:
                for tag,pfx in (('before',before),('after',after)):
                    stage=d/tag;stage.mkdir();local=stage/src.name;local.write_bytes(src.read_bytes());asm=stage/'test-v137.s'
                    subprocess.run([pfx/'bin/pdp10-dec-none-gcc','-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-march='+arch,abi,'-'+opt,'-da','-S',local.name,'-o',asm],cwd=stage,env=dict(os.environ,PDP10_PREFIX=str(pfx)),stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
                    r['assembly'][tag]=sha(asm)
                if r['assembly']['before']!=r['assembly']['after']:raise ValueError('unexpected ordinary C assembly delta')
                stage=d/'after';asm=stage/'test-v137.s';dumps=list(stage.glob('*.mach'))
                if len(dumps)!=1:raise ValueError('missing final RTL dump')
                r['rtl_sha256']=sha(dumps[0]);r['final_named_patterns']=dict(Counter(re.findall(r'\)\s+\d+\s+\{([^{}\n]+)\}',dumps[0].read_text())))
                r['libcalls']=dict(Counter(re.findall(r'(?mi)^\s*(?:pushj\s+17,|jrst\s+)(__[a-z0-9_]+)\b',asm.read_text())))
                for emu in ('aap','simh'):
                    subprocess.run([after/'bin/p10run','--machine','pdp6','--emulator',emu,'--gcc-extra',abi,'--gcc-extra','-march='+arch,'--mode','deposit','--exec-mode','step','--step-limit','10000000','--timeout','30','--workdir',stage/emu,'--name','generic-v137','--expect','__test_exit=0','--expect','fail_id=0',support[0 if owns else 1],asm,*support[2:]],env=dict(os.environ,PDP10_PREFIX=str(after)),stdout=log,stderr=subprocess.STDOUT,check=True,timeout=45)
                    r['checks'].append(emu)
                r['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired,ValueError) as exc:r['error']=str(exc)
        print(r['name'],r['status'],flush=True);return r
    def reject(task):
        bits,arch,opt=task;d=work/('dfsc-%d-%s-%s'%task);d.mkdir();r=dict(name=d.name,status='FAIL',stages={})
        for tag,pfx in (('before',before),('after',after)):
            cp=subprocess.run([pfx/'bin/pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-S',probe,'-o',d/(tag+'.s')],env=dict(os.environ,PDP10_PREFIX=str(pfx)),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=40)
            (d/(tag+'.log')).write_text(cp.stdout);r['stages'][tag]=dict(returncode=cp.returncode,diagnostic=cp.stdout,assembly_exists=(d/(tag+'.s')).exists())
        old=r['stages']['before'];new=r['stages']['after'];r['status']='PASS' if old['returncode']!=0 and 'Segmentation fault' in old['diagnostic'] and new['returncode']!=0 and '__builtin_dfsc requires KI10 or later' in new['diagnostic'] and 'internal error' not in new['diagnostic'] and not new['assembly_exists'] else 'FAIL'
        print(r['name'],r['status'],flush=True);return r
    with ThreadPoolExecutor(max_workers=4) as pool:
        negative=list(pool.map(reject,itertools.product((71,72),('base','pdp6'),('O0','O2','Os'))))
        results=list(pool.map(run,itertools.product(fixtures,(71,72),('base','pdp6'),('O0','O2','Os'))))
    positive=[]
    # Only compile/assemble later-CPU positive controls, not a CPU sweep.
    for arch in ('ki10','xkl2'):
        d=work/('dfsc-positive-'+arch);d.mkdir();r=dict(arch=arch,status='FAIL')
        with (d/'run.log').open('w') as log:
            try:
                for tag,pfx in (('before',before),('after',after)):
                    subprocess.run([pfx/'bin/pdp10-dec-none-gcc','-march='+arch,'-O2','-S',probe,'-o',d/(tag+'.s')],env=dict(os.environ,PDP10_PREFIX=str(pfx)),stdout=log,stderr=subprocess.STDOUT,check=True,timeout=40)
                if sha(d/'before.s')!=sha(d/'after.s'):raise ValueError('later CPU assembly delta')
                r.update(status='PASS',assembly_sha256=sha(d/'after.s'))
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired,ValueError) as exc:r['error']=str(exc)
        positive.append(r)
    evidence=dict(schema='gcc-pdp6-generic-v137',tool_sha256={tag:{f.name:sha(f) for f in [cc1(pfx)]+[pfx/'bin'/n for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','dlink','p10run','pdp6','pdp6-aap','pdp6-aap-batch-v1')]} for tag,pfx in (('before',before),('after',after))},test_sha256=sha(Path(__file__)),support_sha256={f.name:sha(f) for f in support},dfsc_source_sha256=sha(probe),negative=negative,positive=positive,results=results)
    with (work/'results-v137.json').open('x',encoding='ascii') as f:json.dump(evidence,f,indent=2,sort_keys=True);f.write('\n')
    print('ordinary',sum(r['status']=='PASS' for r in results),'/',len(results),'guest',sum(len(r['checks']) for r in results),'negative',sum(r['status']=='PASS' for r in negative),'/',len(negative),'positive',positive)
    return 0 if all(r['status']=='PASS' for r in results+negative+positive) else 1


if __name__=='__main__':raise SystemExit(main())
