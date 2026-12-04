#!/usr/bin/env python3
"""Exercise constant raw-72 arithmetic with independent physical-word oracles.

The cost hook can influence strength reduction, even when variable-operand
regressions are unchanged. Compare a baseline and candidate using the same
runtime archives and exact operand/result tables.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import random
import runpy
import subprocess
import tempfile

from compiler_stdlib_prefix_v1 import prepare_script_prefix

ROOT = Path(__file__).resolve().parents[1]
ref = runpy.run_path(str(ROOT/'tools/test-gcc-raw72-div-v36.py'))
pair, signed, audit, verify = (ref[k] for k in ('pair','signed','audit','verify'))
MASK, SIGN = ref['MASK'], ref['SIGN']
NAME = 'raw72-cost-v41'


def source():
    rng = random.Random(4101)
    values = (0,1,2,3,(1<<35)-1,1<<35,(1<<36)-1,1<<36,
              SIGN-1,SIGN,SIGN+1,MASK-1,MASK)
    values += tuple(rng.getrandbits(72) for _ in range(7))
    # Avoid signed MIN/-1 (undefined); unsigned multiplication wraps.
    operations = [('mul','U','*',k) for k in
                  (0,1,3,7,37,(1<<35)-1,1<<35,(1<<36)+1,MASK)]
    operations += [(name,'U',op,k) for k in
                   (1,2,3,7,37,(1<<35)-1,1<<35,(1<<36)+1,SIGN+1,MASK)
                   for name,op in (('uq','/'),('ur','%'))]
    operations += [(name,'S',op,k) for k in (1,2,3,-3,7,-37,128,-128,1<<35,-(1<<35))
                   for name,op in (('sq','/'),('sr','%'))]
    lines = [r'''typedef unsigned long W;
typedef unsigned long long U;
typedef long long S;
typedef union { U u; S s; struct { W hi, lo; } w; } Pair;
static volatile Pair in, out;
volatile unsigned fail_id;
#define NI __attribute__((noinline))
''']
    for i,(_,typ,op,k) in enumerate(operations):
        literal = ('0%oULL'%k if typ=='U' else
                   ('-' if k<0 else '')+'0%oLL'%abs(k))
        lines.append('static %s NI op%d(%s x) { return x %s %s; }\n' %
                     (typ,i,typ,op,literal))
    lines.append('static const W expected[][2+%d] = {\n'%(2*len(operations)))
    for a in values:
        row=list(pair(a))
        for name,typ,op,k in operations:
            x=a if typ=='U' else signed(a)
            if op=='*':
                result=x*k
            else:
                q=abs(x)//abs(k)
                if (x<0)!=(k<0): q=-q
                result=q if op=='/' else x-q*k
            row.extend(pair(result))
        lines.append(' {'+', '.join('0%012oUL'%v for v in row)+'},\n')
    lines.append('};\nstatic int same(const W *p) { return out.w.hi==p[0] && out.w.lo==p[1]; }\n')
    lines.append('int main(void) { unsigned i; const W *p;\n for(i=0;i<sizeof expected/sizeof expected[0];++i) {\n p=expected[i]; in.w.hi=p[0];in.w.lo=p[1];\n')
    for i,(_,typ,_,_) in enumerate(operations):
        member='u' if typ=='U' else 's'
        lines.append(' fail_id=%d*i+%d; out.%s=op%d(in.%s); if(!same(p+%d)) return 1;\n' %
                     (len(operations),i+1,member,i,member,2+2*i))
    lines.append(' } fail_id=0; return 0; }\n')
    return ''.join(lines),len(values)*len(operations)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--jobs',type=int,default=3)
    args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX'])
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp')
    tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-raw72-cost-v41.',dir=tmp))
    active=prepare_script_prefix(work,prefix,'gcc')
    env=dict(os.environ,PDP10_PREFIX=str(active),P10PERF_AAP_V2='1')
    libgcc=Path(subprocess.check_output([prefix/'bin/pdp10-dec-none-gcc',
        '-mlong-long-72bit','-print-libgcc-file-name'],env=env,text=True).strip())
    archives={'libgcc':audit.archive(libgcc),'libc':audit.archive(libgcc.parent/'freestanding/libp10c-v2.a')}
    src=work/'constant-arithmetic-v41.c'; code,count=source();src.write_text(code,encoding='ascii')
    print('Evidence:',work,flush=True)
    configs=(('base','pdp6','aap'),('pdp6','pdp6','aap'),
             ('pdp6','pdp6','simh'),('ka10','ka10','simh'),('ki10','ki10','simh'))
    tasks=[(arch,cpu,emu,opt) for arch,cpu,emu in configs for opt in ('O0','O1','O2','Os')]

    def run(task):
        arch,cpu,emu,opt=task
        path=work/('-'.join(task));path.mkdir();rd=path/'run'
        asm=path/'constant-arithmetic-v41.s'
        with (path/'run.log').open('w') as log:
            flags=['-march='+arch,'-mlong-long-72bit','-'+opt]
            if arch=='base': flags+=['-mtune=pdp6']
            c=subprocess.run([prefix/'bin/pdp10-dec-none-gcc',*flags,'-S',src,'-o',asm],env=env,stdout=log,stderr=subprocess.STDOUT)
            if c.returncode:
                print('FAIL compile',path,flush=True);return False
            r=subprocess.run([prefix/'bin/p10run','--machine',cpu,'--emulator',emu,
                '--gcc-extra','-mlong-long-72bit','--mode','deposit','--exec-mode','step',
                '--step-limit','12000000','--timeout','120','--workdir',rd,'--name',NAME,
                '--expect','__test_exit=0','--expect','fail_id=0',ROOT/'support/crt0-upstream-v1.s',asm],
                env=env,stdout=log,stderr=subprocess.STDOUT)
        if r.returncode:
            print('FAIL run',path,flush=True);return False
        verify(rd,archives,(),libgcc,NAME)
        print('PASS',arch,cpu,emu,opt,flush=True);return True

    with ThreadPoolExecutor(max_workers=args.jobs) as ex: results=list(ex.map(run,tasks))
    print('%d/%d configurations; %d oracle checks per configuration'%(sum(results),len(results),count),flush=True)
    return int(not all(results))


if __name__=='__main__':
    raise SystemExit(main())
