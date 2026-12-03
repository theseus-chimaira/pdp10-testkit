#!/usr/bin/env python3
"""Check the live-result Type 166 increment/decrement lowering."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'tests/semantic/regression/gcc-pdp6-preinc-v9.c'


def body(asm, name):
    match = re.search(r'^' + name + r':\n(.*?)(?=^\w+:|\Z)', asm, re.M | re.S)
    if not match:
        raise ValueError('missing function ' + name)
    return [line.strip() for line in match[1].splitlines()
            if line.startswith('\t') and not line.strip().startswith(('.', ';'))]


def main():
    gcc = Path(os.environ['PDP10_PREFIX']) / 'bin/pdp10-dec-none-gcc'
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='gcc-pdp6-preinc-v9.', dir=tmp) as d:
        work = Path(d)
        for opt in ('O2', 'Os'):
            asm = work / ('preinc-' + opt + '-v9.s')
            subprocess.run([str(gcc), '-march=pdp6', '-' + opt, '-S', str(SRC),
                            '-o', str(asm)], check=True, timeout=30)
            source = asm.read_text(encoding='ascii').lower()
            for name, opcode in (('inc', 'aos'), ('dec', 'sos')):
                expected = [opcode + ' 1,(1)', 'popj 17,']
                if body(source, name) != expected:
                    raise ValueError('%s %s: %r' % (opt, name, body(source, name)))
            if opt == 'O2':
                # Returning the old value must not become a live-result
                # AOS/SOS on the updated word. The runtime fixture checks
                # the value, wrap and alias semantics independently.
                for name, opcode in (('postinc', 'aos'), ('postdec', 'sos')):
                    if any(line.startswith(opcode + ' 1,') for line in body(source, name)):
                        raise ValueError('postincrement result changed')
                if not any(line.startswith('dpb ') for line in body(source, 'byteinc')):
                    raise ValueError('narrow byte update lost its deposit')
                if any(line.startswith(('aos ', 'sos ')) for line in body(source, 'volinc')):
                    raise ValueError('volatile update entered full-word expansion')
    print('GCC Type 166 live-result AOS/SOS O2/Os and operand guards: PASS')


if __name__ == '__main__':
    main()
