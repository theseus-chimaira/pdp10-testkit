#!/usr/bin/env python3
"""Check explicit implementation-limit rejection without truncating input."""
import argparse
import os
import tempfile
from pathlib import Path
from runpy import run_path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase-bin', type=Path)
    args = parser.parse_args()
    phase = args.phase_bin.resolve() if args.phase_bin else None
    helpers = run_path(str(ROOT / 'tools/test-kcc-inline-linkage-v66m.py'))
    compile_source = helpers['compile_source']
    command = helpers['command']
    # Both split parser paths consume the same KCPP stream. The rejected
    # source must fail before either parser starts, not at a later phase.
    modes = ('integrated', 'kcpp') if phase else ('cross',)
    params = ','.join('p%d' % i for i in range(128))
    cases = (
        ('#define M('+params+') p127\nint main(void){return 0;}\n', 'More than 127 args'),
        ('#define M('+','.join('p%d' % i for i in range(127))+',...) __VA_ARGS__\nint main(void){return 0;}\n', 'More than 127 args'),
        ('#define M('+','.join('p%d' % i for i in range(127))+') p126\nint main(void){return M('+','.join('0' for _ in range(128))+');}\n', 'Wrong number of macro args'),
        ('#if 1\n'*64+'int main(void){return 0;}\n'+'#endif\n'*64, '#if nesting depth exceeded'),
        ('#if 0\n'+'#ifdef MISSING\n'*63+'#endif\n'*64+'int main(void){return 0;}\n', '#if nesting depth exceeded'),
    )
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    count = 0
    with tempfile.TemporaryDirectory(prefix='kcc-limits-v66r.', dir=tmp) as path:
        work = Path(path)
        for source, message in cases:
            (work / 'probe.c').write_text(source, encoding='ascii')
            for dialect in ('-Pc99', '-Pgnu99'):
                for opt in ('-n', '-O'):
                    for mode in modes:
                        if mode == 'kcpp':
                            result = command([phase / 'kcpp', dialect, opt,
                                              '-x=pdp6', '-m=gas', '-I./', 'probe.c'],
                                             work, expected=False)
                        else:
                            result = compile_source(work, 'probe', 'pdp6', opt, mode,
                                                    phase, dialect=dialect, expected=False)
                        diagnostic = result.stderr.decode(errors='replace')
                        assert result.returncode > 0 and message in diagnostic, (
                            message, mode, result.returncode, diagnostic)
                        assert '[Internal error]' not in diagnostic, (mode, diagnostic)
                        count += 1
    assert count == len(cases) * 4 * len(modes)
    print('%d translation-limit overflow diagnostics PASS' % count)


if __name__ == '__main__':
    main()
