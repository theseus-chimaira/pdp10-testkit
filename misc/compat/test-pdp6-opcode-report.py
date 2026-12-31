#!/usr/bin/env python3
"""Check decimal SIMH counters, aggregate totals and partial timing coverage."""
import pathlib
import os
import subprocess
import sys
import tempfile


def main(reporter):
    tmpdir = pathlib.Path(os.environ.get('TMPDIR') or pathlib.Path.home() / 'tmp')
    tmpdir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='pdp6-opcode-report.',
                                     dir=tmpdir) as d:
        sample = pathlib.Path(d) / 'sample.out'
        sample.write_text('''__P10RUN_OPCODE_PROFILE__
OPCOUNT[0]: 00000000000000000000
OPCOUNT[1]-OPCOUNT[127]: same as above
OPCOUNT[128]: 00000000000000000010
OPCOUNT[129]: 00000000000000000000
OPCOUNT[130]: same as above
OPCOUNT[131]-OPCOUNT[170]: same as above
OPCOUNT[171]: 00000000000000000020
OPCOUNT[172]: 00000000000000000030
OPCOUNT[173]: same as above
OPCOUNT[174]: 00000000000000000000
OPCOUNT[175]-OPCOUNT[511]: same as above
''')
        result = subprocess.run([sys.executable, reporter, str(sample)],
                                capture_output=True, text=True, check=True)
        assert 'Executed opcode dispatches: 90' in result.stdout
        assert 'CPU timing: unavailable' in result.stdout
    print('pdp6 opcode report: PASS')


if __name__ == '__main__':
    if len(sys.argv) > 2:
        raise SystemExit('usage: test-pdp6-opcode-report.py [REPORTER]')
    default = pathlib.Path(__file__).resolve().parents[2] / 'tools' / 'report-pdp6-opcodes-v1.py'
    main(sys.argv[1] if len(sys.argv) == 2 else str(default))
