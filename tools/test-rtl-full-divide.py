#!/usr/bin/env python3
"""Check signed full-pair DIV independently of compiler lowering.

The low word has 35 magnitude bits and a copy of the sign. Exercise
the entire low-word zero boundary on Type 166 and the 28-bit floating
fraction boundary on KA10, plus ordinary and genuinely wide controls.
"""
import os
from pathlib import Path

from p10perf_js_testlib import backend_env

SIGN = 1 << 35
MASK = (1 << 36) - 1
VECTORS = (
    (-17, 5), (17, -5), (-17, -5),
    (-SIGN, 2), (-SIGN, 3), (-SIGN, -3),
    (-SIGN + 1, 2), (SIGN - 1, 2),
    (-2**28 + 1, 3), (-2**28, 3), (-2**28 - 1, 3),
    (-2**31, -2000000000), (-2**31, 2000000000),
    (2**31, -2000000000), (-2**34, 3),
    (-3 * SIGN, 19), (-3 * SIGN - 1, -19),
    (3 * SIGN, 19), (0, 3),
)


def fixture(reg, form, vectors):
    """Construct an architectural guest and independent integer oracle."""
    text = ['.text', '.globl __start']
    data = ['.data']
    checks = []
    for i, (n, divisor) in enumerate(vectors):
        hi = (n >> 35) & MASK
        lo = (n & (SIGN - 1)) | (SIGN if n < 0 else 0)
        q = abs(n) // abs(divisor)
        if (n < 0) != (divisor < 0):
            q = -q
        r = n - q * divisor
        assert -SIGN <= q < SIGN
        assert abs(r) < abs(divisor)
        text.extend(('.globl q%d' % i, '.globl r%d' % i))
        data.extend(('hi%d: .word 0%012o' % (i, hi),
                     'lo%d: .word 0%012o' % (i, lo),
                     'd%d: .word 0%012o' % (i, divisor & MASK),
                     'q%d: .word -1' % i, 'r%d: .word -1' % i))
        checks.extend(('q%d=%012o' % (i, q & MASK),
                       'r%d=%012o' % (i, r & MASK)))
    text.append('__start:')
    for i, (_, divisor) in enumerate(vectors):
        operand = '0%o' % divisor if form == 'divi' else 'd%d' % i
        text.extend(('    move 4,hi%d' % i, '    move 5,lo%d' % i,
                     '    %s 4,%s' % (form, operand),
                     '    movem 4,q%d' % i, '    movem 5,r%d' % i))
    text.append('    jrst 4,0')
    return reg.fixture('full-' + form, '\n'.join(text + data) + '\n'), checks


def main():
    prefix = Path(os.environ['PDP10_PREFIX'])
    reg, env = backend_env(str(prefix / 'bin/p10run-js'))
    pdp6 = dict(env, P10RUN_NATIVE_RUNNER=str(prefix / 'bin/p10perf-pdp6-rtl-batch'))
    ka10 = dict(env, P10RUN_NATIVE_RUNNER=str(prefix / 'bin/p10perf-ka10-rtl-batch'))
    root = Path(os.environ.get('P10PERF_KA_RTL_ROOT',
                              prefix / 'share/daimos-tools/ka10-rtl'))
    backends = (
        ('pdp6', 'simh', env), ('pdp6', 'aap', env),
        ('pdp6', 'pdp6-rtl', pdp6), ('ka10', 'simh', env),
        ('ka10', 'pcjs', env),
        ('ka10', 'ka10-rtl-ma10', dict(ka10, P10PERF_KA_RTL_BUILD=str(root / 'ma10'))),
        ('ka10', 'ka10-rtl-161c', dict(ka10, P10PERF_KA_RTL_BUILD=str(root / '161c'))),
    )
    failures = 0
    print('Evidence:', reg.WORK, flush=True)
    for form in ('div', 'divi'):
        vectors = VECTORS if form == 'div' else tuple(
            v for v in VECTORS if 0 < v[1] <= 0o777777)
        source, checks = fixture(reg, form, vectors)
        images = []
        for cpu, backend, settings in backends:
            name = '%s-%s-%s' % (form, cpu, backend)
            try:
                out = reg.run(name, cpu, backend, source, checks,
                              stop='HALT' if backend != 'simh' else None,
                              env=settings)
                report = (out / 'guest.report.txt').read_text()
                if backend == 'simh':
                    assert 'HALT instruction' in report and 'result=PASS\n' in report
                images.append((out / 'guest.dxr').read_bytes())
            except AssertionError as exc:
                print(name, 'FAIL', exc, flush=True)
                failures += 1
        assert all(image == images[0] for image in images), form
    print('Full-pair DIV/DIVI: %d/14 backend configurations passed' % (14 - failures))
    return bool(failures)


if __name__ == '__main__':
    raise SystemExit(main())
