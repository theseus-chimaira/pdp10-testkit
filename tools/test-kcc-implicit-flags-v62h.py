#!/usr/bin/env python3
"""Implicit declarations must not acquire random function attributes."""
import os
from pathlib import Path
import subprocess
import tempfile

PREFIX = Path(os.environ['PDP10_PREFIX'])
KCC = Path(os.environ.get('KCC', str(PREFIX / 'bin/kcc')))
SOURCE = Path(__file__).resolve().parents[1] / 'tests/semantic/regression/kcc-implicit-flags-v62h.c'
WARNINGS = ('inline function given attribute noinline',
            'return statement in noreturn function')


def main():
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='kcc-implicit-flags-v62h.', dir=tmp) as path:
        work = Path(path)
        asm = work / 'probe.s'
        control = work / 'explicit.c'
        control.write_text('inline __attribute__((noinline)) int clash(void) { return 0; }\n'
                           'void bad(void) __attribute__((noreturn));\n'
                           'void bad(void) { return; }\n', encoding='ascii')
        def compile_source(cpu, opts, mode, src):
            run = subprocess.run([str(KCC), '-P' + mode, '-S', '-v=nostats',
                                  '-x=' + cpu, '-R=unit', *opts, '-o', str(asm), str(src)],
                                 cwd=work, capture_output=True, text=True, timeout=20)
            log = run.stdout + run.stderr
            assert run.returncode == 0, log
            return log, asm.read_bytes()
        for cpu in ('pdp6', 'ka10', 'ki10', 'ks10'):
            for opts in ([], ['-n']):
                for mode in ('gnu89', 'c89'):
                    previous = None
                    for _ in range(4):
                        log, code = compile_source(cpu, opts, mode, SOURCE)
                        assert log.count('Call to undeclared function') == 16, log
                        assert not any(w in log for w in WARNINGS), log
                        assert previous is None or previous == code, (cpu, opts, mode)
                        previous = code
                log, _ = compile_source(cpu, opts, 'gnu99', control)
                assert all(w in log for w in WARNINGS), log
    print('PASS: 64 implicit-declaration compilations, 8 explicit-attribute controls')


if __name__ == '__main__':
    main()
