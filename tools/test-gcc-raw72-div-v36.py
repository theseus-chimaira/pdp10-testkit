#!/usr/bin/env python3
"""Raw-72 integer division/remainder: exact host word and ABI oracles.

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
    vals = (0,1,2,3,(1<<35)-1,1<<35,LOW,
            1<<36,(1<<36)+1,SIGN-1,SIGN,SIGN+1,MASK-1,MASK,
            0o525252525252252525252525)
    pairs = [(a,b) for a in vals for b in vals]
    rng = random.Random(3601)
    pairs.extend((rng.getrandbits(72),rng.getrandbits(72))
                 for _ in range(96))
    for _ in range(32):
        a,b = rng.getrandbits(72),rng.getrandbits(36)
        pairs.extend(((a,b),(b,a),(a|SIGN,b|SIGN)))
    rows = {n:[] for n in ('__udivdi3','__umoddi3','__divdi3','__moddi3')}
    for a,b in pairs:
        args = pair(a)+pair(b)
        q,r = divmod(a,b) if b else (0,0)
        rows['__udivdi3'].append((args,pair(q)))
        rows['__umoddi3'].append((args,pair(r)))
        x,y = signed(a),signed(b)
        if x == -SIGN and y == -1:
            continue
        if not y:
            q,r = 0,0
        else:
            q = abs(x)//abs(y)
            if (x<0)!=(y<0):
                q = -q
            r = x-q*y
        rows['__divdi3'].append((args,pair(q)))
        rows['__moddi3'].append((args,pair(r)))
    return rows


def c_source():
    """Exercise real compiler lowering, excluding C undefined division."""
    rows = cases()
    uq = dict(rows['__udivdi3'])
    ur = dict(rows['__umoddi3'])
    sq = dict(rows['__divdi3'])
    sr = dict(rows['__moddi3'])
    # Use a compact representative subset of the full direct-call set.
    eligible = [a for a in uq if a[2:]!=(0,0) and a in sq]
    rng = random.Random(3602)
    selected = eligible[:24] + rng.sample(eligible[24:],72)
    lines = [r"""/* Raw-72 compiler division and remainder lowering. */
typedef unsigned long W;
typedef unsigned long long U;
typedef long long S;
typedef union { U u; S s; struct { W hi, lo; } w; } Pair;
static volatile Pair a,b,out;
volatile unsigned fail_id;
#define NI __attribute__((noinline))
static U NI uq(U x,U y) { return x/y; }
static U NI ur(U x,U y) { return x%y; }
static S NI sq(S x,S y) { return x/y; }
static S NI sr(S x,S y) { return x%y; }
static const W v[][12] = {
"""]
    for args in selected:
        row = args+uq[args]+ur[args]+sq[args]+sr[args]
        lines.append(' {'+', '.join('0%012oUL'%w for w in row)+'},\n')
    lines.append(r"""};
static int same(const W *p)
{
    return out.w.hi==p[0] && out.w.lo==p[1];
}
int main(void)
{
    unsigned i;
    const W *p;
    for (i=0;i<sizeof v/sizeof v[0];++i) {
        p=v[i]; a.w.hi=p[0];a.w.lo=p[1];b.w.hi=p[2];b.w.lo=p[3];
        fail_id=4*i+1;out.u=uq(a.u,b.u);if(!same(p+4))return 1;
        ++fail_id;out.u=ur(a.u,b.u);if(!same(p+6))return 2;
        ++fail_id;out.s=sq(a.s,b.s);if(!same(p+8))return 3;
        ++fail_id;out.s=sr(a.s,b.s);if(!same(p+10))return 4;
    }
    fail_id=0;return 0;
}
""")
    return ''.join(lines)


def raw72_libc(libgcc):
    directory = libgcc.parent
    if directory.parent.name == 'pdp6':
        directory = directory.parent.parent / 'raw72'
    return directory / 'freestanding/libp10c-v2.a'


def raw72_archives(prefix, env):
    """Independent expected paths and decoded archives for static linking."""
    result = {}
    for arch in ('base', 'pdp6'):
        lib = Path(subprocess.check_output([prefix/'bin/pdp10-dec-none-gcc',
            '-march='+arch, '-mlong-long-72bit', '-print-libgcc-file-name'],
            env=env, text=True).strip())
        result[arch] = (lib, {'libgcc':audit.archive(lib),
                            'libc':audit.archive(raw72_libc(lib))})
    return result


def verify(run,archives,symbols,libgcc,name='raw72-div-v36'):
    report = (run/(name+'.report.txt')).read_text()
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
                  (run/(name+'.map')).read_text().splitlines()))
    w = audit.words(run/(name+'.dxr'))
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
    work = Path(tempfile.mkdtemp(prefix='gcc-raw72-div-v36.',dir=tmp))
    active = prepare_script_prefix(work,prefix,'gcc')
    env = dict(os.environ,PDP10_PREFIX=str(active),P10PERF_AAP_V2='1')
    variants = raw72_archives(prefix, env)
    print('Evidence:',work,flush=True)
    print('libgcc', {k:a['libgcc']['sha256'] for k,(_,a) in variants.items()},flush=True)
    rows = cases()
    tasks = [(symbol,cpu,emu) for symbol in rows for cpu,emu in
             (('pdp6','aap'),('pdp6','simh'),('ka10','simh'),('ki10','simh'))]

    def run(task):
        symbol,cpu,emu = task
        libgcc,archives = variants['pdp6' if cpu=='pdp6' else 'base']
        path = work/('-'.join(task))
        path.mkdir()
        src = path/'oracle-v36.s'
        src.write_text(assembly(symbol,rows[symbol]),encoding='ascii')
        run_dir = path/'run'
        with (path/'run.log').open('w') as log:
            proc = subprocess.run([prefix/'bin/p10run','--machine',cpu,
                '--emulator',emu,'--gcc-extra','-mlong-long-72bit','--mode','deposit','--exec-mode','step',
                '--step-limit','6000000','--timeout','90','--workdir',run_dir,
                '--name','raw72-div-v36','--expect','__test_exit=0',
                '--expect','fail_id=0',ROOT/'support/crt0-upstream-v1.s',src],
                env=env,stdout=log,stderr=subprocess.STDOUT)
        if proc.returncode:
            print('FAIL',path,flush=True)
            return False
        verify(run_dir,archives,(symbol,),libgcc)
        print('PASS',symbol,cpu,emu,len(rows[symbol]),'calls',flush=True)
        return True

    results = []
    if args.kind != 'compiler':
        with ThreadPoolExecutor(max_workers=args.jobs) as ex:
            results = list(ex.map(run,tasks))
        print('%d/%d helper configurations; %d calls per backend' %
              (sum(results),len(results),sum(map(len,rows.values()))))

    if args.kind != 'direct':
        src = work/'div-expressions-v36.c'
        src.write_text(c_source(),encoding='ascii')
        configs = (('base','pdp6','aap'),('pdp6','pdp6','aap'),
                   ('pdp6','pdp6','simh'),('ka10','ka10','simh'),
                   ('ki10','ki10','simh'))
        c_tasks = [(arch,cpu,emu,opt) for arch,cpu,emu in configs
                   for opt in ('O0','O1','O2','Os')]

        def run_c(task):
            arch,cpu,emu,opt = task
            libgcc,archives = variants['pdp6' if arch=='pdp6' else 'base']
            path = work/('-'.join(task))
            path.mkdir()
            asm = path/'expressions-v36.s'
            run_dir = path/'run'
            with (path/'run.log').open('w') as log:
                proc = subprocess.run([prefix/'bin/pdp10-dec-none-gcc',
                    '-march='+arch,'-mlong-long-72bit','-'+opt,
                    '-S',src,'-o',asm],env=env,stdout=log,stderr=subprocess.STDOUT)
                if proc.returncode:
                    print('FAIL compile',path,flush=True)
                    return False
                text = asm.read_text(encoding='ascii')
                assert all(symbol in text for symbol in rows)
                proc = subprocess.run([prefix/'bin/p10run','--machine',cpu,
                    '--emulator',emu,'--gcc-extra','-mlong-long-72bit','--gcc-extra','-march='+arch,'--mode','deposit','--exec-mode','step',
                    '--step-limit','6000000','--timeout','90','--workdir',run_dir,
                    '--name','raw72-div-v36','--expect','__test_exit=0',
                    '--expect','fail_id=0',ROOT/'support/crt0-upstream-v1.s',asm],
                    env=env,stdout=log,stderr=subprocess.STDOUT)
            if proc.returncode:
                print('FAIL',path,flush=True)
                return False
            verify(run_dir,archives,rows,libgcc)
            print('PASS compiler',*task,flush=True)
            return True

        with ThreadPoolExecutor(max_workers=args.jobs) as ex:
            c_results = list(ex.map(run_c,c_tasks))
        print('%d/%d compiler configurations; 384 results per configuration' %
              (sum(c_results),len(c_results)))
        results.extend(c_results)
    return int(not all(results))


if __name__=='__main__':
    raise SystemExit(main())
