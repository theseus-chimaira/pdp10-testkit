#!/usr/bin/env python3
"""Exercise signed/unsigned comparison lowering and inspect final RTL.

Expected relation masks come from independent Python integer arithmetic.
Final machine-reorg dumps are observations, not proof of global absence
of other relation codes.  Test both integer ABIs and all four O levels.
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

ROOT=Path(__file__).resolve().parents[1]
VALUES=(0,1,2,0o377777,0o777777,0o1000000,(1<<35)-1,1<<35,(1<<35)+1,(1<<36)-2,(1<<36)-1)
RELATIONS=('eq','ne','lt','le','gt','ge')
OPERATORS=('==','!=','<','<=','>','>=')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mask(a,b):
    return sum(int(v)<<i for i,v in enumerate((a==b,a!=b,a<b,a<=b,a>b,a>=b)))


def signed(a):
    return a-(1<<36) if a&(1<<35) else a


def source():
    lines=['/* Generated v129 comparison oracle. */','volatile unsigned fail_id;',
           'static volatile unsigned result;','static volatile unsigned long left, right;',
           '#define NI __attribute__((noinline))']
    for kind,typ in (('u','unsigned long'),('s','long')):
        for branch in (False,True):
            name=('branch_' if branch else 'value_')+kind
            lines += ['static NI unsigned %s(%s a, %s b)'%(name,typ,typ),'{']
            if branch:
                lines+=['    result=0;']+['    if(a %s b) result|=%dU;'%(op,1<<i) for i,op in enumerate(OPERATORS)]+['    return result;']
            else:
                lines+=['    return '+' | '.join('((a %s b) << %d)'%(op,i) for i,op in enumerate(OPERATORS))+';']
            lines+=['}']
    lines+=['struct trial { unsigned long a,b; unsigned u,s; };','static const struct trial trials[] = {']
    for a,b in itertools.product(VALUES,repeat=2):
        lines+=['    {0%oUL,0%oUL,%dU,%dU},'%(a,b,mask(a,b),mask(signed(a),signed(b)))]
    lines+=['};','int main(void)','{','    unsigned i;','    for(i=0;i<sizeof(trials)/sizeof(trials[0]);++i) {',
            '        left=trials[i].a; right=trials[i].b;',
            '        fail_id=i*4+1; if(value_u(left,right)!=trials[i].u) return 1;',
            '        ++fail_id; if(branch_u(left,right)!=trials[i].u) return 1;',
            '        ++fail_id; if(value_s((long)left,(long)right)!=trials[i].s) return 1;',
            '        ++fail_id; if(branch_s((long)left,(long)right)!=trials[i].s) return 1;',
            '    }','    fail_id=0; return 0;','}']
    return '\n'.join(lines)+'\n'


def final_relations(dump):
    """Use the final recognized pattern, not an earlier RTL comparison."""
    counts=Counter();bad=[]
    for block in re.split(r'(?m)(?=^\(jump_insn\b)',dump):
        match=re.search(r'\)\s+\d+\s+\{cbranchsi\}',block)
        if match is None:continue
        rel=re.search(r'\(if_then_else\s+\(([a-z]+)(?::[A-Z]+)?\b',block[:match.start()])
        if rel is None:raise ValueError('unclassified final cbranchsi')
        counts[rel[1]]+=1
        if rel[1] not in RELATIONS:bad.append(rel[1])
    if not counts:raise ValueError('no final cbranchsi observed')
    if bad:raise ValueError('unsupported final condition: '+str(bad))
    return dict(counts)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--prefix',type=Path,required=True);p.add_argument('--work',type=Path,required=True)
    a=p.parse_args();prefix=a.prefix.resolve();work=a.work.resolve();work.mkdir(parents=True,exist_ok=False)
    env=dict(os.environ,PDP10_PREFIX=str(prefix));gcc=prefix/'bin/pdp10-dec-none-gcc';runner=prefix/'bin/p10run'
    cc1=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';prior=json.loads((ROOT/'manifests/PDP6-GCC-CONTROL-EMISSION-20261204-V128.json').read_text())
    if sha(cc1)!=prior['cc1_sha256']:raise ValueError('not v128 compiler')
    fixture=work/'compare-lowering-v129.c';fixture.write_text(source(),encoding='ascii')
    support=[ROOT/'support'/n for n in ('crt0-upstream-v1.s','exit-v1.s','abort-v1.s')]
    def run(task):
        bits,arch,opt=task;name='%d-%s-%s'%task;d=work/name;d.mkdir();asm=d/'compare-v129.s';src=d/fixture.name;src.write_bytes(fixture.read_bytes())
        abi='-mlong-long-%dbit'%bits;r=dict(name=name,status='FAIL',checks=[])
        with (d/'run.log').open('w') as log:
            try:
                subprocess.run([gcc,'-march='+arch,abi,'-'+opt,'-da','-S',src.name,'-o',asm],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=45)
                dumps=list(d.glob('*.mach'))
                if len(dumps)!=1:raise ValueError('missing final machine RTL dump')
                r['relations']=final_relations(dumps[0].read_text());r['rtl_sha256']=sha(dumps[0]);r['assembly_sha256']=sha(asm)
                for emu in ('aap','simh'):
                    subprocess.run([runner,'--machine','pdp6','--emulator',emu,'--gcc-extra',abi,'--gcc-extra','-march='+arch,'--mode','deposit','--exec-mode','step','--step-limit','1000000','--timeout','30','--workdir',d/emu,'--name','compare-v129','--expect','__test_exit=0','--expect','fail_id=0',support[0],asm,*support[1:]],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=45)
                    r['checks'].append(dict(emulator=emu,status='PASS'))
                r['status']='PASS'
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired,ValueError) as exc:r['error']=str(exc)
        print(name,r['status'],r.get('relations',r.get('error')),flush=True);return r
    tasks=list(itertools.product((71,72),('base','pdp6'),('O0','O1','O2','Os')))
    with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(run,tasks))
    tools=[cc1]+[prefix/'bin'/n for n in ('pdp10-dec-none-gcc','pdp10-dec-none-as','dlink','p10run','pdp6','pdp6-aap','pdp6-aap-batch-v1')]
    evidence=dict(schema='gcc-pdp6-compare-lowering-v129',source_sha256=sha(fixture),test_sha256=sha(Path(__file__)),tool_sha256={p.name:sha(p) for p in tools},support_sha256={p.name:sha(p) for p in support},pairs=len(VALUES)**2,results=results)
    (work/'results-v129.json').write_text(json.dumps(evidence,indent=2,sort_keys=True)+'\n',encoding='ascii')
    return 0 if all(r['status']=='PASS' for r in results) else 1


if __name__=='__main__':raise SystemExit(main())
