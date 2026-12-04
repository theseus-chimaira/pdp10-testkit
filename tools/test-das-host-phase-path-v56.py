#!/usr/bin/env python3
"""Check real host DAS phase transport names and output equivalence.

The object-mode host assembler normally bypasses phase files. Test
explicit DXR output names, including the uppercase DOBJ suffix, to
exercise the shared native/host private-path helper independently.
"""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile


def main():
    prefix = Path(os.environ['PDP10_PREFIX']).resolve()
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='das-host-phase-path-v56.', dir=tmp))
    print('Evidence:', work, flush=True)
    source = work / 'phase-v56.s'
    source.write_text('.text\n.entry start\nstart: movei 1,42\n halt\n',
                      encoding='ascii')
    bindir = work / 'bin'
    bindir.mkdir()
    (bindir / 'das').symlink_to(prefix / 'bin/das')
    # Record the actual phase filename before executing the real phase 2.
    record = work / 'phase-args.txt'
    wrapper = bindir / 'das2'
    wrapper.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > '
                       + shlex.quote(str(record)) + '\nexec '
                       + shlex.quote(str(prefix / 'bin/das2')) + ' "$@"\n',
                       encoding='ascii')
    wrapper.chmod(0o755)
    ref = work / 'reference-v56.dxr'
    subprocess.run([prefix / 'bin/das', '-P', '-O', ref, source],
                   check=True, timeout=30)
    expected = ref.read_bytes()
    cases = (('UPPER.DXR', 'UPPER.D2R'), ('UPPER.DOBJ', 'UPPER.O2R'),
             ('UPPER.other', 'UPPER.other.D2R'), ('UPPER.dxr', 'UPPER.dxr.D2R'),
             ('UPPER.dobj', 'UPPER.dobj.D2R'), ('UPPER.D2R', 'UPPER.D2R.D2R'))
    for i, (name, private) in enumerate(cases):
        # Separate directories prevent one output from being another case's
        # scratch file. Protect the other standard private-name family.
        case = work / ('case-%d-v56' % i)
        case.mkdir()
        out, scratch = case / name, case / private
        guards = [case / n for n in ('UPPER.D2R', 'UPPER.O2R')
                  if case / n not in (out, scratch)]
        for guard in guards:
            guard.write_bytes(b'preserved')
        subprocess.run([bindir / 'das', '-O', out, source],
                       check=True, timeout=30)
        assert record.read_text().splitlines() == ['-O', str(out), str(scratch)]
        assert out.read_bytes() == expected, name
        assert not scratch.exists(), private
        assert all(g.read_bytes() == b'preserved' for g in guards), name
        print(name, '->', private, 'PASS')
    print('%d/%d host phase naming and transport checks PASS' % (len(cases), len(cases)))


if __name__ == '__main__':
    main()
