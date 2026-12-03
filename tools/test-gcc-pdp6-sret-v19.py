#!/usr/bin/env python3
"""Check the overlap-safe Type 166 small structure-return selection."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'tests/semantic/regression/gcc-pdp6-sret-overlap-v19.c'


def body(source, name):
    match = re.search(r'^' + name + r':\n(.*?)(?=^\w+:|\Z)', source,
                      re.M | re.S)
    if not match:
        raise ValueError('missing function ' + name)
    return match.group(1).splitlines()


def main():
    gcc = Path(os.environ['PDP10_PREFIX']) / 'bin/pdp10-dec-none-gcc'
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='gcc-pdp6-sret-v19.', dir=tmp) as d:
        work = Path(d)
        for opt in ('O2', 'Os'):
            asm = work / ('sret-' + opt + '-v19.s')
            subprocess.run([str(gcc), '-march=pdp6', '-' + opt, '-S',
                            str(SRC), '-o', str(asm)], check=True, timeout=30)
            source = asm.read_text(encoding='ascii').lower()
            for words in (5, 6, 7):
                lines = body(source, 'ret%d_v19' % words)
                if opt == 'Os' or words == 7:
                    if not any(re.match(r'\s*blt\s', line) for line in lines):
                        raise ValueError('missing bounded-register fallback')
                    continue
                loads = [i for i, line in enumerate(lines)
                         if re.match(r'\s*move\s+\S+,\S*\(2\)$', line)]
                stores = [i for i, line in enumerate(lines)
                          if re.match(r'\s*movem\s+\S+,\S*\(1\)$', line)]
                if len(loads) != words or len(stores) != words:
                    raise ValueError('incorrect snapshot size: %r' % lines)
                if max(loads) >= min(stores):
                    raise ValueError('snapshot overlaps a destination store')
                if any(re.match(r'\s*(?:jrst|blt|soj\w*)\s', line) for line in lines):
                    raise ValueError('unexpected copy control flow')
    print('GCC Type 166 small structure returns: O2/Os selection PASS')


if __name__ == '__main__':
    main()
