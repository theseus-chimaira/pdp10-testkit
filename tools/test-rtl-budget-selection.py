#!/usr/bin/env python3
"""Check backend-specific runtime-budget admission and overall counts."""
import contextlib
import importlib.util
import io
from pathlib import Path
from unittest.mock import patch

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('accounting', root / 'tools/test-runner-result-accounting.py')
accounting = importlib.util.module_from_spec(spec)
spec.loader.exec_module(accounting)
runner = accounting.load_runner()
for source in ('tests/todo/generic/20011008-3.c',
               'tests/semantic/upstream/generic/961017-2.c'):
    for include in (False, True):
        options = ['--source', source, '--compiler', 'gcc']
        if include:
            options.append('--include-rtl-too-long')
        args = runner.parse_args(options)
        commands = []
        def launch(cmd):
            commands.append(cmd)
            return type('Result', (), {'returncode': 0})()
        with patch.object(runner.subprocess, 'run', side_effect=launch):
            with contextlib.redirect_stdout(io.StringIO()):
                assert runner.run_all_emulators(args, runner.emulator_matrix()) == 0
        for cmd in commands:
            backend = cmd[cmd.index('--emulator') + 1]
            child = runner.parse_args(cmd[2:])
            _, _, cells, other, missing, ignored = runner.select_matrix_cells(child)
            assert not other and not missing and not ignored
            expected = 0 if backend in runner.RTL_BACKENDS and not include else (44 if backend == 'simh' else 8 if backend in ('aap', 'pdp6-rtl') else 12)
            assert len(cells) == expected == child.overall_v1[2]
            assert child.rtl_too_long_skipped == (8 if backend == 'pdp6-rtl' else 12) if backend in runner.RTL_BACKENDS and not include else child.rtl_too_long_skipped == 0
            assert all(cell['matrix_status'] == 'rtl_too_long' for _, cell in cells)
print('RTL budget selection: PASS')
