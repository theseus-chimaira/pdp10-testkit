#!/usr/bin/env python3
"""Check all KCC stream/builtin profiles, including exact device output."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'tests/semantic/regression/kcc-gnu-stdio-stream-v65s.c'
EXPECTED = 'BEGIN-V65S\n-17:ok:Q\n42:err\nF:P\nABCD\nX\nEND-V65S\n'

def main():
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='kcc-stream-v65s-', dir=tmp) as name:
        out = Path(name) / 'matrix'
        subprocess.run([str(ROOT/'run-tests.sh'), '--emulator', 'simh', '--compiler', 'kcc',
                        '--source', SOURCE, '--out-dir', str(out), '-j8'],
                       cwd=ROOT, check=True, timeout=180)
        cells = sorted((out/'cells').glob('*/status'))
        assert len(cells) == 22, len(cells)
        for status in cells:
            stamp = dict(line.split('=',1) for line in status.read_text().splitlines()
                         if '=' in line)
            assert stamp['status'] == 'pass', stamp
            report, = (status.parent/'run').glob('*.report.txt')
            run = report.read_text().split('__P10RUN_RUN__',1)[1].split('__P10RUN_AFTER_RUN__',1)[0]
            start = run.index('BEGIN-V65S\n')
            end = run.index('\nHALT instruction',start)
            assert run[start:end] == EXPECTED, (status,run)
            assert 'BAD' not in run, (status,run)
            asm, = (status.parent/'asm').glob('*.s')
            source_asm=asm.read_text()
            assert '__builtin_' not in source_asm, source_asm
            assert '$printf' in source_asm, source_asm
        print('22/22 KCC GNU stdio exact transcripts and stream assertions PASS')
        implicit = Path(name) / 'implicit'
        subprocess.run([str(ROOT/'run-tests.sh'), '--emulator', 'simh', '--compiler', 'kcc',
                        '--source', 'tests/semantic/regression/kcc-implicit-stdio.c',
                        '--out-dir', str(implicit), '-j8'],
                       cwd=ROOT, check=True, timeout=180)
        cells = sorted((implicit/'cells').glob('*/status'))
        assert len(cells) == 22, len(cells)
        expected = '-12345:6789\n1:-23456:789\n'
        for status in cells:
            stamp = dict(line.split('=',1) for line in status.read_text().splitlines()
                         if '=' in line)
            assert stamp['status'] == 'pass', stamp
            report, = (status.parent/'run').glob('*.report.txt')
            run = report.read_text().split('__P10RUN_RUN__',1)[1].split('__P10RUN_AFTER_RUN__',1)[0]
            start = run.index('-12345:')
            end = run.index('\nHALT instruction',start)
            assert run[start:end] == expected, (status,run)
        print('22/22 KCC implicit variadic stdio exact transcripts PASS')

if __name__ == '__main__':
    main()
