#!/usr/bin/env python3
"""Check the combined AAP optimization auditor and its fail-closed gates."""
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from decimal import Decimal
from importlib.machinery import SourceFileLoader
import importlib.util

HERE = Path(__file__).resolve().parent
AUDITOR = HERE / 'audit-optimization-quality-v3.py'
spec = importlib.util.spec_from_loader('audit', SourceFileLoader('audit', str(AUDITOR)))
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def verdict(rows, metric, **kwargs):
    return next(r for r in audit.comparisons(rows, **kwargs)
                if r['metric'] == metric)


def gates():
    old = dict(run='r', test='t.c', compiler='kcc', machine='pdp6',
               family='kcc-base', kind='semantic', opt='noopt', status='pass',
               library='a'*64, oracle='b'*64, model='c'*64,
               schema='p10perf-aap-v3', speed_status='measured',
               stack_status='measured', peak_stack_words=10,
               words=100, resident_words=200, ticks=1000)
    new = dict(old, opt='opt', words=90, resident_words=190, ticks=900)
    pair = [old, new]
    for metric in ('correctness', 'words', 'resident_words', 'ticks', 'peak_stack_words'):
        assert verdict(pair, metric, require_stack=True)['acceptance'] == 'pass'
    assert verdict([old, dict(new, words=100)], 'words')['acceptance'] == 'pass'
    assert verdict([old, dict(new, words=100)], 'words', strict_size=True)['acceptance'] == 'fail'
    assert verdict([old, dict(new, words=101)], 'words')['acceptance'] == 'fail'
    assert verdict([old, dict(new, resident_words=201)], 'resident_words')['acceptance'] == 'fail'
    assert verdict([old, dict(new, peak_stack_words=11)], 'peak_stack_words')['acceptance'] == 'fail'
    slower = [old, dict(new, ticks=1010)]
    assert verdict(slower, 'ticks')['acceptance'] == 'fail'
    assert verdict(slower, 'ticks', threshold=Decimal(1))['acceptance'] == 'pass'
    for field in ('model', 'schema', 'library', 'oracle', 'speed_status'):
        assert verdict([old, dict(new, **{field: 'different'})], 'ticks')['acceptance'] == 'unverified'
    for field in ('model', 'schema', 'library', 'oracle', 'speed_status', 'stack_status'):
        assert verdict([old, dict(new, **{field: 'different'})], 'peak_stack_words',
                       require_stack=True)['acceptance'] == 'unverified'
    assert verdict([old, dict(new, status='fail')], 'correctness')['acceptance'] == 'fail'
    assert verdict([old], 'correctness')['acceptance'] == 'unverified'
    try:
        list(audit.comparisons([old, new, new]))
    except ValueError:
        pass
    else:
        raise AssertionError('duplicate cell accepted')


def archive(root, opt, ticks, peak=3, model='a'*64, status='pass'):
    cell = root / 'cells' / opt
    folder = cell / 'run'
    folder.mkdir(parents=True)
    asm = cell / 'test.s'
    asm.write_text('; fixture\n')
    log = cell / 'cell.log'
    log.write_text('$ /bin/p10run --expect __test_exit=0 --expect got=7\n')
    (cell / 'status').write_text(
        'test=test.c\nmachine=pdp6\ncompiler=kcc\nprofile=kcc-base-%s\n'
        'kind=semantic\nstatus=%s\nasm=%s\nreport=%s\n'
        'runtime_library_sha256=%s\n' % (opt, status, asm, log, 'b'*64))
    if status != 'pass':
        return folder
    n = 5 if opt == 'noopt' else 4
    (folder / 'p10run-002-test.dobj').write_bytes(
        struct.pack('<5Q', audit.legacy.MAGIC, n << 18, 0, 0, 0) + b'\0'*(8*n))
    base, bss = 0o1000, 16
    first = (0o201 << 27) | (0o17 << 23) | (base+n-1)
    second = (0o505 << 27) | (0o17 << 23) | (0o1000000-bss)
    (folder / 'test.dxr').write_bytes(struct.pack(
        '<%dQ' % (n+4), audit.sixbit('DXR') << 18, (n << 18) | bss,
        (n << 18) | audit.sixbit('TX2'), first, second, *([0]*(n-2)), 0))
    (folder / 'test.report.txt').write_text(
        '========== p10run report ==========\n'
        'machine=pdp6\nstart=1000\nentry=1000\nemulator=aap\n'
        'termination=HALT\nrc=0\nresult=PASS\n\n'
        '========== aap output ==========\n'
        'P10RUN_STOP_V1 HALT 000000 3\n'
        'P10RUN_WORD_V1 0 001100 000000000000\n'
        'P10RUN_WORD_V1 1 001101 000000000007\n\n'
        '========== backend diagnostics ==========\n'
        'P10PERF_V3 %s 2 %d\nP10PERF_OP_V1 201 2 %d\n'
        'P10PERF_MEM_V2 0 0 0 2 0 0\nP10PERF_STACK_V3 16 %d\n'
        'P10PERF_END_V1\n' % (model, ticks, ticks, peak))
    return folder


def main():
    gates()
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='optimization-audit-test-v3.', dir=tmp) as d:
        root = Path(d)
        run = root / 'run-v1'
        archive(run, 'noopt', 100)
        folder = archive(run, 'opt', 90)
        analyzer = Path(os.environ['PDP10_PREFIX']) / 'bin/p10perf'
        def cli(name, rc, *extra):
            out = root / name
            p = subprocess.run([sys.executable, str(AUDITOR), '--run-dir', str(run),
                                '--out-dir', str(out), '--analyzer', str(analyzer),
                                '--require-stack', *extra], capture_output=True, text=True)
            assert p.returncode == rc, (name, p.returncode, p.stdout, p.stderr)
            return out
        result = cli('pass-v1', 0)
        assert 'Stack coverage: 2/2 cells' in (result/'summary.txt').read_text()
        assert len(audit.legacy.read_table(result/'opcodes.tsv')) == 2
        report = folder / 'test.report.txt'
        checkpoint = run / 'cells/opt/status'
        checkpoint.write_text(checkpoint.read_text().replace(
            'report=%s' % (run / 'cells/opt/cell.log'), 'report=%s' % report))
        cli('checkpoint-guest-report-v1', 0)
        original = report.read_text()
        report.write_text(original.replace('P10PERF_STACK_V3 16 3',
                                           'P10PERF_STACK_V3 16 4'))
        cli('stack-regression-v1', 1)
        report.write_text(original.replace('P10PERF_STACK_V3 16 3',
                                           'P10PERF_STACK_V3 unavailable'))
        cli('missing-stack-v1', 2)
        report.write_text(original.replace('P10PERF_STACK_V3 16 3',
                                           'P10PERF_STACK_V3 15 3'))
        cli('invalid-reservation-v1', 2)
        report.write_text(original.replace('a'*64, 'c'*64))
        cli('model-mismatch-v1', 2)
        report.write_text(original.replace('000000000007', '000000000006'))
        cli('wrong-oracle-v1', 2)
        # AAP reports expectations first and then diagnostic reads,
        # regardless of option ordering. Diagnostic values need not
        # match across optimization variants, but records must exist.
        log = run / 'cells/opt/cell.log'
        original_log = log.read_text()
        log.write_text(original_log.replace('--expect got=7', '--examine sink --expect got=7'))
        extended = original.replace('P10RUN_WORD_V1 1 001101 000000000007\n',
                                    'P10RUN_WORD_V1 1 001101 000000000007\n'
                                    'P10RUN_WORD_V1 2 001102 000000123456\n')
        report.write_text(extended)
        cli('diagnostic-examine-v1', 0)
        report.write_text(extended.replace('000000123456', '777777777777'))
        cli('different-diagnostic-v1', 0)
        report.write_text(original)
        cli('missing-examine-v1', 2)
        report.write_text(extended.replace('P10RUN_WORD_V1 2 ', 'P10RUN_WORD_V1 1 '))
        cli('duplicate-examine-index-v1', 2)
        report.write_text(extended.replace('000000123456', 'bad'))
        cli('malformed-examine-v1', 2)
        log.write_text(original_log)
        report.write_text(original)
        report.unlink()
        cli('missing-report-v1', 2)
        # A failed compile with no assembly or report is still a failure.
        status = run / 'cells/opt/status'
        status.write_text(status.read_text().replace('status=pass', 'status=fail'))
        cli('failed-cell-v1', 1)
    print('Unified optimization audit: PASS')


if __name__ == '__main__':
    main()
