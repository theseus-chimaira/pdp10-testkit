#!/usr/bin/env python3
"""Check the installed bootstrap output declarations against C prototypes."""
import os
from pathlib import Path
import subprocess
import tempfile

from compiler_negative_policy_v1 import check_kcc_rejection

PREFIX = Path(os.environ['PDP10_PREFIX'])
HEADER = Path(os.environ.get('KCC_INCLUDE_DIR', PREFIX / 'lib/kcc/include'))
PROTOTYPES = (
    'int fprintf(FILE *, const char *, ...);',
    'int printf(const char *, ...);',
    'int vprintf(const char *, va_list);',
    'int fputs(const char *, FILE *);',
    'int puts(const char *);',
)


def main():
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    count = 0
    with tempfile.TemporaryDirectory(prefix='kcc-stdio-prototypes-v62f.',
                                     dir=tmp) as path:
        work = Path(path)
        source = work / 'probe.c'
        assembly = work / 'probe.s'
        for cpu in ('pdp6', 'ka10', 'ki10', 'ks10'):
            for mode in ('c89', 'c99', 'gnu89', 'gnu99'):
                for opts in ([], ['-n']):
                    cmd = [str(PREFIX / 'bin/kcc'), '-P' + mode, '-S',
                           '-v=nostats', '-x=' + cpu, '-R=unit',
                           '-I' + str(HEADER), *opts, '-o', str(assembly),
                           str(source)]
                    for prototype in PROTOTYPES:
                        for accepts in (True, False):
                            declaration = prototype if accepts else prototype.replace('const ', '')
                            source.write_text('#include <stdio.h>\n' + declaration + '\n',
                                              encoding='ascii')
                            assembly.unlink(missing_ok=True)
                            result = subprocess.run(cmd, cwd=work, text=True,
                                                    stdout=subprocess.PIPE,
                                                    stderr=subprocess.STDOUT, timeout=20)
                            if accepts:
                                assert result.returncode == 0 and assembly.exists(), (cpu, mode, opts, declaration, result.stdout)
                            else:
                                assert check_kcc_rejection(result.returncode, result.stdout) is None, (cpu, mode, opts, declaration, result.stdout)
                            count += 1
    print('PASS: %d const-correct stdio declaration checks' % count)


if __name__ == '__main__':
    main()
