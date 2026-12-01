#!/usr/bin/env python3
"""Check wide literal emission, dialect diagnostics, and string byte modes.

Use COMPILER_PATH to select a staged cc1; never change the installed toolchain.
Supply an unused evidence directory with --output-dir.
"""
import argparse
import collections
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
MASK = (1 << 36) - 1
EXPECTED = {
    'a': [1, 0x100, 0x200, 0x10000, 0x1000000, 0x100000000,
          0x800000000, MASK, 0],
    'b': [0x1ff, 0x123456789, 0, ord('b'), 0x800000001, 0],
    'c': [0x123456789, MASK],
    'd': [MASK] + [0]*7,
    'e': [0],
    'f': [0x3a9, 0x1f600, 0],
    'g': [MASK, 0x123456789, 0, 0, 0o177, 0],
    'h': [0o123456, 0x800000001, 0x1ff, 0, 0, 0, 0o654321],
}


def one(path, pattern):
    items = list(path.glob(pattern))
    assert len(items) == 1, (path, pattern)
    return items[0]


def check_emission(root):
    count = collections.Counter()
    for status in root.glob('cells/*/status'):
        row = dict(line.split('=', 1) for line in status.read_text().splitlines()
                   if '=' in line and not line.startswith('#'))
        if row['test'].endswith('/gcc-wide-literal-words-v1.c'):
            expected = EXPECTED
        elif row['test'].endswith('/gcc-wide-literal-bits-v1.c'):
            expected = {'words_v1': [0, MASK] + [1 << i for i in range(36)] +
                        [MASK ^ (1 << i) for i in range(36)] + [0]}
        else:
            continue
        assert row['status'] == 'pass', row
        lines = one(status.parent / 'asm', '*.s').read_text().splitlines()
        for symbol, values in expected.items():
            pos = lines.index(symbol + ':') + 1
            actual = []
            for line in lines[pos:]:
                m = re.fullmatch(r'\s*\.(long|space)\s+([^\s]+)\s*', line)
                if not m:
                    break
                n = int(m[2], 10)
                if m[1] == 'long':
                    actual.append(n & MASK)
                else:
                    assert n >= 0 and n % 4 == 0, (symbol, line)
                    actual.extend([0]*(n//4))
            assert actual == values, (row['profile'], row['machine'],
                                      symbol, actual, values)
            count[symbol] += 1
    assert len(count) == 9 and all(n == 44 for n in count.values()), count
    print('Exact assembly data and extents: 396/396 objects PASS')


MODE_SOURCE = r'''typedef __WCHAR_TYPE__ wchar_t;
typedef unsigned long W;
#if L'\x100000000' != 0x100000000UL
#error wide preprocessor constant lost a bit
#endif
static const wchar_t a[] = "1" L"\x800000001" "2";
typedef char width_v1[(sizeof a == 4*sizeof(wchar_t)) ? 1 : -1];
typedef char concat_v1[(sizeof(L"1" "2") == 3*sizeof(wchar_t)) ? 1 : -1];
static volatile unsigned idx;
int main(void)
{
    const wchar_t *p = L"\u03a9" "1";
    wchar_t local[5] = L"\xfffffffff" "2";
    idx = 1;
    if (a[0] != 49 || (W)a[idx] != 0x800000001UL ||
        a[2] != 50 || a[3] || p[0] != 0x3a9 || p[1] != 49 || p[2])
        return 1;
    if ((W)local[0] != 0xfffffffffUL || local[1] != 50 ||
        local[2] || local[3] || local[4])
        return 2;
    return 0;
}
'''


def run(cmd, log, expect_success=True, message=None):
    p = subprocess.run([str(x) for x in cmd], stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, timeout=90)
    log.write_text(p.stdout, encoding='utf-8')
    assert (p.returncode == 0) == expect_success, (cmd, p.stdout)
    if message:
        assert message in p.stdout, (cmd, p.stdout)


def check_modes(output, gcc, prefix):
    source = output / 'wide-mode-v1.c'
    source.write_text(MODE_SOURCE, encoding='ascii')
    n = 0
    for width in (6, 7, 8, 9):
        for opt in ('0', '2'):
            dest = output / ('mode-%d-o%s-v1' % (width, opt))
            dest.mkdir()
            asm = dest / 'probe-v1.s'
            run([gcc, '-S', '-march=base', '-O'+opt,
                 '-std=c99', '-pedantic-errors', '-Wwrite-strings',
                 '-mstring-bytesize='+str(width), source, '-o', asm],
                dest / 'compile-v1.log')
            for cpu in ('pdp6', 'ka10', 'ki10', 'ks10'):
                run([prefix / 'bin/p10run', '--machine', cpu,
                     '--mode', 'deposit', '--exec-mode', 'step',
                     '--step-limit', '100000000', '--timeout', '18',
                     '--workdir', dest / cpu, '--name', 'probe-v1',
                     '--expect', '__test_exit=0',
                     ROOT / 'support/crt0-upstream-v1.s', asm,
                     ROOT / 'support/exit-v1.s',
                     ROOT / 'support/abort-v1.s'], dest / (cpu+'-run-v1.log'))
                n += 1
    print('Strict C99, 6/7/8/9-bit narrow strings, -Wwrite-strings: %d/32 PASS' % n)


def check_diagnostics(output, gcc):
    cases = (
        ('max-v1', '-std=c99', r"int x = L'\xfffffffff';", True, None),
        ('wide-overflow-v1', '-std=c99', r"int x = L'\x1000000000';", False,
         'hex escape sequence out of range'),
        ('narrow-overflow-v1', '-std=c99', r"char x = '\x200';", False,
         'hex escape sequence out of range'),
        ('empty-hex-v1', '-std=c99', r"int x = L'\x';", False,
         'used with no following hex digits'),
        ('ucn-c99-v1', '-std=c99', r"int x = L'\u03a9';", True, None),
        ('ucn-c89-v1', '-std=c89', r"int x = L'\u03a9';", False,
         'unknown escape sequence'),
        ('ucn-incomplete-v1', '-std=c99', r"int x = L'\u03';", False,
         'incomplete universal-character-name'),
        ('ucn-surrogate-v1', '-std=c99', r"int x = L'\uD800';", False,
         'universal-character-name out of range'),
    )
    for name, dialect, source, success, message in cases:
        path = output / (name + '.c')
        path.write_text(source+'\n', encoding='ascii')
        run([gcc, '-S', '-march=base', dialect, '-pedantic-errors',
             path, '-o', output/(name+'.s')], output/(name+'.log'),
            success, message)
    print('Escape and dialect diagnostic controls: %d/%d PASS' %
          (len(cases), len(cases)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', required=True, type=Path)
    parser.add_argument('--replay-dir', required=True, type=Path)
    args = parser.parse_args()
    args.output_dir.mkdir()
    prefix = Path(os.environ['PDP10_PREFIX'])
    gcc = prefix / 'bin/pdp10-dec-none-gcc'
    check_emission(args.replay_dir)
    check_diagnostics(args.output_dir, gcc)
    check_modes(args.output_dir, gcc, prefix)


if __name__ == '__main__':
    main()
