#!/usr/bin/env python3
"""Exercise pragma side effects, deferred expansion and diagnostic recovery."""
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KCC = Path(os.environ['PDP10_PREFIX']) / 'bin/kcc'


def run(work, source, flags=('-Pc99', '-E')):
    p = work / 'probe.c'
    p.write_text(source, encoding='ascii')
    return subprocess.run([str(KCC), *flags, p.name], cwd=work,
                          capture_output=True, text=True, timeout=30)


def main():
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    compile_flags = ('-Pc99', '-x=pdp6', '-m=gas', '-n', '-S')
    with tempfile.TemporaryDirectory(prefix='kcc-pragma-v66k.', dir=tmp) as path:
        work = Path(path)
        source = r'''#define S(x) #x
#define STR(x) S(x)
#define TWICE(x) x x
#define DROP(x)
#define P _Pragma("message \"marker\"")
#define ARG "message \"operand\""
#define LP (
#define CAT(a,b) a ## b
STR(P)
TWICE(P)
DROP(P)
_Pragma(ARG)
_Pragma LP "message \"paren\"" )
CAT(_Pra,gma)("message \"paste\"")
_Pragma(L"message \"wide\"")
_Pragma("message \"a\\\\b\\n\"")
#pragma message "direct"
_Pragma("messageprefix unwanted")
_Pragma("#define invented 1")
_Pragma("_Pragma(\"message nested\")")
#ifdef invented
#error unexpected definition
#endif
#if 0
_Pragma("message skipped")
#endif
int x;
'''
        r = run(work, source)
        assert r.returncode == 0, r.stderr
        lines = [line.strip() for line in r.stderr.splitlines()]
        expected = ['"marker"', '"marker"', '"operand"', '"paren"',
                    '"paste"', '"wide"', r'"a\\b\n"', '"direct"']
        assert [s for s in lines if s.startswith('"')] == expected, lines
        assert r.stdout.strip().splitlines()[0] == r'"_Pragma(\"message \\\"marker\\\"\")"', r.stdout
        assert r.stdout.strip().endswith('int x;'), r.stdout
        assert all(s not in r.stderr for s in ('unwanted', 'nested', 'skipped')), r.stderr
        # First-header processing must not lose the cache when lexinit returns.
        for pragma in ('#pragma once', '_Pragma("once")',
                       '#define DO(x) _Pragma(#x)\nDO(include_once)'):
            (work / 'once.h').write_text(pragma + '\nstruct tag { int i; };\n', encoding='ascii')
            src = '#include "once.h"\n#include "once.h"\nint main(void) { struct tag v; v.i=0; return v.i; }\n'
            for flags in (compile_flags, ('-Pc99', '-E')):
                r = run(work, src, flags)
                assert r.returncode == 0, (pragma, r.stderr)
                if '-E' in flags:
                    assert r.stdout.count('struct tag {') == 1, r.stdout
        # Unknown pragma names with an established prefix must be ignored.
        (work / 'twice.h').write_text('_Pragma("once_unknown")\nextern int x;\n', encoding='ascii')
        r = run(work, '#include "twice.h"\n#include "twice.h"\nint y;\n')
        assert r.returncode == 0 and r.stdout.count('extern int x;') == 2, r.stderr
        fixture = ROOT / 'tests/semantic/regression/kcc-c99-pragma-v66k.c'
        r = run(work, fixture.read_text(encoding='ascii'))
        assert r.returncode == 0, r.stderr
        r = run(work, r.stdout, compile_flags)
        assert r.returncode == 0, r.stderr
        r = run(work, 'int _Pragma = 3;\nint main(void){return _Pragma-3;}\n',
                ('-Pc89', '-x=pdp6', '-m=gas', '-n', '-S'))
        assert r.returncode == 0, r.stderr
        # Text preprocessing must not write assembler directives through a
        # null stream. Preserve a valid directive; reject a malformed title.
        r = run(work, '_Pragma("request_library(X)")\nint x;\n')
        assert r.returncode == 0 and '#pragma request_library(X)' in r.stdout, r.stderr
        r = run(work, r.stdout, compile_flags)
        assert r.returncode == 0, r.stderr
        assert '.REQUEST X.REL' in (work / 'probe.s').read_text(encoding='ascii')
        bad = ('_Pragma(123)', '_Pragma("x" "y")', '_Pragma "x"',
               '_Pragma("x"', '_Pragma()', '_Pragma("request_library()")')
        for text in bad:
            for flags in (compile_flags, ('-Pc99', '-E')):
                r = run(work, text + '\n', flags)
                assert r.returncode > 0 and 'Internal error' not in r.stderr, (text, r.returncode, r.stderr)
                assert ('_Pragma requires a parenthesized string literal' in r.stderr or
                        'Invalid request_library pragma title' in r.stderr), r.stderr
        r = run(work, '_Pragma("unknown")')
        assert r.returncode == 0, r.stderr
        print('C99 _Pragma side effects, deferred expansion, include-once, text round-trip, C89 and 12 negative cases PASS')


if __name__ == '__main__':
    main()
