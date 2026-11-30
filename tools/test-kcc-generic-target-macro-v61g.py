#!/usr/bin/env python3
"""The portable PDP-10 profile must be distinct from its implementation CPU."""
import os
import pathlib
import subprocess
import tempfile

prefix = pathlib.Path(os.environ['PDP10_PREFIX'])
tmp = pathlib.Path(os.environ.get('TMPDIR') or pathlib.Path.home() / 'tmp')
tmp.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix='kcc-target-macro-v61g-', dir=tmp) as path:
    work = pathlib.Path(path)
    for arch in ('base', 'pdp6', '166', 'ka10', 'ki10', 'ks10', 'kl10', 'pdp10'):
        for extra in ([], ['-n']):
            source = work / 'probe.c'
            if arch == 'pdp10':
                body = '#if !defined(__PDP10_PDP10__) || defined(__PDP10_166__)\n#error bad generic target\n#endif\n'
            else:
                body = '#ifdef __PDP10_PDP10__\n#error generic target leaked\n#endif\n'
            source.write_text(body + 'int macro_probe;\n', encoding='ascii')
            subprocess.run([str(prefix/'bin/kcc'), '-E', '-x='+arch] + extra + [source.name], cwd=work, check=True, capture_output=True, timeout=30)
print('16 KCC generic target macro controls PASS')
