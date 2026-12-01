#!/usr/bin/env python3
"""Require the intended C99 constraint diagnosis, not merely a failed compile."""
import argparse
import os
import tempfile
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parents[1]
# Independent single-fault fixtures shared by the KCC/GCC matrix.
CASES = {
    'Compound literal requires an object type other than VLA': (
        'compound-literals', 'compound-vla-inner', 'compound-vla-typedef',
        'compound-function', 'compound-void',
    ),
    'restrict requires a pointer to object or incomplete type': (
        'restrict', 'restrict-function-pointer', 'restrict-function-typedef',
        'restrict-pointer-typedef', 'restrict-inner-pointer',
        'restrict-array-typedef',
    ),
    'inline specifier requires a function declaration': (
        'inline-empty-tag', 'inline-local-tag', 'inline-pointer',
        'inline-typedef',
    ),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase-bin', type=Path)
    args = parser.parse_args()
    phase = args.phase_bin.resolve() if args.phase_bin else None
    compile_source = run_path(str(ROOT / 'tools/test-kcc-inline-linkage-v66m.py'))['compile_source']
    modes = ('integrated', 'core', 'full') if phase else ('cross',)
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    count = 0
    with tempfile.TemporaryDirectory(prefix='kcc-constraints-v66q.', dir=tmp) as path:
        work = Path(path)
        for message, names in CASES.items():
            for name in names:
                src = ROOT / 'tests/negative/c99' / ('c99-' + name + '-negative-v1.c')
                (work / 'probe.c').write_bytes(src.read_bytes())
                for dialect in ('-Pc99', '-Pgnu99'):
                    for opt in ('-n', '-O'):
                        for mode in modes:
                            result = compile_source(work, 'probe', 'pdp6', opt, mode,
                                                    phase, dialect=dialect, expected=False)
                            diagnostic = result.stderr.decode(errors='replace')
                            assert result.returncode > 0 and message in diagnostic, (
                                name, dialect, opt, mode, result.returncode, diagnostic)
                            assert '[Internal error]' not in diagnostic, (name, mode, diagnostic)
                            count += 1
    assert count == 60 * len(modes)
    print('%d exact C99 constraint diagnostic cases PASS' % count)


if __name__ == '__main__':
    main()
