#!/usr/bin/env python3
"""Reject nonconstant bases and invalid address-taking in offset expressions."""
import os
import pathlib
import subprocess
import tempfile

prefix = pathlib.Path(os.environ['PDP10_PREFIX'])
gcc = prefix / 'bin/pdp10-dec-none-gcc'
tmp = pathlib.Path(os.environ.get('TMPDIR') or pathlib.Path.home() / 'tmp')
tmp.mkdir(parents=True, exist_ok=True)
cases = {
    'loaded': ('static struct R *p; static int a=(char*)&p->b-(char*)0;',
               'initializer element is not constant'),
    'unrelated': ('static struct R x,y; static int a=(char*)&x.b-(char*)&y.b;',
                  'initializer element is not constant'),
    'bitfield': ('static int a=(char*)&((struct R*)0)->a-(char*)0;',
                 'address of bit-field'),
}
with tempfile.TemporaryDirectory(prefix='gcc-null-member-v61d-', dir=tmp) as path:
    work = pathlib.Path(path)
    for cpu in ('pdp6', 'ka10', 'ki10', 'ks10'):
        for opt in ('0', '1', '2', 's'):
            for name, (body, diagnostic) in cases.items():
                src = work / (name + '.c')
                asm = work / (name + '.s')
                src.write_text('struct R { unsigned a:9; unsigned long b; };\n'
                               + body + '\n', encoding='ascii')
                result = subprocess.run([str(gcc), '-march='+cpu, '-O'+opt,
                                         '-S', str(src), '-o', str(asm)],
                                        capture_output=True, text=True, timeout=30)
                log = result.stdout + result.stderr
                assert result.returncode != 0, (cpu,opt,name,log)
                assert diagnostic in log, (cpu,opt,name,log)
                assert 'internal compiler error' not in log.lower(), (cpu,opt,name,log)
    print('48 null-member offset diagnostic checks PASS')
