#!/usr/bin/env python3
"""Validate host assembly metadata in each PDP-10 literal-byte mode."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'tests/semantic/regression/gcc-asm-name-v20.c'


def main():
    gcc = Path(os.environ['PDP10_PREFIX']) / 'bin/pdp10-dec-none-gcc'
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='gcc-asm-name-v20.', dir=tmp) as d:
        work = Path(d)
        for cpu in ('base', 'pdp6', 'ka10', 'ki10', 'ks10', 'kl10'):
            for opt in ('O2', 'Os'):
                for width in (6, 7, 8, 9):
                    asm = work / ('asm-%s-%s-%s-v20.s' % (cpu, opt, width))
                    subprocess.run([str(gcc), '-march=' + cpu, '-' + opt,
                                    '-mstring-bytesize=' + str(width), '-S',
                                    str(SRC), '-o', str(asm)], check=True,
                                   timeout=30)
                    source = asm.read_text(encoding='ascii')
                    for name in ('asm_first_v20', 'asm_second_v20',
                                 'asm_data_v20', 'asm_raw_v20'):
                        if not re.search(r'^' + name + r':$', source, re.M):
                            raise ValueError('missing symbol %s in %s' % (name, asm))
                        if source.count(name) < 2:
                            raise ValueError('missing reference to ' + name)
                    if re.search(r'^#(?:NO_)?APP\b|^\s*pushj\s+17,\s*$',
                                 source, re.M):
                        raise ValueError('invalid assembler metadata: ' + str(asm))
        cases = (
            ('extern int bad(void) __asm__(L"wide_name");', 'wide string'),
            ('__asm__(L"wide text");', 'wide string'),
            (r'extern int bad(void) __asm__("bad\400name");', 'host byte'),
            (r'__asm__("bad\400text");', 'host byte'),
        )
        for i, (source, diagnostic) in enumerate(cases):
            src = work / ('bad-%d-v20.c' % i)
            src.write_text(source + '\n', encoding='ascii')
            result = subprocess.run([str(gcc), '-march=pdp6',
                                     '-mstring-bytesize=9', '-S', str(src),
                                     '-o', str(src.with_suffix('.s'))],
                                    capture_output=True, text=True, timeout=30)
            if result.returncode == 0 or diagnostic not in result.stderr:
                raise ValueError('missing asm diagnostic: ' + result.stderr)
    print('GCC asm names: 48 compilation controls and 4 diagnostics PASS')


if __name__ == '__main__':
    main()
