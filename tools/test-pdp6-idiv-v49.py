#!/usr/bin/env python3
"""Check Type 166 IDIV's minimum-dividend setup and destination stores.

DEC F-67 (166), vol. 2, figures 4-12 and 6-25: DST0--DST10B
lose the sign-only minimum dividend. The MIN/-1 exception below
is the existing AAP overflow policy, not a physical hardware claim.
Ordinary signed division, zero divisors and all four store modes
are checked independently of compiler lowering.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

MIN = -(1 << 35)
MAX = (1 << 35) - 1
MASK = (1 << 36) - 1
SENTINEL = 0o12345
FORMS = ('idiv', 'idivi', 'idivm', 'idivb')
VECTORS = (
    (MIN, 0), (MIN, 1), (MIN, 2), (MIN, 3), (MIN, 0o777777),
    (MIN, -1), (MIN, -2), (MIN, MIN), (MIN, MAX),
    (MIN + 1, 2), (MIN + 1, -1), (MIN + 1, -2),
    (MAX, -1), (-7, 3), (-7, -3), (7, -3), (7, 3),
    (0, 0), (0, 1), (7, 0), (-7, 0),
)


def expected(form, a, b):
    overflow = b == 0 or (a == MIN and b == -1)
    q = r = 0
    if not overflow and a != MIN:
        q = abs(a) // abs(b)
        if (a < 0) != (b < 0):
            q = -q
        r = a - q * b
    return (a if overflow or form == 'idivm' else q,
            SENTINEL if overflow or form == 'idivm' else r,
            b if overflow or form in ('idiv', 'idivi') else q,
            0o400000 if overflow else 0)


def fixture(work, form):
    vectors = [v for v in VECTORS if form != 'idivi' or 0 <= v[1] <= 0o777777]
    text = ['.text', '.globl __start']
    data = ['.data']
    checks = []
    for i, (a, b) in enumerate(vectors):
        names = [name + str(i) for name in ('ac', 'rem', 'mem', 'flag')]
        text.extend('.globl ' + name for name in names)
        data.extend(('a%d: .word 0%012o' % (i, a & MASK),
                     'b%d: .word 0%012o' % (i, b & MASK)))
        data.extend(name + ': .word -1' for name in names)
        checks.extend('%s=%o' % (name, value & MASK)
                      for name, value in zip(names, expected(form, a, b)))
    text.append('__start:')
    for i, (_, b) in enumerate(vectors):
        operand = '0%o' % b if form == 'idivi' else 'b%d' % i
        text.extend(('    jfcl 17,.+1', '    move 1,a%d' % i,
                     '    movei 2,0%o' % SENTINEL, '    %s 1,%s' % (form, operand),
                     '    movem 1,ac%d' % i, '    movem 2,rem%d' % i,
                     '    move 4,b%d' % i, '    movem 4,mem%d' % i,
                     '    jsp 3,.+1', '    hlrz 3,3', '    andi 3,0400000',
                     '    movem 3,flag%d' % i))
    text.append('    jrst 4,0')
    src = work / (form + '.s')
    src.write_text('\n'.join(text + data) + '\n', encoding='ascii')
    return src, checks, len(vectors)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--backend', choices=('both', 'aap', 'simh'), default='both')
    args = ap.parse_args()
    prefix = Path(os.environ['PDP10_PREFIX'])
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='pdp6-idiv-test-v49.', dir=tmp))
    print('Evidence:', work, flush=True)
    backends = ('aap', 'simh') if args.backend == 'both' else (args.backend,)
    total = 0
    failures = 0
    for form in FORMS:
        src, checks, count = fixture(work, form)
        images = []
        for backend in backends:
            out = work / (form + '-' + backend)
            cmd = [prefix/'bin/p10run', '--machine', 'pdp6', '--emulator', backend,
                   '--mode', 'deposit', '--exec-mode', 'step', '--step-limit', '1000',
                   '--timeout', '30', '--workdir', out, '--name', 'guest']
            for check in checks:
                cmd.extend(('--expect', check))
            result = subprocess.run([*cmd, src], capture_output=True, text=True, timeout=60)
            (work / (out.name + '.log')).write_text(result.stdout + result.stderr)
            report = (out/'guest.report.txt').read_text() if (out/'guest.report.txt').exists() else ''
            ok = result.returncode == 0 and 'result=PASS\n' in report
            if backend == 'aap':
                ok = ok and 'termination=HALT\n' in report
            else:
                ok = ok and 'HALT instruction, PC: 000000' in report
            print(out.name, 'PASS' if ok else 'FAIL', count, 'vectors', flush=True)
            if not ok:
                failures += 1
            else:
                total += count
                images.append((out/'guest.dxr').read_bytes())
        if len(images) == 2:
            assert images[0] == images[1], form
    print('Passed %d operand/store-mode cases; %d failing configurations' % (total, failures))
    return bool(failures)


if __name__ == '__main__':
    raise SystemExit(main())
