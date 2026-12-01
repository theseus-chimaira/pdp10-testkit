#!/usr/bin/env python3
"""Check C99 array parameter constraints and adjusted pointer types."""
import os
import subprocess
import tempfile
from pathlib import Path

KCC = Path(os.environ['PDP10_PREFIX']) / 'bin/kcc'


def main():
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='kcc-array-param-v66l.', dir=tmp) as path:
        work = Path(path)
        src = work / 'probe.c'
        def compile_source(text, mode='-Pc99'):
            src.write_text(text + '\n', encoding='ascii')
            return subprocess.run([str(KCC), mode, '-x=pdp6', '-m=gas',
                                   '-S', '-n', src.name], cwd=work,
                                  capture_output=True, text=True, timeout=30)
        bad = (
            ('int a[const 3];', 'outermost parameter array'),
            ('int f(int a[static]);', 'requires a bound'),
            ('int f(int a[static *]);', 'prototype scope and no static'),
            ('int f(int (*p)[const 3]);', 'outermost parameter array'),
            ('int f(int a[const 3]) { a++;return 0; }', 'const-qualified'),
            ('int f(int a[*][*]) {return a[0][0];}', 'only in function prototype scope'),
            ('int f(int (*p)[*]) {return 0;}', 'only in function prototype scope'),
            ('int (f(int a[*])) {return 0;}', 'only in function prototype scope'),
            ('int f(int n, int a[static static n]);', 'Duplicate static'),
            ('int f(int a[3][restrict 4]);', 'outermost parameter array'),
            ('int f(int a[static 0]);', 'must be > zero'),
            ('int a[*];', 'prototype scope'),
            ('int f(int a[static 2]) { int x[static 2];return a[0]; }', 'outermost parameter array'),
        )
        for source, diagnostic in bad:
            r = compile_source(source)
            assert r.returncode > 0 and diagnostic in r.stderr, (source,r.returncode,r.stderr)
            assert 'Internal error' not in r.stderr, (source,r.stderr)
        good = (
            'int f(int a[const 3]); int f(int *a) {return a[0];}',
            'int f(int (*cb)(int a[*])) { int x[1];return cb(x); }',
            'int f(int a[*]); int f(int a[3]){return a[0];}',
            'int f(int n, int a[*][*]); int f(int n, int a[][n]) {return a[0][0];}',
            'int f(int (*p)[*]); int f(int (*p)[3]) {return (*p)[0];}',
            'int f(int n, int a[volatile static n]);',
            'int f(int *p, int a[*p]) {return a[0];}',
            'int f(int a[const]);',
            'int f(int a[const *]);',
            'int f(int (*a[const])(void));',
            'typedef int F(int a[*][*]); F f;',
        )
        for source in good:
            r = compile_source(source)
            assert r.returncode == 0, (source,r.stderr)
        for source in ('int f(int a[static 3]);', 'int f(int a[*]);'):
            r = compile_source(source, '-Pc89')
            assert r.returncode > 0, (source,r.stderr)
        print('C99 array parameter: %d accepted forms, %d constraint rejections, 2 C89 rejections PASS' % (len(good), len(bad)))


if __name__ == '__main__':
    main()
