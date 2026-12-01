#!/usr/bin/env python3
"""Verify native console output, not merely the guest's exit status."""
import os
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = 'tests/semantic/regression/gcc-standalone-console-v61e.c'
EXPECTED = 'BEGIN-V61E\n-27:ok:000a:Q\n512:1.25:36\nZ\nEND-V61E\n'
TMP = pathlib.Path(os.environ.get('TMPDIR') or pathlib.Path.home() / 'tmp')
TMP.mkdir(parents=True, exist_ok=True)


def verify(out, compiler="gcc"):
    expected_count = 44 if compiler == "gcc" else 22
    cells = sorted((out / 'cells').glob('*/status'))
    assert len(cells) == expected_count, len(cells)
    for status in cells:
        stamp = dict(line.split('=', 1) for line in status.read_text().splitlines()
                     if '=' in line)
        assert (stamp['test'] == SOURCE and stamp['compiler'] == compiler
                and stamp['status'] == 'pass'), stamp
        reports = list((status.parent / 'run').glob('*.report.txt'))
        assert len(reports) == 1, reports
        report = reports[0].read_text()
        run = report.split('__P10RUN_RUN__', 1)[1].split('__P10RUN_AFTER_RUN__', 1)[0]
        # Require the entire transcript between markers to match, including
        # absence of BAD after a failed callback.  The simulator writes a
        # separate newline before HALT and normal PC/report diagnostics.
        start = run.index('BEGIN-V61E\n')
        end = run.index('\nHALT instruction', start)
        assert run[start:end] == EXPECTED, (status, run)
        assert 'BAD' not in run, (status, run)
        assert 'result=PASS' in report and '__P10RUN_EXPECT__ fail_id ' in report
    print('%d/%d exact %s native console transcripts and guest assertions PASS' %
          (expected_count, expected_count, compiler))


def main(compiler="gcc"):
    with tempfile.TemporaryDirectory(prefix=compiler + '-console-v65d-', dir=TMP) as name:
        out = pathlib.Path(name) / 'matrix'
        subprocess.run([str(ROOT / 'run-tests.sh'), '--emulator', 'simh', '--compiler', compiler,
                        '--source', SOURCE, '--out-dir', str(out), '-j8'],
                       cwd=ROOT, check=True, timeout=100)
        verify(out, compiler)


if __name__ == '__main__':
    main()
