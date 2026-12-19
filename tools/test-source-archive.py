#!/usr/bin/env python3
"""Check exact archived inputs and rejection of mismatched checkpoints."""
import hashlib
import importlib.util
import os
from pathlib import Path
import tempfile

root = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('runner', root / 'run-tests.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
tmp = Path(os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
tmp.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=tmp) as path:
    path = Path(path)
    src = 'tests/semantic/base/test.c'
    cell = dict(compiler='gcc', machine='pdp6', profile='gcc-pdp6-o0',
                archive_root=str(path / 'archive'))
    directory = runner.cell_dir(Path(cell['archive_root']), src, cell)
    asm = directory / 'asm' / 'test.s'
    asm.parent.mkdir(parents=True)
    asm.write_bytes(b'.text\nHALT\n')
    checkpoint = directory / 'status'
    status = ('test=%s\nmachine=pdp6\ncompiler=gcc\nprofile=gcc-pdp6-o0\n'
              'kind=sources\nstatus=compile_only\nasm=%s\n' % (src, asm))
    checkpoint.write_text(status)
    dest, log = path / 'copied.s', path / 'log'
    assert runner.archived_assembly(src, cell, dest, log) == 'pass'
    assert dest.read_bytes() == asm.read_bytes()
    assert hashlib.sha256(asm.read_bytes()).hexdigest() in log.read_text()
    for bad in (status.replace('machine=pdp6', 'machine=ka10'),
                status.replace('compile_only', 'pass'),
                status.replace(str(asm), str(dest)),
                status + 'companion=other.c\n'):
        checkpoint.write_text(bad)
        try:
            runner.archived_assembly(src, cell, dest, log)
        except ValueError:
            pass
        else:
            raise AssertionError('accepted invalid archived provenance')
    checkpoint.write_text(status)
    asm.unlink()
    try:
        runner.archived_assembly(src, cell, dest, log)
    except ValueError:
        pass
    else:
        raise AssertionError('accepted missing archived assembly')
print('PASS: archive input identity, hash and five rejection controls')
