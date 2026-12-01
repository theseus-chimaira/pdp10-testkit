#!/usr/bin/env python3
"""Reject ownership, registration and fixture drift in the phase transfer."""
import csv
import importlib.util
import os
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('boundary',
                                               ROOT / 'tools/test-testkit-boundary-v1.py')
boundary = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boundary)
ledger = list(csv.DictReader(boundary.PHASE_MOVES.open(), delimiter='\t'))
tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
tmp.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix='phase-ownership-v1.', dir=tmp) as scratch:
    standalone = Path(scratch) / 'pdp10-testkit'
    os_repo = Path(scratch) / 'daimos-testkit'
    os_repo.mkdir()
    for rel in ['SPECIAL_TESTS.tsv', str(boundary.PHASE_MOVES.relative_to(ROOT))] + [r['new_path'] for r in ledger]:
        target = standalone / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, target)
    with patch.object(boundary, 'PDP10', standalone), patch.object(
            boundary, 'PHASE_MOVES', standalone / boundary.PHASE_MOVES.relative_to(ROOT)):
        def check(expected=''):
            errors = []
            boundary.audit_phase_moves(os_repo, errors)
            if expected:
                assert any(expected in error for error in errors), errors
            else:
                assert not errors, errors
        check()
        fixture = next(r for r in ledger if r['new_path'].endswith('.c'))
        path = standalone / fixture['new_path']
        body = path.read_bytes()
        path.write_bytes(body + b'\n')
        check('transferred phase file changed')
        path.unlink()
        check('missing transferred phase file')
        path.write_bytes(body)
        duplicate = os_repo / fixture['old_path']
        duplicate.parent.mkdir(parents=True)
        duplicate.write_bytes(body)
        check('standalone phase file still in OS repo')
        duplicate.unlink()
        extra = path.with_name('unregistered-v1.c')
        extra.write_text('int x;\n', encoding='ascii')
        check('unregistered standalone phase file')
        extra.unlink()
        registry = standalone / 'SPECIAL_TESTS.tsv'
        original = registry.read_text()
        registry.write_text(original.replace('\thistorical\tmanual\t', '\thistorical\tyes\t', 1))
        check('standalone phase root must be explicitly manual')
        registry.write_text(original)
        check()
print('PASS: phase ownership and five rejection controls')
