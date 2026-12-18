#!/usr/bin/env python3
"""Fail-closed restart, worker, and compiler-exit accounting regression.

Uses synthetic checkpoints and a mocked command exit code.  Real GCC
compiler integration is checked separately and is not a prerequisite for
running the host verification suite.
"""

import contextlib
import csv
import importlib.util
import io
import os
from pathlib import Path
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))


def load_runner():
    path = ROOT / 'tools/run-tests.py'
    spec = importlib.util.spec_from_file_location('testkit_runner', str(path))
    runner = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    return runner


def require(value, description):
    if not value:
        raise AssertionError(description)


def test_restart_and_summary(runner, outroot):
    profiles = []
    src = 'tests/negative/upstream-gcc/gcc-dg-noncompile/20000901-1.c'
    for index, status in enumerate(('pass', 'compile_only', 'setup_fail',
                                    'running', 'unexpected_status', 'not_run')):
        profile = {'compiler': 'gcc', 'profile': 'gcc-pdp6-o2-%d' % index,
                   'machine': 'pdp6', 'arch': 'pdp6', 'family': 'native',
                   'opt': '-O2', 'kind': 'negative'}
        profiles.append((src, profile))
        if status != 'not_run':
            runner.write_status_file(
                outroot, [src, profile['machine'], profile['compiler'],
                          profile['profile'], profile['kind'], status,
                          '0.01', '', 'synthetic'])

    rows = runner.collect_selected_statuses(outroot, [], profiles)
    require([r['status'] for r in rows] ==
            ['pass', 'compile_only', 'setup_fail', 'running',
             'unexpected_status', 'not_run'], 'unexpected status census')
    counts = runner.status_counts(rows)
    require(runner.failure_count_from_counts(counts) == 4,
            'incomplete and unknown statuses must count as failures')
    failed = runner.write_failures(outroot, [], profiles)
    require(len(failed) == 4 and
            {r['status'] for r in failed} ==
            {'setup_fail', 'running', 'unexpected_status', 'not_run'},
            'failures.tsv silently lost an incomplete checkpoint')
    with (outroot / 'failures.tsv').open(encoding='utf8', newline='') as stream:
        recorded = list(csv.DictReader(stream, delimiter='\t'))
    require([r['status'] for r in recorded] == [r['status'] for r in failed],
            'persisted failure report disagrees with selected checkpoints')

    rerun, selected, account, _old = runner.plan_restart(
        outroot, [], profiles, skip_failures=True)
    require(not rerun and account['to_run'] == 3 and
            len(selected) == 3 and account['old_skipped'] == 3,
            '--skip-failures must retry running, invalid and missing cells')
    require({runner.read_cell_status(outroot, path, cell)['status']
             if runner.read_cell_status(outroot, path, cell) else 'not_run'
             for path, cell in selected} ==
            {'running', 'unexpected_status', 'not_run'},
            'retry selection lost incomplete checkpoints')

    rerun, selected, account, _old = runner.plan_restart(
        outroot, [], profiles, skip_failures=False)
    require(not rerun and account['to_run'] == 4 and
            len(selected) == 4 and account['old_skipped'] == 2,
            'default restart must also retry known failures')


def test_scan_progress(runner, outroot):
    source = 'tests/semantic/base/base_shift_defined_edges.c'
    cells = [(source, {'compiler': 'gcc', 'machine': 'pdp6',
                       'profile': 'scan-%d' % i, 'kind': 'semantic'})
             for i in range(4)]
    target = outroot / 'scan-progress'
    original_read = runner.read_cell_status
    original_hash = runner.compiler_stdlib_sha256
    reads = []
    hashes = []
    digest = ['a' * 64]

    def read(*args, **kwargs):
        reads.append(1)
        return original_read(*args, **kwargs)

    def hash_archive(prefix, compiler):
        hashes.append(compiler)
        return digest[0]

    runner.read_cell_status = read
    runner.compiler_stdlib_sha256 = hash_archive
    try:
        # Fresh directories must not perform one stat/open per cell.
        log = io.StringIO()
        with contextlib.redirect_stderr(log):
            rerun, _, counts, _ = runner.plan_restart(
                target, cells, [], False, progress='Restart scan')
        require(rerun == cells and counts['new_missing'] == 4 and
                not reads and not hashes, 'fresh scan performed checkpoint I/O')
        require('0/4' in log.getvalue() and '4/4' in log.getvalue() and
                '100.0%' in log.getvalue() and '\r' not in log.getvalue(),
                'redirected progress is not complete plain-text lines')

        for src, cell in cells:
            runner.write_status_file(target, [
                src, cell['machine'], cell['compiler'], cell['profile'],
                cell['kind'], 'pass', '0.1', '', 'synthetic'])
        hashes.clear()
        rerun, _, counts, _ = runner.plan_restart(target, cells, [], False)
        require(not rerun and counts['old_green'] == 4 and
                hashes == ['gcc'], 'runtime digest was not shared per scan')

        # A subsequent scan must not reuse a stale runtime fingerprint.
        digest[0] = 'b' * 64
        hashes.clear()
        rerun, _, counts, _ = runner.plan_restart(target, cells, [], False)
        require(rerun == cells and counts['new_missing'] == 4 and
                hashes == ['gcc'], 'changed archive did not invalidate PASS')
        hashes.clear()
        rows = runner.collect_selected_statuses(target, cells, [])
        require(all(r['status'] == 'not_run' for r in rows) and
                hashes == ['gcc'], 'final scan reused stale runtime digest')
        reads.clear()
        runner.write_failures(target, cells, [], selected_rows=rows)
        require(not reads, 'failure report scanned checkpoints twice')
    finally:
        runner.read_cell_status = original_read
        runner.compiler_stdlib_sha256 = original_hash


def test_missing_semantic_entry(runner, outroot):
    """Compile-only checkpoints must never satisfy runtime assertions."""
    from unittest.mock import patch
    source = 'tests/semantic/base/base_shift_defined_edges.c'
    cell = {'compiler': 'gcc', 'machine': 'pdp6', 'arch': 'pdp6',
            'profile': 'missing-main', 'kind': 'semantic'}
    target = outroot / 'missing-main'
    with patch.object(runner, 'compiler_stdlib_sha256', return_value='a' * 64):
        runner.write_status_file(target, [
            source, 'pdp6', 'gcc', cell['profile'], 'semantic',
            'compile_only', '0.1', '', 'synthetic'])
        require(runner.read_cell_status(target, source, cell) is None,
                'stale compile-only checkpoint credited as runtime success')

        def compile_stub(_cell, _src, output, _log, _bins):
            output.write_text('other_function:\n POPJ 17,\n')
            return 'pass'

        with patch.object(runner, 'compile_to_asm', side_effect=compile_stub):
            result = runner.run_semantic_cell(1, 1, source, cell, target,
                                              {}, None, announce=False)
        require(result == 'policy_fail', 'missing main silently passed')
        row = runner.read_cell_status(target, source, cell)
        require(row['status'] == 'policy_fail' and
                'no main entry point' in Path(row['report']).read_text(),
                'missing entry diagnostic not persisted')


def test_semantic_wall_budget(runner):
    """Slow-model host-time defaults must not change other budgets or overrides."""
    from unittest.mock import patch
    src = 'tests/semantic/upstream/generic/961017-2.c'
    with patch.dict(os.environ, {}, clear=True), \
            patch.object(runner, 'P10_TIMEOUT', '18'), \
            patch.object(runner, 'CELL_TIMEOUT', 20):
        for compiler in ('gcc', 'kcc'):
            require(runner.semantic_wall_budget(
                {'compiler':compiler,'emulator':'aap'}, src)==('600',602),
                'incorrect AAP wall budget')
            for backend in ('pdp6-rtl', 'ka10-rtl-ma10', 'ka10-rtl-161c',
                            'ka10-rtl', 'ks10-rtl'):
                require(runner.semantic_wall_budget(
                    {'compiler':compiler,'emulator':backend}, src)==('180',190),
                    'incorrect RTL wall budget: ' + backend)
        require(runner.semantic_wall_budget(
            {'compiler':'gcc','emulator':'simh'},src)==('18',20),
            'SIMH default changed')
        require(runner.semantic_wall_budget(
            {'compiler':'kcc','emulator':'simh'},src)==('60',62),
            'KCC wrap-test allowance lost')
        for key in ('P10_SWEEP_TIMEOUT','P10_SWEEP_CELL_TIMEOUT'):
            with patch.dict(os.environ, {key:'20'}):
                for backend in ('aap', 'pdp6-rtl', 'ka10-rtl-ma10',
                                'ka10-rtl-161c'):
                    require(runner.semantic_wall_budget(
                        {'compiler':'gcc','emulator':backend},src)==('18',20),
                        backend + ' ignored explicit wall limit')


def test_semantic_report_name(runner, outroot):
    """Use the launched run name for both report lookup and timeout classification."""
    from unittest.mock import patch
    sources = ('tests/semantic/base/base_shift_defined_edges.c',
               'tests/semantic/regression/gcc-pdp6-sret-overlap-v19.c')
    require(len(runner.safe_name(sources[0])) <= 48
            and len(runner.safe_name(sources[1])) > 48,
            'report-name fixture must cover both name domains')
    def compiled(_cell, _src, output, _log, _bins):
        output.write_text('.text\nmain:\n popj 17,\n', encoding='ascii')
        return 'pass'
    for src in sources:
        for rc in (0,1):
            cell = {'compiler':'gcc','profile':'report-name-%d'%rc,
                    'machine':'pdp6','arch':'pdp6','family':'native',
                    'opt':'-O2','kind':'semantic','emulator':'simh'}
            target=outroot/'report-name'
            def run(cmd, _cwd, _log, **kwargs):
                name=cmd[cmd.index('--name')+1]
                path=Path(cmd[cmd.index('--workdir')+1])/(name+'.report.txt')
                require(kwargs['done_report_path']==path, 'waited on wrong report path')
                path.write_text('========== p10run report ==========\n'
                                'machine=pdp6\nrc=%d\nresult=%s\n'
                                '========== simh output ==========\n'%
                                (124 if rc else 0,'FAIL' if rc else 'PASS'),encoding='ascii')
                return rc
            with patch.object(runner,'compile_to_asm',side_effect=compiled), \
                 patch.object(runner,'run_cmd',side_effect=run), \
                 patch.object(runner,'compiler_stdlib_env',return_value={}), \
                 patch.object(runner,'compiler_stdlib_archive',return_value=Path('mock.a')), \
                 patch.object(runner,'compiler_stdlib_sha256',return_value='a'*64):
                status=runner.run_semantic_cell(1,1,src,cell,target,
                                                {'p10run':Path('/unused')},None,announce=False)
                require(status==('timeout' if rc else 'pass'),'incorrect run classification')
                row=runner.read_cell_status(target,src,cell)
                require(row and Path(row['report']).name==runner.execution_name(src)+'.report.txt',
                        'checkpoint did not preserve actual report path')


def test_default_emulator_dispatch(runner):
    from unittest.mock import patch
    matrix = runner.emulator_matrix()
    require(runner.parse_args([]).emulator == 'all', 'default must run all backends')
    require(runner.parse_args(['--emulator', 'simh']).emulator == 'simh',
            'explicit backend ignored')

    def check(options, expected, rc=0):
        args = runner.parse_args(options)
        commands = []

        def launch(cmd):
            commands.append(cmd)
            return type('Result', (), {'returncode': rc})()

        with patch.object(runner.subprocess, 'run', side_effect=launch):
            with contextlib.redirect_stdout(io.StringIO()):
                result = runner.run_all_emulators(args, matrix)
        actual = [(cmd[cmd.index('--emulator') + 1],
                   cmd[cmd.index('--cpu') + 1]) for cmd in commands]
        require(actual == expected, 'wrong backend dispatch: ' + repr(actual))
        require(result == rc, 'lost child exit status')
        for cmd in commands:
            require(cmd[cmd.index('--jobs') + 1] == str(args.jobs),
                    'lost parallelism')

    expected = [('simh', 'ka10,ki10,ks10,pdp6'), ('aap', 'pdp6'),
                ('pcjs', 'ka10'), ('pdp10-js', 'ki10'), ('klh10', 'ks10'),
                ('klh10-its', 'ks10'), ('ts10', 'ks10'),
                ('pdp6-rtl', 'pdp6'), ('ka10-rtl-ma10', 'ka10'),
                ('ka10-rtl-161c', 'ka10')]
    check(['-j20'], expected)
    check(['--cpu', 'ka10'], [('simh', 'ka10'), ('pcjs', 'ka10'),
                            ('ka10-rtl-ma10', 'ka10'), ('ka10-rtl-161c', 'ka10')], rc=1)
    for kind in ('codegen', 'negative', 'diagnostic'):
        check(['--kind', kind], expected[:1])
    check(['--family', 'pdp10'],
          [item for item in expected if item[0] not in ('aap', 'pdp6-rtl')])
    with patch.object(runner.subprocess, 'run') as launch:
        with contextlib.redirect_stderr(io.StringIO()):
            for options in (['--cell-file', 'failures.tsv'],
                            ['--family', 'pdp10', '--cpu', 'pdp6']):
                try:
                    runner.run_all_emulators(runner.parse_args(options), matrix)
                except SystemExit as exc:
                    require(exc.code != 0, 'invalid selection passed')
                else:
                    raise AssertionError('invalid selection accepted')
        require(not launch.called, 'invalid selection launched a backend')


def test_linkage_selection(runner, outroot):
    source = 'tests/semantic/abi/varargs.c'
    args = runner.parse_args(['--source', source, '--cpu', 'pdp6',
                              '--compiler', 'gcc', '--opt', 'o2',
                              '--emulator', 'simh'])
    _, _, cells, other, missing, ignored = runner.select_matrix_cells(args)
    require(not other and not missing and not ignored and len(cells) == 2,
            'lost mixed linkage selection')
    require({c['companions'][0][1]['compiler'] for _, c in cells} == {'kcc', 'gcc'},
            'lost companion compiler')
    require(len({runner.cell_key(src, c) for src, c in cells}) == 2,
            'companion profiles share a checkpoint key')
    src, cell = next(x for x in cells if x[1]['companions'][0][1]['compiler'] == 'kcc')
    target = outroot / 'linkage'
    line = [src, cell['machine'], cell['compiler'], cell['profile'],
            'semantic', 'run_fail', '0.01', '', 'synthetic']
    runner.write_status_file(target, line, runner.companion_sources(cell))
    require(runner.read_cell_status(target, src, cell) is not None,
            'valid companion checkpoint rejected')
    require(runner.read_cell_status(target, src,
                                    dict(cell, companions=(('wrong.c', cell['companions'][0][1]),))) is None,
            'stale companion checkpoint accepted')
    failure = target / 'failures.tsv'
    runner.write_rows_tsv(failure, runner.FAILURE_FIELDS,
                          [dict(zip(runner.STATUS_FIELDS, line))])
    replay = runner.parse_args(['--emulator', 'simh', '--cell-file', str(failure)])
    _, _, selected, other, missing, ignored = runner.select_matrix_cells(replay)
    require(len(selected) == 1 and runner.cell_key(*selected[0]) ==
            runner.cell_key(src, cell), 'exact companion failure replay lost')


def test_multiunit_linkage(runner, outroot):
    source = 'tests/semantic/abi/runtime-helper.c'
    args = runner.parse_args(['--source', source, '--cpu', 'ka10',
                              '--compiler', 'gcc', '--opt', 'o2',
                              '--emulator', 'simh'])
    _, _, cells, other, missing, ignored = runner.select_matrix_cells(args)
    require(not other and not missing and not ignored and len(cells) == 1,
            'lost three-unit runtime linkage')
    src, cell = cells[0]
    units = cell['companions']
    require([p['compiler'] for _, p in units] == ['kcc', 'gcc'],
            'lost ordered compiler assignments')
    require([p['optname'] for _, p in units] == ['opt', 'o1'],
            'lost fixed companion optimizations')
    target = outroot / 'multiunit'
    line = [src, cell['machine'], cell['compiler'], cell['profile'],
            'semantic', 'run_fail', '0.01', '', 'synthetic']
    runner.write_status_file(target, line, runner.companion_sources(cell))
    require(runner.read_cell_status(target, src, cell) is not None,
            'valid multiunit checkpoint rejected')
    require(runner.read_cell_status(target, src,
                                    dict(cell, companions=units[::-1])) is None,
            'changed unit order reused an old checkpoint')
    failure = target / 'failures.tsv'
    runner.write_rows_tsv(failure, runner.FAILURE_FIELDS,
                          [dict(zip(runner.STATUS_FIELDS, line))])
    replay = runner.parse_args(['--emulator', 'simh', '--cell-file', str(failure)])
    _, _, selected, _, _, _ = runner.select_matrix_cells(replay)
    require(len(selected) == 1 and runner.cell_key(*selected[0]) ==
            runner.cell_key(src, cell), 'multiunit exact replay lost')
    candidates = {(p['compiler'], p['optname'], p['machine'], p['family']): p
                  for p in runner.all_profiles()}
    profile = next(p for p in runner.all_profiles()
                   if p['profile'] == 'gcc-base-o2' and p['machine'] == 'ka10')
    policy = runner.directives(runner.ROOT / source)
    both = dict(policy, **{'semantic-link-unit': [
        [units[0][0], 'kcc:opt', 'gcc:o1'],
        [units[1][0], 'kcc:opt', 'gcc:o1']]})
    expanded = list(runner.linkage_profiles(source, profile, both, candidates))
    require(len(expanded) == 4 and len({p['profile'] for p in expanded}) == 4,
            'independent companion choices collapsed')
    for invalid in ([[units[0][0], 'kcc:opt'], [units[0][0], 'gcc:o1']],
                    [[units[0][0]]], [[units[0][0], 'gcc:invalid']]):
        try:
            list(runner.linkage_profiles(source, profile,
                 dict(policy, **{'semantic-link-unit': invalid}), candidates))
        except ValueError:
            pass
        else:
            raise AssertionError('invalid multiunit policy accepted')


def test_assembly_selection(runner, outroot):
    from unittest.mock import patch
    src = 'tests/semantic/p10-ash-boundaries.s'
    args = runner.parse_args(['--source', src, '--cpu', 'pdp6',
                              '--emulator', 'simh'])
    _, _, cells, other, missing, ignored = runner.select_matrix_cells(args)
    require(not other and not missing and not ignored and len(cells) == 1,
            'standalone assembly duplicated by compiler profile')
    _, cell = cells[0]
    require(cell['compiler'] == 'asm' and cell['optname'] == 'none',
            'assembly assigned to C compiler')
    for compiler in ('gcc', 'kcc'):
        args.compiler = compiler
        _, _, selected, _, _, _ = runner.select_matrix_cells(args)
        require(not selected, 'assembly selected by C compiler filter')
    target = outroot / 'assembly'
    for mode, expected in (('missing-policy', 'policy_fail'),
                           ('malformed-policy', 'policy_fail'),
                           ('step-limit', 'timeout'), ('no-halt', 'run_fail'),
                           ('halt', 'pass')):
        def fake_read(path):
            if path == runner.ROOT / src:
                return ('; semantic-expect: fail_id=0\n'
                        '; semantic-step-limit: 150000\n' +
                        ('; semantic-expect: broken\n' if mode == 'malformed-policy' else '')
                        if mode != 'missing-policy' else '')
            return ''
        def launch(cmd, cwd, log, **kw):
            require('--expect' in cmd and '--step-limit' in cmd,
                    'assembly oracle not passed to p10run')
            name = cmd[cmd.index('--name')+1]
            report = Path(cmd[cmd.index('--workdir')+1]) / (name+'.report.txt')
            tail = ('Step expired, PC: 001000\n' if mode == 'step-limit' else
                    'HALT instruction\n' if mode == 'halt' else '')
            report.write_text('result=PASS\n'+tail, encoding='ascii')
            return 0
        with patch.object(runner, 'read_text', side_effect=fake_read), \
             patch.object(runner, 'run_cmd', side_effect=launch) as run, \
             patch.object(runner, 'compile_to_asm') as compile_c, \
             patch.object(runner, 'compiler_stdlib_env', return_value={}), \
             patch.object(runner, 'compiler_stdlib_sha256', return_value='a'*64):
            status = runner.run_semantic_cell(1, 1, src, cell, target,
                                               {'p10run': Path('/unused')}, None, False)
            require(status == expected, 'wrong assembly status: '+mode)
            require(not compile_c.called, 'assembly invoked a C compiler')
            if mode.endswith('policy'):
                require(not run.called, 'invalid assembly policy launched')
    line = [src, cell['machine'], 'asm', cell['profile'], 'semantic',
            'run_fail', '0.01', '', 'synthetic']
    runner.write_status_file(target, line)
    failure = target / 'failures.tsv'
    runner.write_rows_tsv(failure, runner.FAILURE_FIELDS,
                          [dict(zip(runner.STATUS_FIELDS, line))])
    replay = runner.parse_args(['--emulator', 'simh', '--cell-file', str(failure)])
    _, _, selected, _, _, _ = runner.select_matrix_cells(replay)
    require(len(selected) == 1 and runner.cell_key(*selected[0]) ==
            runner.cell_key(src, cell), 'assembly failure replay lost')


def test_overall_progress(runner):
    from unittest.mock import patch
    matrix = runner.emulator_matrix()
    # Real matrix selection; the same native source has four SIMH cells
    # and one cell per alternate backend at GCC O2.
    args = runner.parse_args([
        '--compiler', 'gcc', '--family', 'native', '--opt', 'o2',
        '--source', 'tests/semantic/base/base_shift_defined_edges.c'])
    commands = []
    # A test failure counts as processed; an aborted backend does not.
    codes = iter([1, 2, 0, 0, 0, 0, 0, 0, 0, 0])

    def launch(cmd):
        offset = cmd.index('--overall-v1')
        commands.append(tuple(map(int, cmd[offset + 1:offset + 4])))
        return type('Result', (), {'returncode': next(codes)})()

    output = io.StringIO()
    progress = io.StringIO()
    with patch.object(runner.subprocess, 'run', side_effect=launch):
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(progress):
            result = runner.run_all_emulators(args, matrix)
    require(result == 2, 'aggregate lost backend setup failure')
    require(commands == [(13, 0, 4), (13, 4, 1), (13, 4, 1),
                         (13, 5, 1), (13, 6, 1), (13, 7, 1),
                         (13, 8, 1), (13, 9, 1), (13, 10, 1), (13, 11, 1)], 'incorrect overall progress offsets')
    require('Overall selected cells: 13 across 10 backends' in output.getvalue(),
            'missing total before execution')
    require('12/13' in progress.getvalue() and
            'Backend incomplete: aap' in progress.getvalue(),
            'aborted backend falsely counted as completed')

    progress = io.StringIO()
    # Two earlier cells and one skipped checkpoint in the current
    # backend are credited before the first newly executed cell.
    bar = runner.SweepProgress('Execution test', 2, stream=progress,
                               overall=(10, 3))
    bar.update(0, force=True)
    bar.update(2, final=True)
    log = progress.getvalue()
    require('3/10' in log and '5/10' in log and
            '0/2' in log and '2/2' in log and '\r' not in log,
            'incorrect aggregate/local redirected progress')


def test_terminal_progress(runner):
    """Use a real PTY with LF-only output and stdout redirected."""
    import fcntl
    import struct
    import termios
    from unittest.mock import patch

    master, slave = os.openpty()

    def resize(columns, rows=24):
        fcntl.ioctl(slave, termios.TIOCSWINSZ,
                    struct.pack('HHHH', rows, columns, 0, 0))

    def read_frame():
        data = bytearray()
        while True:
            try:
                block = os.read(master, 4096)
            except BlockingIOError:
                break
            if not block:
                break
            data.extend(block)
        return data.decode('ascii')

    try:
        # Without ONLCR a bare LF leaves the cursor in its old column.
        attrs = termios.tcgetattr(slave)
        attrs[1] &= ~termios.OPOST
        termios.tcsetattr(slave, termios.TCSANOW, attrs)
        os.set_blocking(master, False)
        resize(80)
        with os.fdopen(os.dup(slave), 'w', encoding='ascii', newline='') as terminal:
            with patch.dict(os.environ, {'TERM': 'xterm', 'COLUMNS': '200'}):
                with contextlib.redirect_stdout(io.StringIO()):
                    bar = runner.SweepProgress('Execution simh', 138201,
                                               stream=terminal,
                                               overall=(251110, 0))
                    bar.update(12345, 'pass=12340 compile_only=4 fail=1',
                               force=True)
                    frame = read_frame()
                    require(frame.startswith('\rOverall processed') and
                            '\r\nExecution simh' in frame,
                            'progress rows do not start at column zero')
                    require(all(len(row.strip('\r')) < 80
                                for row in frame.split('\r\n')),
                            'progress used stdout width rather than stderr PTY')

                    # Redraw at the same size, then clear before a diagnostic.
                    bar.update(12346, force=True)
                    frame = read_frame()
                    require(frame.startswith('\r\x1b[2K\x1b[1A\r\x1b[2K'),
                            'same-size redraw failed to clear both rows')
                    bar.clear()
                    terminal.write('test failure\r\n')
                    terminal.flush()
                    frame = read_frame()
                    require(frame.endswith('\x1b[2Ktest failure\r\n'),
                            'failure message not separated from progress')
                    bar.update(12347, force=True)
                    require(read_frame().startswith('\rOverall processed'),
                            'progress did not restart after a failure')

                    # A narrower window can reflow old lines. Never cursor-up
                    # over them using the old layout.
                    resize(60)
                    bar.update(12348, force=True)
                    frame = read_frame()
                    require(frame.startswith('\r\n\rOverall processed') and
                            '\x1b[1A' not in frame and
                            '\r\nExecution simh' in frame,
                            'resize erased rows using stale terminal geometry')
                    require(all(len(row.strip('\r')) < 60
                                for row in frame.split('\r\n')),
                            'redraw did not honor resized PTY')
                    bar.update(12349, final=True)
                    frame = read_frame()
                    require(frame.endswith('\r\n') and not bar.lines,
                            'final progress did not release its terminal rows')
    finally:
        os.close(slave)
        os.close(master)


def test_worker_failure(runner, outroot):
    source = 'tests/negative/upstream-gcc/gcc-dg-noncompile/20001228-1.c'
    cell = {'compiler': 'gcc', 'profile': 'gcc-pdp6-o2',
            'machine': 'pdp6', 'arch': 'pdp6', 'family': 'native',
            'opt': '-O2', 'kind': 'negative'}
    original = runner.run_negative_cell

    def fail(*_args, **_kwargs):
        raise RuntimeError('injected worker failure')

    runner.run_negative_cell = fail
    try:
        task = (1, 1, 'negative', source, cell, outroot, {}, None)
        result = runner.run_cell_worker(task)
        require(result[6] == 'setup_fail' and
                'injected worker failure' in result[7],
                'worker exception returned a success result')
        checkpoint = runner.read_cell_status(outroot, source, cell)
        require(checkpoint and checkpoint['status'] == 'setup_fail',
                'worker exception did not persist a failing checkpoint')
        log_path = runner.cell_dir(outroot, source, cell) / 'cell.log'
        require('WORKER_EXCEPTION' in log_path.read_text(encoding='utf8'),
                'worker exception log not persisted')
        require(runner.failure_count_from_counts({'setup_fail': 1}) == 1,
                'worker setup failure did not count as a failure')

        # The sequential and parallel paths share run_cell_worker; the
        # sequential scheduler must also record the failure, not raise it.
        with contextlib.redirect_stdout(io.StringIO()):
            _total, passed, only, failed = runner.run_cells_parallel(
                [], [(source, cell)], outroot, {}, None, jobs=1)
        require((_total, passed, only, failed) == (1, 0, 0, 1),
                'sequential worker exception was not counted as failure')
    finally:
        runner.run_negative_cell = original


def test_reserved_compiler_exits(runner, outroot):
    # The GCC output is immaterial: the mocked command return code drives
    # the compile-to-assembler exit classification.
    source = 'tests/negative/upstream-gcc/gcc-dg-noncompile/20000901-1.c'
    cell = {'compiler': 'gcc', 'profile': 'gcc-pdp6-o2',
            'machine': 'pdp6', 'arch': 'pdp6', 'family': 'native',
            'opt': '-O2', 'kind': 'negative'}
    asm = outroot / 'synthetic.s'
    asm.write_text('move 1,2\n', encoding='ascii')
    log = outroot / 'synthetic.log'
    original = runner.run_cmd
    try:
        for rc, expected in ((0, 'pass'), (1, 'fail'),
                             (124, 'timeout'), (125, 'setup_fail'),
                             (126, 'setup_fail'), (127, 'setup_fail'),
                             (128, 'signal'), (139, 'signal'),
                             (-11, 'signal')):
            runner.run_cmd = lambda *_args, **_kwargs: rc
            observed = runner.compile_to_asm(
                cell, source, asm, log, {'gcc': Path('/nonexistent-gcc')})
            require(observed == expected,
                    'compiler exit %d incorrectly classified as %s' %
                    (rc, observed))
    finally:
        runner.run_cmd = original

    require([runner.compile_failure_status(s) for s in
             ('fail', 'no_output', 'timeout', 'setup_fail', 'signal')] ==
            ['compile_fail', 'compile_fail', 'timeout',
             'setup_fail', 'compiler_ice'],
            'failed compilation lost setup/signal classification')
    require(runner.compile_failure_status(
                'fail', 'source.c:11: Internal compiler error in '
                'instantiate_virtual_regs_1, at function.c:4444\n') ==
            'compiler_ice',
            'source-located GCC 3.2 ICE must not be called compile_fail')
    require(runner.compile_failure_status(
                'fail', 'source.c:11: syntax error before a variable\n') ==
            'compile_fail',
            'ordinary compiler rejection must not become an ICE')
    require([runner.p10run_failure_status(rc, diagnostic) for rc, diagnostic in
             ((0, ''), (1, 'dlink: undefined symbol\np10run: link failed\n'),
              (1, 'FAIL: __test_exit: got 1 expected 0\n'),
              (124, 'p10run: link failed\n'),
              (125, ''), (126, ''), (127, ''),
              (-9, ''), (139, ''),
              (127, 'p10run: link failed\n'))] ==
            ['pass', 'link_fail', 'run_fail', 'timeout',
             'setup_fail', 'setup_fail', 'setup_fail',
             'setup_fail', 'setup_fail', 'setup_fail'],
            'p10run link, guest assertion, launcher and timeout are conflated')
    require('link_fail' in runner.FAIL_STATUSES,
            'linker failures must not be skipped as unknown status')
    report = outroot / 'step-exhausted.report.txt'
    report.write_text('Step expired, PC: 001256 (JUMPGE 6,1260)\n',
                      encoding='ascii')
    require(runner.p10run_step_limit_exhausted(report),
            'SIMH step exhaustion not detected')
    require(runner.p10run_failure_status(
                1, 'FAIL: __test_exit: got 1 expected 0\n',
                runner.p10run_step_limit_exhausted(report)) == 'timeout',
            'unfinished simulator steps classified as guest assertion')
    require(runner.p10run_failure_status(
                1, 'p10run: link failed\n', True) == 'link_fail',
            'step budget masked an actual link failure')
    report.write_text('HALT instruction, PC: 000000\n', encoding='ascii')
    require(not runner.p10run_step_limit_exhausted(report) and
            runner.p10run_failure_status(1, '', False) == 'run_fail',
            'guest abort falsely classified as step exhaustion')
    report.write_text(
        '========== p10run report ==========\n'
        'machine=pdp6\nrc=124\nresult=FAIL\n'
        '========== simh output ==========\nPC: 001000\n',
        encoding='ascii')
    require(runner.p10run_simulator_wall_timeout(report),
            'SIMH rc=124 report not classified as timeout')
    require(runner.p10run_failure_status(
                1, 'FAIL: SIMH exited with status 124\n',
                runner.p10run_simulator_wall_timeout(report)) == 'timeout',
            'p10run exit 1 with SIMH wall timeout mistaken for guest failure')
    report.write_text(
        '========== p10run report ==========\n'
        'machine=pdp6\nrc=124\nresult=PASS\n'
        '========== simh output ==========\n',
        encoding='ascii')
    require(not runner.p10run_simulator_wall_timeout(report),
            'invalid PASS report with rc=124 accepted as SIMH timeout')
    report.write_text(
        '========== p10run report ==========\n'
        'machine=pdp6\nrc=0\nresult=FAIL\n'
        '========== simh output ==========\n'
        'HALT instruction, PC: 000000\n',
        encoding='ascii')
    require(not runner.p10run_simulator_wall_timeout(report),
            'completed guest abort classified as SIMH timeout')


def test_kcc_dimode_helper_ownership(runner):
    """Four compiler helper entrypoints share one real installed source."""
    symbols = ('__kcc_divdi3', '__kcc_moddi3',
               '__kcc_udivdi3', '__kcc_umoddi3')
    for symbol in symbols:
        require(symbol in runner.KCC_RUNTIME_SYMBOLS,
                'missing KCC DImode runtime helper ownership: ' + symbol)
        require(runner.kcc_runtime_fragment_name('pdp6', symbol) ==
                'kccrt-dimode-div.s', 'wrong DImode member: ' + symbol)
    files, error = runner.kcc_runtime_fragments('pdp6', symbols)
    require(error is None and len(files) == 1,
            'installed DImode runtime helper unavailable or duplicated')
    require(all(runner.runtime_defines_symbol(runner.read_text(files[0]), sym)
                for sym in symbols), 'installed DImode entrypoint absent')


def test_kcc_df_helper_ownership(runner):
    symbols = ("__kcc_dfadd_rt", "__kcc_dfsub_rt",
               "__kcc_dfmul_rt", "__kcc_dfdiv_rt")
    files, error = runner.kcc_runtime_fragments("pdp6", symbols)
    require(error is None and len(files) == 4,
            "D-format core or operation member missing or duplicated")
    for sym in symbols:
        require(any(runner.runtime_defines_symbol(runner.read_text(f), sym)
                    for f in files), "D-format entrypoint absent: " + sym)
    files, error = runner.kcc_runtime_fragments("ka10", symbols[:1])
    require(error is None and len(files) == 2,
            "D-format add must select only add and core")


def test_preserve_first_missing_libc_error(runner, outroot):
    """A valid KCC runtime helper cannot erase an earlier libc setup error."""
    source = 'tests/semantic/kcc-libc-freestanding-v1.c'
    cell = {'compiler': 'kcc', 'profile': 'kcc-pdp6-noopt',
            'machine': 'pdp6', 'arch': 'pdp6', 'family': 'native',
            'optname': 'noopt', 'kind': 'semantic'}
    old_compile = runner.compile_to_asm
    old_find = runner.find_kcc_freestanding
    old_cmd = runner.run_cmd

    def compiled(_cell, _source, asm, _log, _bins):
        asm.write_text('.text\nmain:\n pushj 17,memcpy\n'
                       ' pushj 17,__kcc_umoddi3\n popj 17,\n',
                       encoding='ascii')
        return 'pass'

    def forbidden(*_args, **_kwargs):
        raise AssertionError('p10run launched after missing libc member')

    try:
        runner.compile_to_asm = compiled
        runner.find_kcc_freestanding = lambda _name: None
        runner.run_cmd = forbidden
        status = runner.run_semantic_cell(
            1, 1, source, cell, outroot, {'p10run': Path('/unused')},
            None, announce=False)
        require(status == 'setup_fail',
                'later KCC runtime success erased a missing-libc failure')
        log = runner.cell_dir(outroot, source, cell) / 'cell.log'
        require('missing kcc freestanding libc fragment' in
                log.read_text(encoding='utf8'),
                'first missing-libc setup diagnostic was lost')
    finally:
        runner.compile_to_asm = old_compile
        runner.find_kcc_freestanding = old_find
        runner.run_cmd = old_cmd


def test_missing_gcc_libc_error(runner, outroot):
    """Missing GCC runtime members must identify the failed prerequisite."""
    source = 'tests/todo/generic/991112-1.c'
    cell = {'compiler': 'gcc', 'profile': 'gcc-pdp6-o0',
            'machine': 'pdp6', 'arch': 'pdp6', 'family': 'native',
            'opt': '-O0', 'kind': 'semantic'}
    old_compile = runner.compile_to_asm
    old_find = runner.find_gcc_freestanding
    old_cmd = runner.run_cmd

    def compiled(_cell, _source, asm, _log, _bins):
        asm.write_text('.text\nmain:\n pushj 17,isprint\n popj 17,\n',
                       encoding='ascii')
        return 'pass'

    def forbidden(*_args, **_kwargs):
        raise AssertionError('p10run launched after missing GCC libc member')

    try:
        runner.compile_to_asm = compiled
        runner.find_gcc_freestanding = lambda _name: None
        runner.run_cmd = forbidden
        status = runner.run_semantic_cell(
            1, 1, source, cell, outroot, {'p10run': Path('/unused')},
            None, announce=False)
        require(status == 'setup_fail', 'missing GCC member not a setup failure')
        log = runner.cell_dir(outroot, source, cell) / 'cell.log'
        require('SETUP_FAIL missing gcc freestanding libc fragment: '
                'kcc-libc-ctype-c-locale.s' in log.read_text(encoding='utf8'),
                'missing GCC member diagnostic was lost')
    finally:
        runner.compile_to_asm = old_compile
        runner.find_gcc_freestanding = old_find
        runner.run_cmd = old_cmd


def test_real_negative_policy_path(runner, outroot):
    """Use the actual negative runner, faking only the compiler invocation."""
    source = 'tests/negative/upstream-gcc/gcc-dg-noncompile/20010425-1.c'
    cell = {'compiler': 'gcc', 'profile': 'gcc-pdp6-o0',
            'machine': 'pdp6', 'arch': 'pdp6', 'family': 'native',
            'opt': '-O0', 'kind': 'negative'}
    original = runner.compile_to_asm
    cases = (
        ('fail', 'a.c:7: syntax error before `x\'\n', 'pass'),
        ('fail', 'a.c:7: warning: implicit declaration\n', 'policy_fail'),
        ('fail', 'a.c:7: syntax error\ngcc: cannot find cc1\n', 'policy_fail'),
        ('setup_fail', 'a.c:7: syntax error\n', 'setup_fail'),
        ('signal', 'a.c:7: syntax error\n', 'compiler_ice'),
        ('timeout', 'a.c:7: syntax error\n', 'timeout'),
        ('pass', '', 'unexpected_compile_success'),
    )
    try:
        for compile_result, diagnostics, expected_status in cases:
            def compile_stub(_cell, _source, _asm, log, _bins):
                log.write_text(diagnostics, encoding='ascii')
                return compile_result

            runner.compile_to_asm = compile_stub
            actual = runner.run_negative_cell(
                1, 1, source, cell, outroot, {}, announce=False)
            require(actual == expected_status,
                    'negative runner accepted wrong classification: ' +
                    compile_result + '/' + expected_status + '/' + actual)
            row = runner.read_cell_status(outroot, source, cell)
            require(row and row['status'] == expected_status,
                    'negative runner did not persist its final status')
    finally:
        runner.compile_to_asm = original


def test_optional_symbol_visibility(runner):
    """An optional simulator observation requires a public definition."""
    for assembly, expected in (
            ('got:\n .space 4\n', False),
            ('got:\n .space 4\n .globl got\n', True),
            ('.global other, got\ngot:\n .space 4\n', True),
            (' .comm got,4\n', True),
            (' .lcomm got,4\n', False),
            (' .globl got\n', False),
            (' .globl got1\ngot:\n .space 4\n', False)):
        require(runner.exported_label_exists(assembly, 'got') == expected,
                'incorrect optional symbol visibility: ' + repr(assembly))


def main():
    # A host-side test exercises only runner logic, not the installed
    # cross-compiler.  The runner still needs a prefix while importing.
    os.environ.setdefault('PDP10_PREFIX', str(Path.home() / 'cross'))
    runner = load_runner()
    scratch = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    scratch.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='runner-accounting-',
                                     dir=scratch) as root:
        outroot = Path(root)
        test_restart_and_summary(runner, outroot)
        test_scan_progress(runner, outroot)
        test_missing_semantic_entry(runner, outroot)
        test_semantic_wall_budget(runner)
        test_semantic_report_name(runner, outroot)
        test_default_emulator_dispatch(runner)
        test_linkage_selection(runner, outroot)
        test_multiunit_linkage(runner, outroot)
        test_assembly_selection(runner, outroot)
        test_overall_progress(runner)
        test_terminal_progress(runner)
        test_worker_failure(runner, outroot)
        test_reserved_compiler_exits(runner, outroot)
        test_kcc_dimode_helper_ownership(runner)
        test_kcc_df_helper_ownership(runner)
        test_preserve_first_missing_libc_error(runner, outroot)
        test_missing_gcc_libc_error(runner, outroot)
        test_real_negative_policy_path(runner, outroot)
        test_optional_symbol_visibility(runner)
    print('Runner result accounting: PASS (restart, failures, workers, '
          'reserved compiler exit codes, KCC DImode helper ownership)')


if __name__ == '__main__':
    main()
