#!/usr/bin/env python3
"""Raw-72 floating conversions: exact host word and ABI oracles.

The supplied prefix must contain the GCC raw72 multilib and an
ABI-aware p10run, as integrated in v39. The selected archive and libc
paths must match the driver's actual selection.
Verify actual archive extraction, entry, stack and callee-saved ACs.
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
common = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-abi-v30.py'))
audit = common['audit']
assembly = common['assembly']
MASK = (1<<72)-1
LOW = (1<<36)-1
SIGN = 1<<71


def pair(n):
    return ((n&MASK)>>36,n&LOW)


def signed(n):
    return n-(1<<72) if n&SIGN else n


def cases():
    from fractions import Fraction
    floating = common['floating']
    rng = random.Random(3701)
    rows = {}
    def add(name,args,result):
        rows.setdefault(name,[]).append((args,result))

    # Integer input: boundaries, half-ULP ties and both sides of
    # every relevant precision transition, plus random full words.
    values = {0,1,2,LOW,SIGN-1,SIGN,MASK}
    for k in range(72):
        for d in (-1,0,1):
            values.add(((1<<k)+d)&MASK)
        for precision in (27,62):
            if k>=precision:
                half=1<<(k-precision)
                for q in (0,1,2):
                    for d in (-1,0,1):
                        values.add(((1<<k)+q*2*half+half+d)&MASK)
    values.update(rng.getrandbits(72) for _ in range(128))
    values.update((-n)&MASK for n in tuple(values))
    for n in sorted(values):
        for fmt,precision in (('sf',27),('df',62)):
            for mode,value in (('',signed(n)),('un',n)):
                bits,_=floating(value,precision)
                add('__float'+mode+'di'+fmt,pair(n),bits)

    # Floating input: construct exact canonical words directly, with
    # fractional values and exponents at every integer limb boundary.
    # Host Fraction supplies exact truncation independent of the
    # target's floating operations and integer-to-float helper.
    for fmt,precision in (('sf',27),('df',62)):
        fractions=(1<<(precision-1),(1<<(precision-1))+1,
                   (1<<precision)-2,(1<<precision)-1)
        for exponent in range(-4,73):
            for frac in fractions:
                value=Fraction(frac)*(Fraction(2)**(exponent-precision))
                magnitude=((128+exponent)<<precision)|frac
                for neg in (False,True):
                    v=-value if neg else value
                    n=int(v)
                    bits=-magnitude if neg else magnitude
                    if fmt=='sf':
                        words=(bits&LOW,)
                    else:
                        hi,lo=divmod(bits% (1<<71),1<<35)
                        words=(hi,lo|(hi&(1<<35)))
                    if -SIGN<=n<SIGN:
                        add('__fix'+fmt+'di',words,pair(n))
                    if not neg and n<=MASK:
                        add('__fixuns'+fmt+'di',words,pair(n))
        for mode in ('','uns'):
            add('__fix'+mode+fmt+'di',(0,) if fmt=='sf' else (0,0),(0,0))
    return rows

def c_source():
    """Exercise all eight conversions through ordinary C expressions."""
    rows=cases()
    # Select independently for each conversion; do not constrain
    # floating-to-integer coverage to values produced by integer casts.
    rng=random.Random(3702)
    result=[]
    head=r"""typedef unsigned long W;
typedef unsigned long long U;
typedef long long S;
typedef union { U u; S s; struct { W hi,lo; } w; } Pair;
typedef union { float f; W w; } Single;
typedef union { double f; struct { W hi,lo; } w; } Double;
static volatile Pair in,out;
static volatile Single sf;
static volatile Double df;
volatile unsigned fail_id;
#define NI __attribute__((noinline))
static float NI fs(S a) { return a; }
static float NI fu(U a) { return a; }
static double NI ds(S a) { return a; }
static double NI du(U a) { return a; }
static S NI si(float a) { return a; }
static U NI ui(float a) { return a; }
static S NI di(double a) { return a; }
static U NI dui(double a) { return a; }
"""
    modes=[('__floatdisf','sf.f=fs(in.s);','sf.w'),
           ('__floatundisf','sf.f=fu(in.u);','sf.w'),
           ('__floatdidf','df.f=ds(in.s);','df.w.hi,df.w.lo'),
           ('__floatundidf','df.f=du(in.u);','df.w.hi,df.w.lo'),
           ('__fixsfdi','out.s=si(sf.f);','out.w.hi,out.w.lo'),
           ('__fixunssfdi','out.u=ui(sf.f);','out.w.hi,out.w.lo'),
           ('__fixdfdi','out.s=di(df.f);','out.w.hi,out.w.lo'),
           ('__fixunsdfdi','out.u=dui(df.f);','out.w.hi,out.w.lo')]
    for index,(symbol,stmt,outs) in enumerate(modes):
        data=rows[symbol]
        chosen=data[:8]+rng.sample(data[8:],88)
        result.append('static const W v%d[][4] = {\n'%index)
        for args,expected in chosen:
            row=args+(0,)*(2-len(args))+expected+(0,)*(2-len(expected))
            result.append(' {'+', '.join('0%012oUL'%w for w in row)+'},\n')
        result.append('};\n')
    result.append('int main(void) { unsigned i; const W *p;\n')
    for index,(symbol,stmt,outs) in enumerate(modes):
        result.append(' for(i=0;i<96;++i) { p=v%d[i]; fail_id=%d+i;\n'%(index,index*96+1))
        if symbol.startswith('__float'):
            result.append(' in.w.hi=p[0]; in.w.lo=p[1];\n')
        elif 'sfdi' in symbol:
            result.append(' sf.w=p[0];\n')
        else:
            result.append(' df.w.hi=p[0]; df.w.lo=p[1];\n')
        result.append(' '+stmt+'\n')
        for k,outword in enumerate(outs.split(',')):
            result.append(' if(%s!=p[%d])return %d;\n'%(outword,k+2,index+1))
        result.append(' }\n')
    result.append(' fail_id=0; return 0; }\n')
    return head+''.join(result)


ref = runpy.run_path(str(ROOT/'tools/test-gcc-raw72-div-v36.py'))
raw72_libc = ref['raw72_libc']
raw72_archives = ref['raw72_archives']


def verify(run,archives,symbols,libgcc):
    report = (run/'raw72-float-v37.report.txt').read_text()
    fields = dict(l.split('=',1) for l in report.splitlines()
                  if '=' in l and l.split('=',1)[0] in ('libgcc','libc','integer_abi','entry'))
    assert Path(fields['libgcc']).resolve()==libgcc.resolve()
    assert fields['entry']=='1000' and fields['integer_abi']=='72'
    assert Path(fields['libc']).resolve()==raw72_libc(libgcc).resolve()
    roots = [audit.object_data(audit.words(p))
             for p in sorted(run.glob('p10run-*.dobj'))]
    assert len(roots)==2
    objects,selected,defs = audit.resolve(roots,archives)
    for symbol in symbols:
        assert ('libgcc',archives['libgcc']['index'][symbol]) in selected
    assert all(key=='libgcc' for key,off in selected), 'unexpected libc extraction'
    tw,dw,bw,addr,image = audit.replay_image(objects,defs,0o1000)
    actual = dict((s,int(a,8)) for s,a in (l.split() for l in
                  (run/'raw72-float-v37.map').read_text().splitlines()))
    w = audit.words(run/'raw72-float-v37.dxr')
    assert addr==actual and w[0]&audit.HALF==0
    assert audit.replay_entry(objects,addr,0o1000,tw+dw)==0o1000
    assert w[2]>>18==tw and w[1]>>18==tw+dw and w[1]&audit.HALF==bw
    assert list(w[3:3+tw+dw])==image


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--jobs',type=int,default=4)
    ap.add_argument('--kind',choices=('all','direct','compiler'),default='all')
    args = ap.parse_args()
    prefix = Path(os.environ['PDP10_PREFIX'])
    tmp = Path(os.environ.get('TMPDIR') or Path.home()/'tmp')
    tmp.mkdir(parents=True,exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='gcc-raw72-float-v37.',dir=tmp))
    active = prepare_script_prefix(work,prefix,'gcc')
    env = dict(os.environ,PDP10_PREFIX=str(active),P10PERF_AAP_V2='1')
    variants = raw72_archives(prefix, env)
    print('Evidence:',work,flush=True)
    print('libgcc',{k:a['libgcc']['sha256'] for k,(_,a) in variants.items()},flush=True)
    rows = cases()
    tasks = [(symbol,cpu,emu,i,rows[symbol][i:i+128])
             for symbol in rows for i in range(0,len(rows[symbol]),128)
             for cpu,emu in (('pdp6','aap'),('pdp6','simh'),
                             ('ka10','simh'),('ki10','simh'))]

    def run(task):
        symbol,cpu,emu,i,batch = task
        libgcc,archives=variants['pdp6' if cpu=='pdp6' else 'base']
        path = work/('-'.join((symbol,cpu,emu,str(i))))
        path.mkdir()
        src = path/'oracle-v37.s'
        src.write_text(assembly(symbol,batch),encoding='ascii')
        run_dir = path/'run'
        with (path/'run.log').open('w') as log:
            proc = subprocess.run([prefix/'bin/p10run','--machine',cpu,
                '--emulator',emu,'--gcc-extra','-mlong-long-72bit','--mode','deposit','--exec-mode','step',
                '--step-limit','6000000','--timeout','90','--workdir',run_dir,
                '--name','raw72-float-v37','--expect','__test_exit=0',
                '--expect','fail_id=0',ROOT/'support/crt0-upstream-v1.s',src],
                env=env,stdout=log,stderr=subprocess.STDOUT)
        if proc.returncode:
            print('FAIL',path,flush=True)
            return False
        verify(run_dir,archives,(symbol,),libgcc)
        print('PASS',symbol,cpu,emu,len(batch),'calls',flush=True)
        return True

    results=[]
    if args.kind != 'compiler':
        with ThreadPoolExecutor(max_workers=args.jobs) as ex:
            results=list(ex.map(run,tasks))
        print('%d/%d helper batches; %d calls per backend' %
              (sum(results),len(results),sum(map(len,rows.values()))))

    if args.kind != 'direct':
        src=work/'expressions-v37.c'
        src.write_text(c_source(),encoding='ascii')
        configs=(('base','pdp6','aap'),('pdp6','pdp6','aap'),
                 ('pdp6','pdp6','simh'),('ka10','ka10','simh'),
                 ('ki10','ki10','simh'))
        c_tasks=[(arch,cpu,emu,opt) for arch,cpu,emu in configs
                 for opt in ('O0','O1','O2','Os')]
        def run_c(task):
            arch,cpu,emu,opt=task
            libgcc,archives=variants['pdp6' if arch=='pdp6' else 'base']
            path=work/('-'.join(task))
            path.mkdir()
            asm=path/'test-v37.s'
            run_dir=path/'run'
            with (path/'run.log').open('w') as log:
                proc=subprocess.run([prefix/'bin/pdp10-dec-none-gcc',
                    '-march='+arch,'-mlong-long-72bit','-'+opt,
                    '-S',src,'-o',asm],env=env,stdout=log,stderr=subprocess.STDOUT)
                if proc.returncode:
                    print('FAIL compile',path,flush=True)
                    return False
                text=asm.read_text(encoding='ascii')
                assert all(symbol in text for symbol in rows), path
                proc=subprocess.run([prefix/'bin/p10run','--machine',cpu,
                    '--emulator',emu,'--gcc-extra','-mlong-long-72bit','--gcc-extra','-march='+arch,'--mode','deposit','--exec-mode','step',
                    '--step-limit','6000000','--timeout','90','--workdir',run_dir,
                    '--name','raw72-float-v37','--expect','__test_exit=0',
                    '--expect','fail_id=0',ROOT/'support/crt0-upstream-v1.s',asm],
                    env=env,stdout=log,stderr=subprocess.STDOUT)
            if proc.returncode:
                print('FAIL',path,flush=True)
                return False
            verify(run_dir,archives,rows,libgcc)
            print('PASS compiler',*task,flush=True)
            return True

        with ThreadPoolExecutor(max_workers=args.jobs) as ex:
            c_results=list(ex.map(run_c,c_tasks))
        print('%d/%d compiler configurations; 768 checks per configuration' %
              (sum(c_results),len(c_results)))
        results.extend(c_results)
    return int(not all(results))


if __name__=='__main__':
    raise SystemExit(main())
