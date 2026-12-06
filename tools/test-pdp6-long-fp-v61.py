#!/usr/bin/env python3
"""Type 166 long floating result diagnostic, Task F1.

Check actual AC/AC+1 and JSP flag snapshots from identical linked images.
The rational oracle deliberately covers exact unrounded add/sub,
positive unrounded multiply/divide and explicit normalization witnesses.
The separate signed fixed-point add/sub model covers the Type 166
alignment and normalization-return path, including its nonideal rounding.
The full cross-emulator comparison is diagnostic; disagreement is failure
unless --report-only is requested. No arbitrary MQ word is assumed to be
a canonical double continuation.
"""
import argparse
from fractions import Fraction
import os
from pathlib import Path
import re
import subprocess
import tempfile

MASK = (1 << 36) - 1
SIGN = 1 << 35
UNIT = 1 << 27
ONE = 0o201400000000
HALF = 0o200400000000
THREE = 0o202600000000
SMALL = 0o146400000000  # 2**-27: half a single-precision ULP at 1.
VECTORS = (
    ('one', ONE, ONE), ('half', ONE, HALF),
    ('cancel', ONE, (-ONE) & MASK), ('low', ONE, SMALL),
    ('neg', (-ONE) & MASK, HALF), ('prod', ONE + 1, ONE + 1),
    ('third', ONE, THREE), ('zero', ONE, 0),
)
OPS = ('fadl', 'fsbl', 'fmpl', 'fdvl', 'fadrl', 'fsbrl', 'fmprl', 'fdvrl')
SEEDS = (0, 0o123456701234)


def pow2(e):
    return Fraction(2) ** e


def decode(w):
    exponent = (w >> 27) & 255
    mantissa = w & (UNIT - 1)
    if w & SIGN:
        exponent = 255 - exponent
        mantissa -= UNIT
    return Fraction(mantissa, UNIT) * pow2(exponent - 128)


def split_exact(v):
    """Normalize exact rational, then split a signed fraction at bit 27."""
    if not v:
        return 0, 0
    e = 0
    f = v
    while abs(f) >= 1:
        f /= 2
        e += 1
    while abs(f) < Fraction(1, 2):
        f *= 2
        e -= 1
    scaled = f * UNIT
    hi = scaled.numerator // scaled.denominator
    lo = int((scaled - hi) * SIGN)
    exp = e + 128
    assert 0 <= exp <= 255 and -UNIT < hi < UNIT
    word = ((SIGN if v < 0 else 0) | ((255-exp if v < 0 else exp) << 27)
            | (hi & (UNIT-1)))
    return word, lo | (SIGN if v < 0 else 0)


def signed_fraction(w):
    e = (w >> 27) & 255
    f = w & (UNIT-1)
    if w & SIGN:
        e = 255-e
        f -= UNIT
    return e, f


def addsub_model(a, b, subtract, rounded):
    """Independent signed fixed-point FAT/EMNF model.

    DEC F-67 vol. 2, figures 6-7, 6-22, 6-27; the existing v1
    price oracle validates the individual alignment and NRT stages.
    Represent AR:MQ as one signed integer with 35 low fraction bits
    rather than emulate the separate SIMH register operations.
    """
    if subtract:
        b = (-b) & MASK
    e, x = signed_fraction(a)
    f, y = signed_fraction(b)
    if e < f:
        e,f,x,y = f,e,y,x
    gap = e-f
    n = (x << 35) + ((y << 35) >> gap if gap <= 63 else 0)
    did_round = False
    while True:
        n >>= 1
        e += 1
        hi = n >> 35
        if hi == 0 and not (n & (SIGN >> 1)):
            return 0,n & (SIGN-1),0
        while (hi & (UNIT-1)) != UNIT//2 and bool(hi & (UNIT//2)) == (hi < 0):
            n <<= 1
            e -= 1
            hi = n >> 35
        if not 0 <= e <= 255:
            return None,None,None
        if rounded and not did_round and n & (SIGN>>1):
            n += SIGN
            did_round = True
            continue
        return ((SIGN if hi < 0 else 0) | ((255-e if hi < 0 else e)<<27)
                | (hi & (UNIT-1))), ((n & (SIGN-1)) | (SIGN if hi < 0 else 0)), 0


def oracle(op, a, b, seed):
    """Return independently justified (high, low, flags); None = unpriced.

    A None field is outside the oracle domain, not an accepted value.
    FMPL residual sign-extension and FDVL remainder are not a generic
    fractional continuation; avoid claiming an ideal double quotient.
    """
    x, y = decode(a), decode(b)
    if op in ('fadl', 'fsbl'):
        h, l = split_exact(x+y if op == 'fadl' else x-y)
        return h, l, 0
    if op in ('fadrl','fsbrl'):
        return addsub_model(a,b,op == 'fsbrl',True)
    if op == 'fmpl' and x >= 0 and y >= 0:
        h, l = split_exact(x*y)
        return h, l, 0
    if op == 'fmpl' and a == ONE and b == ((-ONE) & MASK):
        # 27 multiply shifts leave eight E sign-extension bits in MQ;
        # one normalization left shift yields 510, not fraction payload.
        h, l = split_exact(x*y)
        return h, l | (255 << 1), 0
    if op in ('fdvl', 'fdvrl') and not b:
        # Type 166 divide failure leaves the input pair and sets overflow.
        return a, seed, 0o400000
    if op == 'fdvl' and b:
        h, _ = split_exact(x/y)
        return h, None, 0
    return None, None, None


def rounded_vectors():
    # Nontrivial mantissas and both operand signs across alignment and
    # rounding boundaries. Include large separations at which Type 166
    # discards the smaller operand.
    for gap in (0, 1, 25, 26, 27, 28, 62, 63, 64, 65, 127):
        for sa in (1, -1):
            for sb in (1, -1):
                a = ((ONE+1)*sa) & MASK
                b = ((((129-gap)<<27) | ((UNIT>>1)+3))*sb) & MASK
                yield 'gap%d_%d_%d' % (gap,sa,sb), a, b


def fixture(work, vectors=VECTORS, ops=OPS, seeds=SEEDS):
    text = ['.text', '.globl __start']
    data = ['.data']
    cases = []
    labels = []
    for j, (_, a, b) in enumerate(vectors):
        data.extend(('a%d: .word 0%012o' % (j, a), 'b%d: .word 0%012o' % (j, b)))
    for i, op in enumerate(ops):
        for j, (name, a, b) in enumerate(vectors):
            for k, seed in enumerate(seeds):
                names = tuple('%s%d_%d_%d' % (p, i, j, k) for p in 'hlf')
                cases.append((op, name, a, b, seed, names))
                labels.extend(names)
                text.extend('.globl '+n for n in names)
                data.extend(n+': .word 0' for n in names)
    text.append('__start:')
    for i, op in enumerate(ops):
        for j, _ in enumerate(vectors):
            for k, seed in enumerate(seeds):
                text.extend((' jfcl 17,.+1', ' move 1,a%d' % j,
                             ' move 2,[0%012o]' % seed, ' %s 1,b%d' % (op,j),
                             ' movem 1,h%d_%d_%d' % (i,j,k),
                             ' movem 2,l%d_%d_%d' % (i,j,k), ' jsp 3,.+1',
                             ' hlrz 3,3', ' movem 3,f%d_%d_%d' % (i,j,k)))
    text.append(' jrst 4,0')
    src = work/'probe-v61.s'
    src.write_text('\n'.join(text+data)+'\n', encoding='ascii')
    return src, cases, labels


def run(work, src, labels, backend, prefix):
    out = work/backend
    cmd = [prefix/'bin/p10run', '--machine', 'pdp6', '--emulator', backend,
           '--mode', 'deposit', '--exec-mode', 'step', '--step-limit', '3000',
           '--timeout', '40', '--workdir', out, '--name', 'guest']
    for label in labels:
        cmd.extend(('--examine', label))
    p = subprocess.run([*cmd, src], capture_output=True, text=True, timeout=60)
    (work/(backend+'.log')).write_text(p.stdout+p.stderr)
    if p.returncode:
        raise RuntimeError('%s failed: %s' % (backend, p.stderr))
    report = (out/'guest.report.txt').read_text()
    raw = (out/'guest.out').read_text()
    assert 'result=PASS\n' in report
    if backend == 'aap':
        assert 'termination=HALT\n' in report
        found = [(int(i), int(v,8)) for i,v in re.findall(
            r'P10RUN_WORD_V1 (\d+) [0-7]+ ([0-7]+)', raw)]
        assert len(found) == len(labels) and set(i for i,_ in found) == set(range(len(labels)))
        words = {labels[i]:v for i,v in found}
    else:
        assert 'HALT instruction, PC: 000000' in report
        found = re.findall(r'__P10RUN_EXAMINE__ (\w+) [0-7]+\n[0-7]+:\s*([0-7]+)',raw)
        assert len(found) == len(labels) and set(n for n,_ in found) == set(labels)
        words = {n:int(v,8) for n,v in found}
    return words, (out/'guest.dxr').read_bytes()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--report-only', action='store_true')
    ap.add_argument('--rounded-sweep', action='store_true',
                    help='compare rounded long add/sub across exponent gaps and signs')
    args = ap.parse_args()
    prefix = Path(os.environ['PDP10_PREFIX'])
    tmp = Path(os.environ.get('TMPDIR') or Path.home()/'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='pdp6-long-fp-v61.',dir=tmp))
    print('Evidence:',work,flush=True)
    if args.rounded_sweep:
        src,cases,labels = fixture(work, tuple(rounded_vectors()),
                                   ('fadrl','fsbrl'), (0,))
    else:
        src,cases,labels = fixture(work)
    aap,ai = run(work,src,labels,'aap',prefix)
    simh,si = run(work,src,labels,'simh',prefix)
    assert ai == si, 'linked image mismatch'
    counts = {'aap':[0,0], 'simh':[0,0]}
    unequal = 0
    rows = ['opcode\tcase\tseed\taap_hi\taap_lo\taap_flags\tsimh_hi\tsimh_lo\tsimh_flags\tequal']
    for op,name,a,b,seed,names in cases:
        x,y = tuple(aap[n] for n in names),tuple(simh[n] for n in names)
        expected = oracle(op,a,b,seed)
        for backend,values in (('aap',x),('simh',y)):
            for i,(actual,want) in enumerate(zip(values,expected)):
                if want is None:
                    continue
                counts[backend][0] += 1
                if actual != want:
                    counts[backend][1] += 1
                    print('ORACLE',backend,op,name,'%012o'%seed,'field',i,
                          '%012o != %012o'%(actual,want))
        unequal += x != y
        rows.append('\t'.join([op,name,'%012o'%seed]+['%012o'%v for v in x+y]+[str(x==y)]))
    (work/'results-v61.tsv').write_text('\n'.join(rows)+'\n',encoding='ascii')
    print('Cross-emulator disagreement: %d/%d'%(unequal,len(cases)))
    for backend,(checks,failures) in counts.items():
        print('%s oracle: %d/%d pass'%(backend,checks-failures,checks))
    return int(not args.report_only and (unequal or any(v[1] for v in counts.values())))


if __name__ == '__main__':
    raise SystemExit(main())
