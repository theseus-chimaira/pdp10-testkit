#!/usr/bin/env python3
"""Check real console-stream transcripts and guest assertions on every CPU."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'tests/semantic/regression/gcc-console-streams-v1.c'
EXPECTED = 'BEGIN-STREAM-V1\nQxyz!:-12:ok:Z\nABC\nEND-STREAM-V1\n'


def verify(out):
    statuses = sorted((out / 'cells').glob('*/status'))
    assert len(statuses) == 44, len(statuses)
    for path in statuses:
        stamp = dict(line.split('=', 1) for line in path.read_text().splitlines()
                     if '=' in line and not line.startswith('#'))
        assert stamp['test'] == SOURCE and stamp['compiler'] == 'gcc', stamp
        assert stamp['status'] == 'pass', stamp
        reports = list((path.parent / 'run').glob('*.report.txt'))
        assert len(reports) == 1, reports
        report = reports[0].read_text()
        run = report.split('__P10RUN_RUN__', 1)[1].split('__P10RUN_AFTER_RUN__', 1)[0]
        start = run.index('BEGIN-STREAM-V1\n')
        end = run.index('\nHALT instruction', start)
        assert run[start:end] == EXPECTED, (path, run)
        assert 'result=PASS' in report and '__P10RUN_EXPECT__ fail_id ' in report
    print('44/44 exact GCC native stream transcripts and guest assertions PASS')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify-existing', type=Path)
    args = parser.parse_args()
    if args.verify_existing:
        verify(args.verify_existing)
        return
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='gcc-console-streams-v1-', dir=tmp) as path:
        out = Path(path) / 'matrix'
        subprocess.run([str(ROOT / 'run-tests.sh'), '--emulator', 'simh', '--compiler', 'gcc',
                        '--source', SOURCE, '--out-dir', str(out), '-j8'],
                       cwd=ROOT, check=True, timeout=160)
        verify(out)


if __name__ == '__main__':
    main()
