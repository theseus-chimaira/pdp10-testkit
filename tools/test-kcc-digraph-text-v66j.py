#!/usr/bin/env python3
"""Check actual KCC text preprocessing, spelling, and dialect boundaries."""
import os
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KCC = Path(os.environ['PDP10_PREFIX']) / 'bin/kcc'


def preprocess(work, source, mode):
    p = work / 'probe.c'
    p.write_text(source, encoding='ascii')
    return subprocess.run([str(KCC), mode, '-E', p.name], cwd=work,
                          capture_output=True, text=True, timeout=30)


def main():
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='kcc-digraph-text-v66j.', dir=tmp) as path:
        work = Path(path)
        # Reuse the execution fixture: actual -E output must compile again.
        fixture = ROOT / 'tests/semantic/regression/kcc-c99-digraphs-v66j.c'
        source = fixture.read_text(encoding='ascii')
        r = preprocess(work, source, '-Pc99')
        assert r.returncode == 0, r.stderr
        assert '"<: :> <% %> %: %:%:"' in r.stdout
        assert '"%:%="' in r.stdout and '"%:%:"' in r.stdout
        (work / 'expanded.c').write_text(r.stdout, encoding='ascii')
        r = subprocess.run([str(KCC), '-Pc99', '-x=pdp6', '-m=gas', '-n',
                            '-S', 'expanded.c'], cwd=work, capture_output=True,
                           text=True, timeout=30)
        assert r.returncode == 0, r.stderr
        # All six spellings, maximal munch, line splicing and skipped directives.
        src = ('%:define S(x) %:x\n%:define T(a,b) a %:%: b\n'
               '%:define X 3\n%:if X != 3\n%:error wrong\n%:endif\n'
               'S(<: :> <% %> %: %:%:)\nS(%:%)\nS(%:%=)\nS(%:%:%)\n'
               'S(%:%?)\nS(< : % :)\nS(%\\\n:)\nT(%:,%:)\n'
               '%:if 0\n%:if 1\n%:error nested\n%:endif\n%:else\n'
               'S(ok)\n%:endif\n%\n%=\n%>\n')
        r = preprocess(work, src, '-Pc99')
        assert r.returncode == 0, r.stderr
        lines = [s.strip() for s in r.stdout.splitlines() if s.strip()]
        expected = ['"<: :> <% %> %: %:%:"', '"%:%"', '"%:%="',
                    '"%:%:%"', '"%:%?"', '"< : % :"', '"%:"', '%:%:',
                    '"ok"', '%', '%=', '%>']
        assert lines == expected, (lines, expected)
        # ISO C90 does not have digraphs. Their spelling must not be
        # recognized as a directive in the explicit legacy standard mode.
        r = preprocess(work, '%:define X 1\nX\n', '-Pc89')
        assert r.returncode == 0, r.stderr
        assert re.search(r'^%:define X 1\s*\nX\s*$', r.stdout, re.M), r.stdout
        # Two digraph tokens joined by the paste operator are not themselves
        # a paste operator during rescan; this is ordinary spelling.
        r = preprocess(work, '%:define H %: %:%: %:\n#define S(x) #x\n'
                       '#define E(x) S(x)\nE(H)\n', '-Pc99')
        assert r.returncode == 0 and r.stdout.strip() == '"%:%:"', r.stderr
        # A bad # operand, or ## at either replacement boundary, must fail.
        for bad in ('%:define F(x) %: y\nF(1)\n',
                    '%:define F(x) %:%: x\nF(1)\n',
                    '%:define F(x) x %:%:\nF(1)\n'):
            r = preprocess(work, bad, '-Pc99')
            assert r.returncode != 0, r.stdout
            assert 'Internal error' not in r.stderr, r.stderr
        print('C99 digraph text preprocessing, round-trip, C89 mode and 3 negative controls PASS')


if __name__ == '__main__':
    main()
