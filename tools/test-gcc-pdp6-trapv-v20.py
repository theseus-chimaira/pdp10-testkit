#!/usr/bin/env python3
"""Check signed overflow against exact host-integer oracles on PDP-6.

Default: use the installed compiler and libgcc archive. A private cc1
and assembly emitted from the corrected libgcc2.c may be supplied for
pre-installation validation. The test abort records entry before halting;
normal return cannot satisfy an expected overflow result.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SUPPORT = ROOT / 'support'
HELPERS = ('addvsi3', 'subvsi3', 'mulvsi3', 'negvsi2', 'absvsi2',
           'addvdi3', 'subvdi3', 'mulvdi3', 'negvdi2', 'absvdi2')


def cases(bits):
    hi = (1 << (bits - 1)) - 1
    lo = -hi - 1
    absfun = '__builtin_abs' if bits == 36 else '__builtin_llabs'
    for name, a, b in (('add', hi - 1, 1), ('add', lo + 1, -1),
                       ('add', hi, 1), ('add', lo, -1),
                       ('sub', lo, lo), ('sub', -1, lo),
                       ('sub', hi, -1), ('sub', lo, 1), ('sub', 0, lo),
                       ('mul', hi, 1), ('mul', lo, 1), ('mul', 0, lo),
                       ('mul', -17, 19), ('mul', -17, -19),
                       ('mul', lo, -1), ('mul', lo, lo),
                       ('mul', hi, hi), ('mul', hi, -2),
                       ('mul', 1 << (bits - 3), 9),
                       ('mul', lo, 2)):
        op = {'add': '+', 'sub': '-', 'mul': '*'}[name]
        result = {'add': a + b, 'sub': a - b, 'mul': a * b}[name]
        yield name, a, b, 'x %s y' % op, not lo <= result <= hi, result
    for name, expression, value in (('neg', '-x', hi), ('neg', '-x', lo),
                                    ('abs', absfun + '(x)', -17),
                                    ('abs', absfun + '(x)', lo)):
        result = -value if name == 'neg' else abs(value)
        yield name, value, 0, expression, not lo <= result <= hi, result
    for name, expression, a in (('preinc', '++x', hi), ('predec', '--x', lo),
                                ('postinc', 'x++', hi), ('postdec', 'x--', lo),
                                ('preinc', '++x', 17), ('predec', '--x', -17),
                                ('postinc', 'x++', 17), ('postdec', 'x--', -17)):
        result = a if name.startswith('post') else a + (1 if name.endswith('inc') else -1)
        yield name, a, 0, expression, a == hi or a == lo, result
        yield 'mem-' + name, a, 0, expression.replace('x', '(*p)'), a == hi or a == lo, result
    yield 'reassociate', hi, 1, '(x + y) - y', True, 0
    yield 'cancel-negate', lo, lo, 'x + (-y)', True, 0
    yield 'cancel-product', hi, 2, '(x * y) * 0', True, 0
    for name, expression, a, b in (('discard-add', 'x + y', hi, 1),
                                    ('discard-sub', 'x - y', lo, 1),
                                    ('discard-mul', 'x * y', hi, hi),
                                    ('discard-neg', '-x', lo, 0),
                                    ('discard-abs', absfun + '(x)', lo, 0)):
        yield name, a, b, expression, True, 0


def literal(value, bits):
    suffix = 'LL' if bits in (71, 72) else ''
    if value == -(1 << (bits - 1)):
        return '(-%d%s - 1%s)' % (-value - 1, suffix, suffix)
    return '%d%s' % (value, suffix)


def source(bits, case):
    name, a, b, expr, trap, result = case
    typename = 'long long' if bits in (71, 72) else 'int'
    if name.startswith('discard-'):
        body = '(void)(%s); return 0;' % expr
    else:
        body = 'return %s;' % expr
    expected = '1' if trap else 'got != %s' % literal(result, bits)
    if name.startswith('mem-'):
        if not trap:
            after = a + (1 if name.endswith('inc') else -1)
            expected += ' || a != %s' % literal(after, bits)
        return ('typedef %s number;\n'
                'volatile int __test_exit, trap_seen;\n'
                'volatile number a = %s;\n'
                'static number __attribute__((noinline)) evaluate(volatile number *p)\n'
                '{ %s }\n'
                'int main(void) { number got = evaluate(&a); return %s; }\n'
                % (typename, literal(a, bits), body, expected))
    return ('typedef %s number;\n'
            'volatile int __test_exit, trap_seen;\n'
            'volatile number a = %s, b = %s;\n'
            'static number __attribute__((noinline)) evaluate(number x, number y)\n'
            '{ %s }\n'
            'int main(void) { number got = evaluate(a,b); return %s; }\n'
            % (typename, literal(a, bits), literal(b, bits), body, expected))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cc1-directory', type=Path)
    parser.add_argument('--helpers', type=Path)
    parser.add_argument('--jobs', type=int, default=8)
    args = parser.parse_args()
    prefix = Path(os.environ['PDP10_PREFIX'])
    gcc = prefix / 'bin/pdp10-dec-none-gcc'
    runner = prefix / 'bin/p10run'
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='gcc-pdp6-trapv-v20.', dir=tmp))
    print('Evidence:', work, flush=True)
    abort = work / 'abort-oracle-v20.s'
    abort.write_text('.text\n.globl abort\nabort:\n movei 1,1\n'
                     ' movem 1,trap_seen\n setzm __test_exit\n jrst 4,0\n',
                     encoding='ascii')
    options = ['-B' + str(args.cc1_directory.resolve()) + '/'] if args.cc1_directory else []
    env = dict(os.environ, PDP10_PREFIX=str(prefix),
               PATH=str(prefix / 'bin') + os.pathsep + os.environ['PATH'])
    tasks = []
    for bits in (36, 71):
        for i, case in enumerate(cases(bits)):
            tag = '%d-%02d-%s' % (bits, i, case[0])
            src = work / (tag + '-v20.c')
            src.write_text(source(bits, case), encoding='ascii')
            for cpu in ('base', 'pdp6'):
                for opt in ('O0', 'O1', 'O2', 'Os'):
                    tasks.append((src, case[4], cpu, opt))

    def run(task):
        src, trap, cpu, opt = task
        name = '%s-%s-%s' % (src.stem, cpu, opt)
        path = work / name
        path.mkdir()
        asm = path / 'test-v20.s'
        log = path / 'test-v20.log'
        try:
            with log.open('w') as out:
                subprocess.run([gcc, *options, '-march=' + cpu, '-' + opt,
                                '-mlong-long-71bit', '-ftrapv', '-S', src,
                                '-o', asm], env=env, stdout=out,
                               stderr=subprocess.STDOUT, timeout=30, check=True)
                helpers = []
                if args.helpers:
                    text = asm.read_text(encoding='ascii')
                    helpers = [args.helpers / (h + '.s') for h in HELPERS
                               if re.search(r'\b__' + h + r'\b', text)]
                result = subprocess.run([runner, '--machine', 'pdp6',
                                         '--emulator', 'aap', '--mode', 'deposit',
                                         '--exec-mode', 'step', '--step-limit', '2000000',
                                         '--timeout', '18', '--workdir', path / 'run',
                                         '--name', 'trap-v20', '--expect', '__test_exit=0',
                                         '--expect', 'trap_seen=' + str(int(trap)),
                                         SUPPORT / 'crt0.s', asm, *helpers, abort],
                                        env=env, stdout=out, stderr=subprocess.STDOUT,
                                        timeout=40)
                ok = result.returncode == 0
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            ok = False
        if not ok:
            print('FAIL', name, log, flush=True)
        return ok

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(run, tasks))
    print('%d/%d PASS' % (sum(results), len(results)), flush=True)
    return 0 if all(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
