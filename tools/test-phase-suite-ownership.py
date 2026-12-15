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
                                               ROOT / 'tools/test-testkit-boundary.py')
boundary = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boundary)
ledger = list(csv.DictReader(boundary.PHASE_MOVES.open(), delimiter='\t'))
tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
tmp.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix='phase-ownership.', dir=tmp) as scratch:
    standalone = Path(scratch) / 'pdp10-testkit'
    os_repo = Path(scratch) / 'daimos-testkit'
    os_repo.mkdir()
    live = [r for r in ledger if (ROOT / r['new_path']).is_file()]
    for rel in ['SPECIAL_TESTS.tsv', str(boundary.PHASE_MOVES.relative_to(ROOT))] + [r['new_path'] for r in live]:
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
        fixture = next(r for r in live if r['new_path'].endswith('.c'))
        path = standalone / fixture['new_path']
        body = path.read_bytes()
        path.write_bytes(body + b'\n')
        check('missing or changed live regression fixture')
        path.unlink()
        check('missing or changed live regression fixture')
        path.write_bytes(body)
        duplicate = os_repo / fixture['old_path']
        duplicate.parent.mkdir(parents=True)
        duplicate.write_bytes(body)
        check('standalone phase file still in OS repo')
        duplicate.unlink()
        retired = next(r for r in ledger if r not in live)
        revived = standalone / retired['new_path']
        revived.parent.mkdir(parents=True, exist_ok=True)
        revived.write_bytes(body)
        check('retired phase file still present')
        revived.unlink()
        extra = path.with_name('unregistered.c')
        extra.write_text('int x;\n', encoding='ascii')
        check('unregistered standalone phase file')
        extra.unlink()
        registry = standalone / 'SPECIAL_TESTS.tsv'
        original = registry.read_text()
        rows = original.splitlines()
        fields = rows[1].split('\t')
        fields[4] = 'historical'
        rows[1] = '\t'.join(fields)
        registry.write_text('\n'.join(rows) + '\n')
        check('historical phase runner still registered')
        registry.write_text(original)
        check()
print('PASS: phase ownership and six rejection controls')
