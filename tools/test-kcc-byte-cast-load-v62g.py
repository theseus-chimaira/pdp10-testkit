#!/usr/bin/env python3
"""Require no mask after a native byte load through no-op casts."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

PREFIX = Path(os.environ['PDP10_PREFIX'])
SOURCE = Path(__file__).resolve().parents[1] / 'tests/semantic/regression/kcc-byte-cast-load-v62g.c'


def main():
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='kcc-byte-cast-codegen-v62g.', dir=tmp) as path:
        work = Path(path)
        asm = work / 'probe.s'
        for cpu in ('pdp6', 'ka10', 'ki10', 'ks10'):
            for opts in ([], ['-n']):
                subprocess.run([str(PREFIX / 'bin/kcc'), '-Pgnu99', '-S', '-v=nostats',
                                '-x=' + cpu, '-R=unit', *opts, '-o', str(asm), str(SOURCE)],
                               cwd=work, check=True, timeout=20)
                code = asm.read_text(encoding='ascii').lower()
                functions = dict(re.findall(r'^([a-z_]+):\n(.*?)(?=^[a-z_]+:|\Z)', code, re.M | re.S))
                for name in ('plain', 'qual', 'signed_byte', 'next'):
                    body = functions[name]
                    assert re.search(r'\b(?:i?ldb)\s', body), (cpu, opts, name, body)
                    assert not re.search(r'\bandi?\s', body), (cpu, opts, name, body)
                for name in ('narrow', 'arith'):
                    body = functions[name]
                    assert re.search(r'\bandi?\s+[^\n]*0777\b', body), (cpu, opts, name, body)
    print('PASS: byte-load and narrowing-mask shapes, eight CPU/optimization profiles')


if __name__ == '__main__':
    main()
