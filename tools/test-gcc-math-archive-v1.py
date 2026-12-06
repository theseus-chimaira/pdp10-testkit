#!/usr/bin/env python3
"""Verify genuine DARC extraction and the math archive's link granularity."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PREFIX = Path(os.environ['PDP10_PREFIX'])
LIB = PREFIX / 'lib/gcc-lib/pdp10-dec-none/3.2'
ARCHIVE = LIB / 'freestanding/libp10math-v1.a'


def run(*args):
    subprocess.run([str(arg) for arg in args], cwd=ROOT, check=True,
                   capture_output=True, timeout=30)


def main():
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    gcc = PREFIX / 'bin/pdp10-dec-none-gcc'
    das = PREFIX / 'bin/das'
    dlink = PREFIX / 'bin/dlink'
    cases = (
        ('floor', 'volatile double x=1.5; int main(void){return floor(x)!=1.0;}', {'floor'}),
        ('pow', 'volatile double x=2.0; int main(void){return pow(x,3.0)!=8.0;}', {'pow','errno'}),
        ('errno', 'int main(void){errno=17; return errno!=17;}', {'errno'}),
        ('provided-errno', 'int errno; volatile double x=2.0; int main(void){return pow(x,3.0)!=8.0;}', {'pow','errno'}),
    )
    with tempfile.TemporaryDirectory(prefix='gcc-math-archive-v1-', dir=tmp) as path:
        work = Path(path)
        crt = work / 'crt.dobj'
        run(das, '-F', '-C', '-O', crt, ROOT / 'support/crt0-upstream-v1.s')
        for name, body, expected in cases:
            source = work / (name + '.c')
            asm = work / (name + '.s')
            obj = work / (name + '.dobj')
            mapping = work / (name + '.map')
            source.write_text('#include <math.h>\n#include <errno.h>\n' + body + '\n', encoding='ascii')
            run(gcc, '-std=c99', '-march=pdp6', '-O0', '-fno-builtin', '-fno-common', '-S', source, '-o', asm)
            run(das, '-F', '-C', '-O', obj, asm)
            run(dlink, '-b', '01000', '-o', work / (name + '.dxr'), '-M', mapping,
                crt, obj, ARCHIVE, subprocess.check_output([str(gcc), '-march=pdp6', '-print-libgcc-file-name'],text=True).strip())
            text = mapping.read_text(encoding='ascii')
            for symbol in ('floor', 'pow', 'errno'):
                count = len(re.findall(r'^' + symbol + r'\s+[0-7]+\s*$', text, re.M))
                assert count == int(symbol in expected), (name, symbol, count)
    print('4/4 GCC math archive extraction and independent-member checks PASS')


if __name__ == '__main__':
    main()
