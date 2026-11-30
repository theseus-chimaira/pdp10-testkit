#!/usr/bin/env python3
"""Check acceptance and diagnostic boundaries of static label differences."""
import os
import pathlib
import subprocess
import tempfile

prefix = pathlib.Path(os.environ['PDP10_PREFIX'])
gcc = prefix / 'bin/pdp10-dec-none-gcc'
tmp = pathlib.Path(os.environ.get('TMPDIR') or pathlib.Path.home() / 'tmp')
tmp.mkdir(parents=True, exist_ok=True)
# The restricted initializer form supports direct differences and narrowing.
# Unsupported extensions must not silently lose a truncation or ICE.
cases = {
    'narrow': ('short', '(short)(&&l1-&&l2)', True),
    'word': ('int', '&&l1-&&l2', True),
    'widen': ('int', '(int)(signed char)(&&l1-&&l2)', False),
    'wide': ('long long', '&&l1-&&l2', False),
    'addend': ('int', '(&&l1-&&l2)+1', False),
}
with tempfile.TemporaryDirectory(prefix='gcc-label-diff-v61c-', dir=tmp) as path:
    work = pathlib.Path(path)
    for cpu in ('pdp6', 'ka10', 'ki10', 'ks10'):
        for opt in ('0', '1', '2', 's'):
            for name, (typ, expr, accept) in cases.items():
                src = work / (name + '.c')
                asm = work / (name + '.s')
                src.write_text('int f(int x) { static %s a=%s; '
                               'if(x) goto l2; l1: return (int)a; '
                               'l2: return 7; }\n' % (typ, expr), encoding='ascii')
                result = subprocess.run([str(gcc), '-march='+cpu, '-O'+opt,
                                         '-S', str(src), '-o', str(asm)],
                                        capture_output=True, text=True, timeout=30)
                log = result.stdout + result.stderr
                assert 'internal compiler error' not in log.lower(), (cpu,opt,name,log)
                assert (result.returncode == 0) == accept, (cpu,opt,name,log)
                if accept:
                    subprocess.run([str(prefix/'bin/das'), '-C', '-O',
                                    str(work/'check.dobj'), str(asm)], check=True,
                                   capture_output=True, timeout=30)
                else:
                    assert 'initializer element is not' in log, (cpu,opt,name,log)
    print('80 label initializer acceptance/diagnostic checks PASS')
