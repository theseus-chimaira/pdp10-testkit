#!/usr/bin/env python3
"""Verify that GCC actually uses complete Type 166 pattern prices."""
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'tests/semantic/regression/gcc-pdp6-price-pattern-v8.c'
EXPECTED = {
    'addb', 'subb', 'andb', 'iorb', 'xorb',
    'addm', 'subm', 'andm', 'iorm', 'xorm',
    'fadrb', 'fsbrb', 'fmprb', 'fdvrb',
    'fadrm', 'fsbrm', 'fmprm', 'fdvrm', 'aos', 'sos',
}
EVENT = re.compile(r'^Memory-result cost: old (-?\d+) new (\d+) '
                   r'(accepted|rejected|unknown)$', re.M)


def main():
    gcc = Path(os.environ['PDP10_PREFIX']) / 'bin/pdp10-dec-none-gcc'
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='gcc-pdp6-pattern-v8.', dir=tmp) as d:
        profiles = [(cpu, None) for cpu in ('pdp6', 'base', 'ka10', 'ki10', 'ks10', 'kl10')]
        profiles += [(cpu, tune) for cpu in ('base', 'pdp6', 'ka10')
                     for tune in ('pdp6', 'ka10')]
        for cpu, tune in profiles:
            options = ['-march=' + cpu]
            if tune:
                options.append('-mtune=' + tune)
            for opt in ('O2', 'Os'):
                work = Path(d) / (cpu + '-' + (tune or 'default') + '-' + opt)
                work.mkdir()
                subprocess.run([str(gcc), *options, '-' + opt, '-S', '-dc',
                                str(SRC), '-o', 'pattern-v8.s'], cwd=work,
                               check=True, timeout=30)
                dumps = list(work.glob('*.combine'))
                if len(dumps) != 1:
                    raise ValueError('missing or ambiguous combine dump')
                events = EVENT.findall(dumps[0].read_text(encoding='ascii'))
                active = (cpu in ('base', 'pdp6') and opt == 'O2'
                          and (tune == 'pdp6' or (cpu == 'pdp6' and tune is None)))
                if not active:
                    if events:
                        raise ValueError('Type 166 prices leaked into another profile')
                    continue
                asm = (work / 'pattern-v8.s').read_text(encoding='ascii').lower()
                opcodes = set(re.findall(r'^\s+([a-z][a-z0-9]*)\s', asm, re.M))
                if not EXPECTED <= opcodes:
                    raise ValueError('missing pattern instructions: ' + str(EXPECTED - opcodes))
                accepted = [(int(a), int(b)) for a, b, state in events if state == 'accepted']
                if len(accepted) < 18 or any(b > a or a < 0 for a, b in accepted):
                    raise ValueError('incomplete or inconsistent pattern comparisons')
                for a, b, state in events:
                    a, b = int(a), int(b)
                    if state == 'unknown' and a >= 0 or state == 'rejected' and not 0 <= a < b:
                        raise ValueError('inconsistent pattern decision')
                print('PDP-6 pattern prices: %d accepted, %d unknown, %d rejected' %
                      (len(accepted), sum(s == 'unknown' for _, _, s in events),
                       sum(s == 'rejected' for _, _, s in events)))
    print('GCC Type 166 pattern pricing and profile isolation: PASS')


if __name__ == '__main__':
    main()
