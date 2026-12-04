#!/usr/bin/env python3
"""Verify raw-72 integer arithmetic against independent host integers.

No wide runtime helper is required by these expressions. Check all
physical result words, including minimum-value MUL corner cases.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
import random
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MASK = (1 << 72) - 1
LOW = (1 << 36) - 1


def pair(x):
    return (x & MASK) >> 36, x & LOW


def source():
    head = r'''/* Raw 72-bit pair operations, with independent host word oracles. */
typedef unsigned long W;
typedef unsigned long long U;
typedef long long S;
typedef union { U u; S s; struct { W hi, lo; } w; } Pair;
volatile unsigned fail_id, __test_exit;
static volatile Pair a,b,out;
#define NI __attribute__((noinline))
static U NI add(U x,U y) { return x+y; }
static U NI sub(U x,U y) { return x-y; }
static U NI mul(U x,U y) { return x*y; }
static U NI neg(U x) { return -x; }
static unsigned NI cmp(S x,S y) { return x<y; }
static unsigned NI ucmp(U x,U y) { return x<y; }
static U NI memsub(U x) {return x-b.u;}
static U NI memneg(void) {return -b.u;}
static const W v[][14] = {
'''
    values = (0, 1, 2, (1<<35)-1, 1<<35, (1<<36)-1,
              1<<36, (1<<36)+1, 1<<71, (1<<71)-1,
              MASK-1, MASK, 0o525252525252252525252525)
    rng = random.Random(3501)
    rows = [(a,b) for a in values for b in values]
    rows.extend((rng.getrandbits(72),rng.getrandbits(72))
                for _ in range(128))
    rng = random.Random(3502)
    for _ in range(32):
        a = (rng.getrandbits(36)<<36)|(1<<35)
        b = rng.getrandbits(72)
        rows.extend(((a,b),(b,a),((1<<71)|rng.getrandbits(36),b),
                     (b,(1<<71)|rng.getrandbits(36))))

    def signed(n):
        return n-(1<<72) if n & (1<<71) else n

    lines = []
    for a,b in rows:
        a &= MASK
        b &= MASK
        row = (*pair(a),*pair(b),*pair(a+b),*pair(a-b),*pair(a*b),
               *pair(-b),int(signed(a)<signed(b)),int(a<b))
        lines.append(' {'+', '.join('0%012oUL'%x for x in row)+'},\n')
    assert len(rows)==425
    return head+''.join(lines)+r'''};
static int same(const W *p) {return out.w.hi==p[0] && out.w.lo==p[1];}
int main(void)
{
 unsigned i;
 const W *p;
 for(i=0;i<sizeof v/sizeof v[0];++i) {
  p=v[i];a.w.hi=p[0];a.w.lo=p[1];b.w.hi=p[2];b.w.lo=p[3];
  fail_id=8*i+1;out.u=add(a.u,b.u);if(!same(p+4))return 1;
  ++fail_id;out.u=sub(a.u,b.u);if(!same(p+6))return 2;
  ++fail_id;out.u=mul(a.u,b.u);if(!same(p+8))return 3;
  ++fail_id;out.u=neg(b.u);if(!same(p+10))return 4;
  ++fail_id;if(cmp(a.s,b.s)!=p[12])return 5;
  ++fail_id;if(ucmp(a.u,b.u)!=p[13])return 6;
  ++fail_id;out.u=memsub(a.u);if(!same(p+6))return 7;
  ++fail_id;out.u=memneg();if(!same(p+10))return 8;
 }
 fail_id=0;return 0;
}
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', type=int, default=4)
    args = parser.parse_args()
    prefix = Path(os.environ['PDP10_PREFIX'])
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='gcc-arith72-v35.', dir=tmp))
    print('Evidence:', work, flush=True)
    src = work / 'arith72-v35.c'
    src.write_text(source(), encoding='ascii')
    support = ROOT / 'support'
    configs = (('base', 'pdp6', 'aap'), ('pdp6', 'pdp6', 'aap'),
               ('pdp6', 'pdp6', 'simh'), ('ka10', 'ka10', 'simh'),
               ('ki10', 'ki10', 'simh'))
    tasks = [(arch, cpu, emu, opt) for arch, cpu, emu in configs
             for opt in ('O0', 'O1', 'O2', 'Os')]

    def run(task):
        arch, cpu, emu, opt = task
        path = work / ('%s-%s-%s-v35' % (arch, emu, opt))
        path.mkdir()
        asm = path / 'test-v35.s'
        log = path / 'test-v35.log'
        with log.open('w') as out:
            try:
                subprocess.run([prefix / 'bin/pdp10-dec-none-gcc',
                                '-march='+arch, '-mlong-long-72bit', '-'+opt,
                                '-S', src, '-o', asm], stdout=out,
                               stderr=subprocess.STDOUT, timeout=30, check=True)
                text = asm.read_text(encoding='ascii')
                if any('__'+n in text for n in ('adddi3','subdi3','muldi3',
                       'negdi2','cmpdi2','ucmpdi2')):
                    print('Unexpected wide runtime helper', asm, flush=True)
                    return False
                subprocess.run([prefix / 'bin/p10run', '--machine', cpu,
                                '--emulator', emu, '--gcc-extra', '-mlong-long-72bit', '--mode', 'deposit',
                                '--exec-mode', 'step', '--step-limit', '10000000',
                                '--timeout', '30', '--workdir', path / 'run',
                                '--name', 'arith72-v35', '--expect', '__test_exit=0',
                                '--expect', 'fail_id=0', support / 'crt0.s', asm,
                                support / 'exit-v1.s', support / 'abort-v1.s'],
                               stdout=out, stderr=subprocess.STDOUT,
                               timeout=45, check=True)
                return True
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                print('FAIL', log, flush=True)
                return False

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(run, tasks))
    print('%d/%d configurations PASS; 3400 result checks per configuration'
          % (sum(results), len(results)), flush=True)
    return 0 if all(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
