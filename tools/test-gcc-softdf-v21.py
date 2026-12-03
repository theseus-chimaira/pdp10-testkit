#!/usr/bin/env python3
"""Exact rational and calling-convention oracle for GCC software D format.

Use the selected compiler's libgcc archive through ordinary linking.
Raw operand words avoid dependence on either C constant folding or
the compiler's own floating-point conversions. Only canonical,
normalized, in-range values and zero are part of this oracle.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import os
from pathlib import Path
import random
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SIGN = 1 << 35
NORM = 1 << 61
LIMIT = 1 << 62


def encode(value):
    if not value:
        return 0, 0
    negative = value < 0
    value = abs(value)
    exp = 128
    while value >= 1:
        value /= 2
        exp += 1
    while value < Fraction(1, 2):
        value *= 2
        exp -= 1
    mantissa = round(value * LIMIT)
    if mantissa == LIMIT:
        mantissa >>= 1
        exp += 1
    if not 1 <= exp <= 255:
        return None
    bits = (exp << 62) | mantissa
    if negative:
        bits = (-bits) % (1 << 71)
    hi, lo = divmod(bits, SIGN)
    return hi, lo | (hi & SIGN)


def value(mantissa, exp=129, negative=False):
    return Fraction(-mantissa if negative else mantissa, LIMIT) * Fraction(2)**(exp-128)


def cases():
    rng = random.Random(1662101)
    edge = [Fraction(0), value(NORM), value(NORM + 1), value(NORM + 2),
            value(LIMIT - 1), value(NORM, 1), value(NORM, 255),
            value(NORM, 40), value(LIMIT - 1, 210),
            value(NORM, negative=True), value(LIMIT - 1, negative=True)]
    pairs = [(a, b) for a in edge for b in edge]
    for _ in range(256):
        pairs.append(tuple(value(rng.randrange(NORM, LIMIT),
                                 rng.randrange(1, 256), rng.randrange(2))
                           for _ in range(2)))
    # Construct exact product halfway cases for both normalization
    # shifts, with even/odd retained low bits and adjacent sticky cases.
    for a, b in ((NORM + (1 << 30), NORM + (1 << 30)),
                 (NORM + (1 << 30), NORM + 3 * (1 << 30)),
                 (3 << 60, (3 << 60) + 2),
                 (3 << 60, (3 << 60) + 6)):
        for offset in (-1, 0, 1):
            for sa in (False, True):
                for sb in (False, True):
                    pairs.append((value(a, negative=sa),
                                  value(b + offset, negative=sb)))
    # Exercise limb carries and quotient transitions across all three
    # 18-bit boundaries without relying on random coverage alone.
    for shift in (18, 36, 54):
        for offset in (-1, 0, 1):
            a = value(NORM + (1 << shift) + offset)
            b = value(LIMIT - (1 << shift) + offset)
            pairs += [(a, b), (b, a), (-a, b), (a, -b)]
    for a, b in pairs:
        aw, bw = encode(a), encode(b)
        assert aw is not None and bw is not None
        for op, result in (('mul', a*b), ('div', a/b if b else None)):
            if result is None:
                continue
            words = encode(result)
            if words is not None:
                yield op, (*aw, *bw, *words)


def assembly(rows):
    asm = ['.text', '.globl main,fail_id', 'main:',
           ' movem 17,saved_sp', ' movei 15,cases']
    for ac in (0o10, 0o11, 0o12, 0o13, 0o14, 0o16):
        asm.append(' movei %o,0%o' % (ac, 0o700 + ac))
    asm += ['loop:', ' aos fail_id', ' movem 15,cursor',
            ' move 7,0(15)', ' move 1,1(15)', ' move 2,2(15)',
            ' move 3,3(15)', ' move 4,4(15)', ' pushj 17,0(7)',
            ' movem 1,observed_hi', ' movem 2,observed_lo',
            ' came 17,saved_sp', ' jrst failed',
            ' came 15,cursor', ' jrst failed',
            ' came 1,5(15)', ' jrst failed',
            ' came 2,6(15)', ' jrst failed']
    for ac in (0o10, 0o11, 0o12, 0o13, 0o14, 0o16):
        asm += [' caie %o,0%o' % (ac, 0o700 + ac), ' jrst failed']
    asm += [' addi 15,7', ' caie 15,cases_end', ' jrst loop',
            ' setzm fail_id', ' setz 1,', ' popj 17,',
            'failed:', ' movei 1,1', ' popj 17,', '.data',
            '.globl observed_hi,observed_lo', 'fail_id: .word 0',
            'observed_hi: .word 0', 'observed_lo: .word 0',
            'saved_sp: .word 0', 'cursor: .word 0', 'cases:']
    for op, words in rows:
        asm += ['.word __%sdf3' % op]
        asm += ['.word 0%012o' % word for word in words]
    asm += ['cases_end:']
    return '\n'.join(asm) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', type=int, default=4)
    args = parser.parse_args()
    prefix = Path(os.environ['PDP10_PREFIX'])
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='gcc-softdf-v21.', dir=tmp))
    print('Evidence:', work, flush=True)
    rows = list(cases())
    support = ROOT / 'support'
    sources = []
    for start in range(0, len(rows), 64):
        src = work / ('cases-%04d-v21.s' % start)
        src.write_text(assembly(rows[start:start+64]), encoding='ascii')
        sources.append(src)
    configs = (('pdp6', 'aap'), ('pdp6', 'simh'), ('ka10', 'simh'))
    tasks = [(src, cpu, emulator) for cpu, emulator in configs for src in sources]

    def run(task):
        src, cpu, emulator = task
        path = work / ('%s-%s-%s' % (cpu, emulator, src.stem))
        path.mkdir()
        log = path / 'test-v21.log'
        with log.open('w') as out:
            result = subprocess.run([prefix / 'bin/p10run', '--machine', cpu,
                                     '--emulator', emulator, '--mode', 'deposit',
                                     '--exec-mode', 'step', '--step-limit', '10000000',
                                     '--timeout', '45', '--workdir', path / 'run',
                                     '--name', 'softdf-v21', '--expect', '__test_exit=0',
                                     '--expect', 'fail_id=0', '--examine', 'observed_hi',
                                     '--examine', 'observed_lo',
                                     support / 'crt0-upstream-v1.s', src,
                                     support / 'exit-v1.s', support / 'abort-v1.s'],
                                    stdout=out, stderr=subprocess.STDOUT, timeout=60)
        if result.returncode:
            print('FAIL', log, flush=True)
        return result.returncode == 0

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(run, tasks))
    print('%d/%d batches PASS; %d exact cases per backend' %
          (sum(results), len(results), len(rows)), flush=True)
    return 0 if all(results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
