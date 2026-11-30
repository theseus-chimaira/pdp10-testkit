#!/usr/bin/env python3
"""Verify native tail transfers are kept only when stack space permits."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'tests/semantic/regression/gcc-split-sibcall-v60u.c'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefix', type=Path,
                        default=Path(os.environ['PDP10_PREFIX']))
    args = parser.parse_args()
    prefix = args.prefix.resolve()
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='gcc-split-sibcall-v60u-', dir=tmp))
    env = dict(os.environ, PDP10_PREFIX=str(prefix),
               PATH=str(prefix / 'bin') + os.pathsep + os.environ['PATH'])
    print('Evidence:', work)
    failures = 0
    for cpu in ('pdp6', 'ka10', 'ki10', 'ks10'):
        asm = work / (cpu + '.s')
        subprocess.run([prefix / 'bin/pdp10-dec-none-gcc',
                        '-march=' + cpu, '-munextended', '-O2', '-S',
                        SOURCE, '-o', asm], env=env, check=True, timeout=60)
        contents = asm.read_text()
        for name, sink, tail in [('forward_full', 'sink_full', True),
                                 ('forward_split', 'sink_split', True),
                                 ('forward_grow', 'sink_full', False),
                                 ('forward_overlap', 'sink_full', True)]:
            match = re.search(r'^' + name + r':\n(.*?)(?=^\w[\w%]*:|\Z)',
                              contents, re.M | re.S)
            if not match:
                raise AssertionError('missing function: ' + name)
            body = match.group(1)
            jump = bool(re.search(r'^\s*jrst\s+' + sink + r'\s*$', body, re.M))
            call = bool(re.search(r'^\s*pushj\s+0?17,' + sink + r'\s*$', body, re.M))
            ok = jump == tail and call != tail
            print(cpu, name, 'PASS' if ok else 'FAIL')
            failures += not ok
    print('%d/16 PASS' % (16 - failures))
    return bool(failures)


if __name__ == '__main__':
    raise SystemExit(main())
