#!/usr/bin/env python3
"""Verify GCC full-width pair shifts against independent host integers.

This test is deliberately compiled with the nondefault 72-bit ABI.
No wide arithmetic runtime helpers are needed: both physical result
words are checked after each shift or rotation.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MASK = (1 << 72) - 1
LOW = (1 << 36) - 1


def pair(x):
    return (x & MASK) >> 36, x & LOW


def source():
    s = r'''volatile unsigned fail_id, __test_exit;
typedef unsigned long W;
typedef unsigned long long U;
typedef long long S;
typedef union { U u; S s; struct { W hi, lo; } w; } Pair;
static volatile Pair in, out;
static volatile unsigned count;
#define NOINLINE __attribute__((noinline))
static U NOINLINE left(U x,unsigned n) { return x<<n; }
static U NOINLINE right(U x,unsigned n) { return x>>n; }
static S NOINLINE aright(S x,unsigned n) { return x>>n; }
static U NOINLINE rotl(U x,unsigned n) { return (x<<n)|(x>>(72-n)); }
static U NOINLINE rotr(U x,unsigned n) { return (x>>n)|(x<<(72-n)); }
'''
    for name, kind, expr in (('leftc', 'U', 'x<<%d'),
                             ('rightc', 'U', 'x>>%d'),
                             ('arightc', 'S', 'x>>%d')):
        s += '%s NOINLINE %s(%s x,unsigned n) { switch(n) {\n' % (kind, name, kind)
        for n in range(72):
            s += 'case %d: return %s;\n' % (n, expr % n)
        s += 'default: return x; } }\n'
    s += 'static const W v[][13]={\n'
    for x in (0x3456789abcdef123, (1 << 71) | 0x123456789ab,
              MASK, 1 << 71, 1):
        signed = x - (1 << 72) if x & (1 << 71) else x
        for n in range(72):
            row = (*pair(x), n, *pair(x << n), *pair(x >> n),
                   *pair(signed >> n), *pair((x << n) | (x >> (72-n))),
                   *pair((x >> n) | (x << (72-n))))
            s += ' {' + ', '.join('0%012oUL' % w for w in row) + '},\n'
    return s + r'''};
static int same(const W *p) {return out.w.hi==p[0] && out.w.lo==p[1];}
int main(void) {
 unsigned i,n; const W *p;
 for(i=0;i<sizeof v/sizeof v[0];++i) {
  p=v[i]; count=p[2]; n=count; in.w.hi=p[0];in.w.lo=p[1];
  fail_id=8*i+1;out.u=left(in.u,n);if(!same(p+3))return 1;
  ++fail_id;out.u=right(in.u,n);if(!same(p+5))return 2;
  ++fail_id;out.s=aright(in.s,n);if(!same(p+7))return 3;
  ++fail_id;out.u=leftc(in.u,n);if(!same(p+3))return 4;
  ++fail_id;out.u=rightc(in.u,n);if(!same(p+5))return 5;
  ++fail_id;out.s=arightc(in.s,n);if(!same(p+7))return 6;
  if(n){++fail_id;out.u=rotl(in.u,n);if(!same(p+9))return 7;
        ++fail_id;out.u=rotr(in.u,n);if(!same(p+11))return 8;}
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
    work = Path(tempfile.mkdtemp(prefix='gcc-shift72-v24.', dir=tmp))
    print('Evidence:', work, flush=True)
    src = work / 'shift72-v24.c'
    src.write_text(source(), encoding='ascii')
    support = ROOT / 'support'
    configs = (('base', 'pdp6', 'aap'), ('pdp6', 'pdp6', 'aap'),
               ('pdp6', 'pdp6', 'simh'), ('ka10', 'ka10', 'simh'),
               ('ki10', 'ki10', 'simh'))
    tasks = [(arch, cpu, emu, opt) for arch, cpu, emu in configs
             for opt in ('O0', 'O1', 'O2', 'Os')]

    def run(task):
        arch, cpu, emu, opt = task
        path = work / ('%s-%s-%s-v24' % (arch, emu, opt))
        path.mkdir()
        asm = path / 'test-v24.s'
        log = path / 'test-v24.log'
        with log.open('w') as out:
            try:
                subprocess.run([prefix / 'bin/pdp10-dec-none-gcc',
                                '-march='+arch, '-mlong-long-72bit', '-'+opt,
                                '-S', src, '-o', asm], stdout=out,
                               stderr=subprocess.STDOUT, timeout=30, check=True)
                subprocess.run([prefix / 'bin/p10run', '--machine', cpu,
                                '--emulator', emu, '--gcc-extra', '-mlong-long-72bit', '--mode', 'deposit',
                                '--exec-mode', 'step', '--step-limit', '10000000',
                                '--timeout', '30', '--workdir', path / 'run',
                                '--name', 'shift72-v24', '--expect', '__test_exit=0',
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
    print('%d/%d configurations PASS; 2870 result checks per configuration'
          % (sum(results), len(results)), flush=True)
    return 0 if all(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
