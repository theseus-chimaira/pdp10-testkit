#!/usr/bin/env python3
"""ISO C99 external inline definitions: real separate-unit links and calls."""
import argparse
import concurrent.futures
import os
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PREFIX = Path(os.environ['PDP10_PREFIX'])
SUPPORT = ROOT / 'support'
HEADER = '''extern int missing_provider(void);
inline int shared(int x) { return x + 3; }
inline int unused(void) { return missing_provider(); }
inline int unused_const(void) { static const int x = 7; return x; }
'''
CALLER = '''#include "inline.h"
extern int (*address(void))(int);
extern int invoke(int);
int (*volatile fp)(int) = shared;
int main(void) {
    extern int block_value(int);
    extern int block_data;
    if (block_value(3) != 8 || block_data != 11) return 3;
    if (shared(4) != 7 || fp(5) != 8 || invoke(6) != 9) return 1;
    if (fp != shared || address() != shared) return 2;
    return 0;
}
'''
OTHER = '''#include "inline.h"
int (*address(void))(int) { return shared; }
int invoke(int n) { return shared(n); }
'''
PROVIDER = '''#include "inline.h"
extern inline int shared(int);
int block_data = 11;
int block_value(int x) { return x + 5; }
'''
NEGATIVE = (
    ('inline int f(void);', 'has no definition'),
    ('inline int f(void){static int x;return ++x;}', 'modifiable static object'),
    ('inline int f(void){static int a[2];return a[0];}', 'modifiable static object'),
    ('static int x;inline int f(void){return x;}', 'internal-linkage identifier'),
    ('static int f(void){return 1;}inline int g(void){return sizeof(f());}', 'internal-linkage identifier'),
    ('static int x;inline int f(void){extern int x;return x;}', 'internal-linkage identifier'),
    ('inline int x;', 'requires a function declaration'),
    ('typedef inline int F(void);', 'requires a function declaration'),
    ('int f(inline int x){return x;}', 'requires a function declaration'),
    ('struct S { inline int x; };', 'requires a function declaration'),
    ('int f(void){return sizeof(inline int);}', 'requires a function declaration'),
    ('static int n=2;inline int f(int a[n]){return a[0];}', 'internal-linkage identifier'),
)
POSITIVE = (
    ('inline int f(void){static const int x=1;return x;}', False),
    ('inline int f(void){static const int a[2]={1,2};return a[0];}', False),
    ('inline int f(void){static int x;return ++x;}extern int f(void);', True),
    ('static int x;inline int f(void){return x;}extern inline int f(void);', True),
    ('int f(void);inline int f(void){return 1;}', True),
    ('inline int f(void);inline int f(void){return 1;}', False),
    ('extern inline int f(void){return 1;}', True),
    ('inline int f(void){return 1;}int g(void){extern int f(void);return f();}', False),
    ('static inline int f(void){static int x;return ++x;}int g(void){return f();}', False),
    ('static int n=2;inline int f(int a[n]){return a[0];}extern int f(int *);', True),
    ('static int n=2;inline int f(int a[n]);inline int f(int *a){return a[0];}', False),
)


def command(args, work, output=None, expected=True):
    r = subprocess.run([str(x) for x in args], cwd=work, capture_output=True,
                       timeout=60)
    if output is not None:
        output.write_bytes(r.stdout)
    if expected:
        assert r.returncode == 0, (args, r.returncode, r.stderr.decode(errors='replace'))
    return r


def compile_source(work, name, arch, opt, mode, phase_bin=None, dialect='-Pc99', expected=True):
    flags = [dialect, opt, '-x='+arch, '-m=gas', '-I./']
    source = name+'.c'
    asm = work/(name+'.s')
    if asm.exists():
        asm.unlink()
    if mode == 'cross' or mode == 'integrated':
        kcc = PREFIX/'bin/kcc' if mode == 'cross' else phase_bin/'kcc-integrated'
        return command([kcc, *flags, '-S', source, '-o', asm.name], work, expected=expected)
    kpt = name+'.kpt'
    command([phase_bin/'kcpp', *flags, source], work, work/kpt)
    flags = flags[:-1]  # Include search belongs only to KCPP.
    if mode == 'core':
        return command([phase_bin/'kcc1', *flags, '-S', kpt, '-o', asm.name], work, expected=expected)
    kir = name+'.kir'
    kp2 = name+'.kp2'
    r = command([phase_bin/'kparse', *flags, '-S', kpt, '-o', kir], work, expected=expected)
    if not expected:
        return r
    header = (work/kir).read_bytes()[:9]
    expected_header = (b'KIRM' + (14).to_bytes(5,'big') if dialect in ('-Pc99','-Pgnu99')
                       else b'KIRL' + (13).to_bytes(5,'big'))
    assert header == expected_header, (dialect, header, expected_header)
    # Deliberately omit the source dialect from KGEN: the parser's final
    # global trailer, not an independent mode option, owns linkage.
    command([phase_bin/'kgen', opt, '-x='+arch, '-m=gas', '-S', kir, '-o', kp2], work)
    command([phase_bin/'kopt', kp2, '-o', asm.name], work)
    return r


def exported(asm, name):
    return bool(re.search(r'^\s*\.globl\s+'+re.escape(name)+r'\s*$', asm, re.M))


def defined(asm, name):
    return bool(re.search(r'^'+re.escape(name)+r':', asm, re.M))


def link(work, machine, names, tag, expect=True):
    cmd = [PREFIX/'bin/p10run', '--machine', machine, '--mode', 'deposit',
           '--exec-mode', 'step', '--step-limit', '100000000', '--timeout', '18',
           '--workdir', work/tag, '--name', tag, '--expect', '__test_exit=0',
           SUPPORT/'crt0-upstream-v1.s', *[work/(n+'.s') for n in names],
           SUPPORT/'exit-v1.s', SUPPORT/'abort-v1.s']
    r = command(cmd, work, expected=expect)
    if not expect:
        log = (r.stdout+r.stderr).decode(errors='replace')
        assert r.returncode > 0 and 'link failed' in log, log


def multi_unit(base, machine, arch, opt, mode, phase_bin):
    work = base/(mode+'-'+machine+'-'+arch+'-'+opt[1:])
    work.mkdir()
    (work/'inline.h').write_text(HEADER, encoding='ascii')
    for name, source in [('caller', CALLER), ('other', OTHER), ('provider', PROVIDER)]:
        (work/(name+'.c')).write_text(source, encoding='ascii')
        compile_source(work, name, arch, opt, mode, phase_bin)
        asm = (work/(name+'.s')).read_text(encoding='ascii')
        assert not defined(asm, 'unused') and not exported(asm, 'unused'), asm
        assert not defined(asm, 'unused_const') and not exported(asm, 'unused_const'), asm
        assert 'missing_provider' not in asm, asm
        assert defined(asm, 'shared') == (name == 'provider'), asm
        assert exported(asm, 'shared') == (name == 'provider'), asm
    link(work, machine, ['caller','other','provider'], 'valid')
    # Late external promotion with static data and local function references
    # is also exercised through every split compiler variant.
    if mode != 'cross' and machine == arch == 'pdp6':
        fixture = ROOT/'tests/semantic/regression/kcc-c99-inline-linkage-v66m.c'
        (work/'single.c').write_bytes(fixture.read_bytes())
        compile_source(work, 'single', arch, opt, mode, phase_bin)
        link(work, machine, ['single'], 'single')
    # Missing and duplicate providers must fail for real, not pass through
    # a weak definition or an inline body silently supplied by the caller.
    if machine == arch == 'pdp6':
        link(work, machine, ['caller','other'], 'missing', False)
        (work/'duplicate.c').write_text('extern inline int shared(int x){return x+3;}\n', encoding='ascii')
        compile_source(work, 'duplicate', arch, opt, mode, phase_bin)
        link(work, machine, ['caller','other','provider','duplicate'], 'duplicate', False)
    return mode, machine, arch, opt


def constraints(base, mode, phase_bin):
    work = base/(mode+'-constraints')
    work.mkdir()
    for source, diag in NEGATIVE:
        (work/'probe.c').write_text(source+'\n', encoding='ascii')
        r = compile_source(work, 'probe', 'pdp6', '-n', mode, phase_bin, expected=False)
        log = r.stderr.decode(errors='replace')
        assert r.returncode > 0 and diag in log and 'Internal error' not in log, (source,log)
    for source, external in POSITIVE:
        (work/'probe.c').write_text(source+'\n', encoding='ascii')
        compile_source(work, 'probe', 'pdp6', '-n', mode, phase_bin)
        asm = (work/'probe.s').read_text(encoding='ascii')
        assert exported(asm, 'f') == external, (source,asm)
    # GNU99 has ISO linkage; the default historical mode keeps its
    # previous externally emitted plain-inline definition.
    (work/'probe.c').write_text('inline int f(void){return 1;}\n', encoding='ascii')
    for dialect, external in [('-Pgnu99', False), ('-Pstdc+kcc', True)]:
        compile_source(work, 'probe', 'pdp6', '-n', mode, phase_bin, dialect=dialect)
        asm = (work/'probe.s').read_text(encoding='ascii')
        assert exported(asm, 'f') == external, (dialect,asm)
    if mode == 'full':
        # Reject a mismatched header and an incomplete inline-aware trailer.
        (work/'probe.c').write_text('inline int f(void){return 1;}\n', encoding='ascii')
        compile_source(work, 'probe', 'pdp6', '-n', mode, phase_bin)
        data = (work/'probe.kir').read_bytes()
        for bad in (b'KIR9'+data[4:], data[:-5]):
            (work/'bad.kir').write_bytes(bad)
            r = command([phase_bin/'kgen','-n','-x=pdp6','-m=gas','-S','bad.kir','-o','bad.kp2'], work, expected=False)
            assert r.returncode > 0 and b'Invalid' in r.stderr, r.stderr
    print(mode, 'constraint and dialect probes PASS', flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--phase-bin', type=Path)
    args = parser.parse_args()
    tmp = Path(os.environ.get('TMPDIR') or Path.home()/'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    modes = ['integrated','core','full'] if args.phase_bin else ['cross']
    machines = ('pdp6','ka10','ki10','ks10')
    profiles = [(m,m) for m in machines] + [(m,'base') for m in machines] + [(m,'pdp10') for m in machines[1:]]
    # Native-model phase variants cover the four CPU-native profiles;
    # the installed-style cross compiler covers all eleven combinations.
    if args.phase_bin:
        profiles = [(m,m) for m in machines]
    with tempfile.TemporaryDirectory(prefix='inline-v66m.', dir=tmp) as path:
        base = Path(path)
        for mode in modes:
            constraints(base, mode, args.phase_bin)
        jobs = [(base,m,a,o,mode,args.phase_bin) for mode in modes
                for m,a in profiles for o in ('-n','-O')]
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            for result in pool.map(lambda x: multi_unit(*x), jobs):
                print('multi-unit', *result, 'PASS', flush=True)
        print('%d separate-translation-unit execution cells PASS' % len(jobs))


if __name__ == '__main__':
    main()
