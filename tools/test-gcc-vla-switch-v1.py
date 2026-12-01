#!/usr/bin/env python3
"""Check switch scope entry for variably modified C identifiers."""

import argparse
import os
from pathlib import Path
import subprocess
import tempfile

from compiler_negative_policy_v1 import check_gcc_rejection


DIAGNOSTIC = 'switch jumps into scope of identifier with variably modified type'
CASES = (
    ('case-array', 'switch (x) { int a[n]; case 1: return a[0]; }', DIAGNOSTIC),
    ('default-array', 'switch (x) { int a[n]; default: return 0; }', DIAGNOSTIC),
    ('range-array', 'switch (x) { int a[n]; case 1 ... 3: return 0; }', DIAGNOSTIC),
    ('inner-array', 'switch (x) { { int a[n]; case 1: return 0; } }', DIAGNOSTIC),
    ('typedef-array', 'switch (x) { typedef int A[n]; case 1: return 0; }', DIAGNOSTIC),
    ('pointer-array', 'switch (x) { int (*p)[n]; case 1: return 0; }', DIAGNOSTIC),
    ('pointer-typedef', 'switch (x) { typedef int (*P)[n]; default: return 0; }', DIAGNOSTIC),
    ('typedef-use', 'typedef int (*P)[n]; switch (x) { P p; case 1: return 0; }', DIAGNOSTIC),
    ('later-case', 'switch (x) { case 0: ; int a[n]; case 1: return 0; }', DIAGNOSTIC),
    ('outer-case', 'switch (x) { int a[n]; case 1: switch (x) { case 2: return 0; } }', DIAGNOSTIC),
    ('before-switch', 'int a[n]; switch (x) { case 1: a[0] = x; return a[0]; }', None),
    ('after-case', 'switch (x) { case 1: ; int a[n]; a[0] = x; return a[0]; }', None),
    ('closed-scope', 'switch (x) { case 0: { int a[n]; a[0] = x; } case 1: return 0; }', None),
    ('inner-switch', 'switch (x) { case 0: ; int a[n]; switch (n) { case 1: a[0] = x; return a[0]; } }', None),
    ('fixed-array', 'switch (x) { int a[3]; case 1: a[0] = x; return a[0]; }', None),
    ('before-typedef', 'typedef int A[n]; switch (x) { case 1: return 0; }', None),
    ('scope-reuse', '{ int a[n]; a[0] = x; } switch (x) { { int b[3]; case 1: b[0] = x; return b[0]; } }', None),
    ('nested-function', 'switch (x) { case 0: { int a[n]; int g(int y) { switch (y) { case 1: return 2; } return 0; } a[0] = g(x); return a[0]; } default: return 0; }', None),
    ('nested-invalid', 'switch (x) { case 0: { int g(int y) { case 1: return 0; } return g(x); } }', 'case label not within a switch statement'),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cc1-dir', type=Path, help='optional staged cc1 directory')
    args = parser.parse_args()
    gcc = Path(os.environ['PDP10_PREFIX']) / 'bin/pdp10-dec-none-gcc'
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    counts = {True: 0, False: 0}
    failures = []
    with tempfile.TemporaryDirectory(prefix='gcc-vla-switch-v1-', dir=tmp) as path:
        work = Path(path)
        for name, body, diagnostic in CASES:
            src = work / (name + '.c')
            src.write_text('int f(int n, int x) {\n' + body + '\nreturn 0;\n}\n',
                           encoding='ascii')
            for cpu in ('pdp6', 'ka10', 'ki10', 'ks10'):
                for opt in ('0', '1', '2', 's'):
                    for standard in ('gnu89', 'gnu99'):
                        asm = work / (name + '.s')
                        if asm.exists():
                            asm.unlink()
                        cmd = [str(gcc)]
                        if args.cc1_dir:
                            cmd.append('-B' + str(args.cc1_dir.resolve()) + '/')
                        cmd += ['-march=' + cpu, '-O' + opt, '-std=' + standard,
                                '-S', str(src), '-o', str(asm)]
                        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                        log = result.stdout + result.stderr
                        if diagnostic:
                            ok = (check_gcc_rejection(result.returncode, log) is None
                                  and diagnostic in log)
                        else:
                            ok = result.returncode == 0 and asm.is_file()
                        if ok:
                            counts[diagnostic is not None] += 1
                        else:
                            failures.append((name, cpu, opt, standard, result.returncode, log))
    for failure in failures:
        print('FAIL:', *failure)
    print('GCC VLA switch: %d valid, %d invalid, %d failures' %
          (counts[False], counts[True], len(failures)))
    return bool(failures)


if __name__ == '__main__':
    raise SystemExit(main())
