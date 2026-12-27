#!/usr/bin/env python3
"""Check the combined AAP optimization auditor and its fail-closed gates."""
import argparse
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
    simh = [dict(r, schema='simh-time') for r in slower]
    assert verdict(simh, 'ticks')['verdict'] == 'regressed'
    assert verdict(simh, 'ticks')['acceptance'] == 'diagnostic'
    assert verdict(simh, 'ticks', threshold=Decimal(1))['acceptance'] == 'diagnostic'
    for field in ('model', 'schema', 'library', 'oracle', 'speed_status'):
        assert verdict([old, dict(new, **{field: 'different'})], 'ticks')['acceptance'] == 'unverified'
    for field in ('model', 'schema', 'library', 'oracle', 'speed_status', 'stack_status'):
        assert verdict([old, dict(new, **{field: 'different'})], 'peak_stack_words',
                       require_stack=True)['acceptance'] == 'unverified'
    assert verdict([old, dict(new, status='fail')], 'correctness')['acceptance'] == 'fail'
    assert verdict([old], 'correctness')['acceptance'] == 'unverified'

    # An explicitly approved profile-conditioned test remains a
    # correctness test, even when its size, timing or stack changes.
    conditioned = [dict(old, test='tests/semantic/upstream/extensions/20010119-1.c',
                        compiler='gcc', family='gcc-base', opt='o0'),
                   dict(new, test='tests/semantic/upstream/extensions/20010119-1.c',
                        compiler='gcc', family='gcc-base', opt='o1', words=200,
                        resident_words=300, ticks=2000, peak_stack_words=20)]
    results = list(audit.comparisons(conditioned))
    assert len(results) == 1 and results[0]['metric'] == 'correctness'
    assert results[0]['acceptance'] == 'pass'
    conditioned[1]['status'] = 'fail'
    results = list(audit.comparisons(conditioned))
    assert len(results) == 1 and results[0]['acceptance'] == 'fail'

    # Os must not consume more RAM than O1.  Its speed is a diagnostic
    # because the two profiles optimize different objectives.
    o1 = dict(old, compiler='gcc', family='gcc-base', opt='o1')
    os = dict(o1, opt='os', words=90, resident_words=190,
              peak_stack_words=9, ticks=1200)
    for metric in ('words', 'resident_words', 'peak_stack_words'):
        r = verdict([o1, os], metric)
        assert (r['baseline'], r['candidate'], r['acceptance']) == (
            'o1', 'os', 'pass')
        assert verdict([o1, dict(os, **{metric: o1[metric]})],
                       metric)['acceptance'] == 'pass'
        assert verdict([o1, dict(os, **{metric: o1[metric] + 1})],
                       metric)['acceptance'] == 'fail'
    r = verdict([o1, os], 'ticks')
    assert (r['baseline'], r['candidate'], r['verdict'], r['acceptance']) == (
        'o1', 'os', 'regressed', 'diagnostic')
    assert verdict([o1, dict(os, stack_status='unavailable')],
                   'peak_stack_words')['acceptance'] == 'unverified'
    assert verdict([o1, dict(os, library='different')], 'words')['acceptance'] == 'unverified'
    assert verdict([o1, dict(os, status='fail')], 'correctness')['acceptance'] == 'fail'
    assert verdict([o1, os], 'resident_words', size_only=True)['acceptance'] == 'pass'
    assert not any(r['metric'] == 'ticks'
                   for r in audit.comparisons([o1, os], size_only=True))

    # O2 may trade code and resident size for execution speed.
    o2 = dict(o1, opt='o2', words=110, resident_words=210, text=80, ticks=900)
    for size_only in (False, True):
        for metric in ('words', 'resident_words'):
            r = verdict([o1, o2], metric, size_only=size_only)
            assert (r['verdict'], r['rule'], r['acceptance']) == (
                'regressed', 'diagnostic', 'diagnostic')
    assert verdict([o1, o2], 'ticks')['acceptance'] == 'pass'
    assert verdict([o1, dict(o2, ticks=1001)], 'ticks')['acceptance'] == 'fail'
    assert verdict([o1, dict(o2, status='fail')], 'correctness')['acceptance'] == 'fail'
    assert verdict([o1, dict(o2, peak_stack_words=11)],
                   'peak_stack_words', require_stack=True)['acceptance'] == 'fail'

    # Size and execution speed have opposite objectives across -O2/-Os.
    speed = dict(old, compiler='gcc', family='gcc-base', opt='o2',
                 words=100, resident_words=200, text=80, ticks=900)
    size = dict(speed, opt='os', words=90, resident_words=190,
                text=70, ticks=1000)
    for size_only in (False, True):
        for metric in ('words', 'resident_words', 'text'):
            r = verdict([speed, size], metric, size_only=size_only)
            assert (r['baseline'], r['candidate'], r['delta']) == ('o2', 'os', -10)
            assert r['acceptance'] == ('diagnostic' if metric == 'text' else 'pass')
        for metric in ('words', 'resident_words'):
            assert verdict([speed, dict(size, **{metric: speed[metric]})],
                           metric, size_only=size_only)['acceptance'] == 'pass'
            assert verdict([speed, dict(size, **{metric: speed[metric] + 1})],
                           metric, size_only=size_only)['acceptance'] == 'fail'
        r = verdict([speed, dict(size, status='fail')], 'words', size_only=size_only)
        assert r['before_status'] == 'pass' and r['after_status'] == 'fail'
        assert r['acceptance'] == 'unverified'
    r = verdict([speed, size], 'ticks')
    assert (r['baseline'], r['candidate'], r['delta'], r['acceptance']) == (
        'os', 'o2', -100, 'pass')
    assert verdict([dict(speed, ticks=1001), size], 'ticks')['acceptance'] == 'fail'
    r = verdict([speed, size], 'peak_stack_words', require_stack=True)
    assert (r['baseline'], r['candidate']) == ('os', 'o2')
    assert verdict([dict(speed, peak_stack_words=11), size], 'peak_stack_words',
                   require_stack=True)['acceptance'] == 'fail'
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


def additional_gates(root, analyzer):
    # p10run's stem_name() truncates the basename to MAX_NAME-1 bytes.
    # Long imported test names must resolve the actual numbered object,
    # without accepting an unrelated object from the same directory.
    long_run = root / 'long-stem'
    folder = archive(long_run, 'opt', 90)
    cell = folder.parent
    name = 'x' * 100
    asm = cell / (name + '.s')
    (cell / 'test.s').rename(asm)
    obj = folder / ('p10run-002-' + name[:79] + '.dobj')
    (folder / 'p10run-002-test.dobj').rename(obj)
    status = cell / 'status'
    status.write_text(status.read_text().replace(str(cell / 'test.s'), str(asm)))
    perf = audit.load('perf', analyzer)
    assert next(audit.scan_run(long_run, perf))['resident_status'] == 'archived'
    obj.rename(folder / 'p10run-002-unrelated.dobj')
    assert next(audit.scan_run(long_run, perf))['resident_status'] == 'unverified'

    # Three separately compiled units, fixed KCC and GCC providers.
    run = root / 'multiunit'
    for opt, count in (('noopt', 5), ('opt', 4)):
        folder = archive(run, opt, 90)
        cell = folder.parent
        asm = cell / 'test.s'
        status = cell / 'status'
        status.write_text(status.read_text().replace(
            'profile=kcc-base-'+opt, 'profile=kcc-base-'+opt+'-with-kcc-opt-with-gcc-o1') +
            'companion=first.c second.c\n')
        units = [asm, cell / 'companion-1.s', cell / 'companion-2.s']
        for index, n in ((1, 7), (2, 9)):
            units[index].write_text('; fixed provider\n')
            (folder / ('p10run-%03d-companion-%d.dobj' % (index+2, index))).write_bytes(
                struct.pack('<5Q', audit.legacy.MAGIC, n << 18, 0, 0, 0) + b'\0'*(8*n))
        log = cell / 'cell.log'
        log.write_text('companion=first.c profile=kcc-base-opt\n'
                       'companion=second.c profile=gcc-base-o1\n' +
                       log.read_text().rstrip() + ' ' + ' '.join(map(str, units)) + '\n')
        image = folder / 'test.dxr'
        data = bytearray(image.read_bytes())
        # Current canonical TEXT,,STACK, not the historical TX2 marker.
        struct.pack_into('<Q', data, 16, (count << 18) | 16)
        image.write_bytes(data)
        report = folder / 'test.report.txt'
        report.write_text(report.read_text())
    perf = audit.load('perf', analyzer)
    rows = list(audit.scan_run(run, perf))
    assert len(rows) == 2
    assert {r['opt']: r['words'] for r in rows} == {'noopt': 21, 'opt': 20}
    assert all(r['companion_words'] == 16 and r['oracle_status'] == 'verified' for r in rows)
    assert rows[0]['companion_digest'] == rows[1]['companion_digest']
    assert verdict(rows, 'words', size_only=True)['acceptance'] == 'pass'
    assert verdict([rows[0], dict(rows[1], companion_digest='c'*64)], 'words',
                   size_only=True)['verdict'] == 'companion_unverified'
    assert not any(r['metric'] == 'ticks' for r in audit.comparisons(rows, size_only=True))
    def size_cli(name, rc, *extra):
        p = subprocess.run([sys.executable, str(AUDITOR), '--run-dir', str(run),
                            '--out-dir', str(root/name), '--analyzer', str(analyzer),
                            '--size-only', *extra], capture_output=True, text=True)
        assert p.returncode == rc, (name, p.returncode, p.stdout, p.stderr)
    size_cli('multiunit-pass', 0)
    folder = run / 'cells/opt/run'
    obj = folder / 'p10run-004-companion-2.dobj'
    original = obj.read_bytes()
    obj.unlink()
    size_cli('missing-companion', 2)
    obj.write_bytes(original)
    image = folder / 'test.dxr'
    report = folder / 'test.report.txt'
    image.write_bytes(image.read_bytes())
    report.write_text(report.read_text())
    data = bytearray(image.read_bytes())
    struct.pack_into('<Q', data, 16, 4 << 18)
    image.write_bytes(data)
    report.write_text(report.read_text())
    size_cli('invalid-stack-header', 2)

    # Real native report schema with both IT0 and MA10 grant totals.
    # The observer's normal interval records are accepted only with
    # a matching model, complete counts and no special control records.
    for memory, label, tag in (('ma10', 'MA10-EXPERIMENTAL', 'MA10_EXPERIMENTAL'),
                                ('161c', '161C', '161C')):
        emu = 'ka10-rtl-'+memory
        text = ('========== p10run report ==========\n'
                'machine=ka10\nemulator='+emu+'\ntermination=HALT\nrc=0\nresult=PASS\n'
                '\n========== '+emu+' output ==========\n'
                'P10RUN_STOP_V1 HALT 001002 3\n'
                'P10RUN_WORD_V1 0 001100 000000000000\n'
                '\n========== backend diagnostics ==========\n'
                'KA10_RTL_MODEL '+ 'a'*64+' '+label+' 20ns\n'
                'KA10_RTL_INTERVAL 001000 201 30\n'
                'KA10_RTL_INTERVAL 001001 202 40\n'
                'KA10_RTL_'+tag+' 2 70\n')
        if memory == 'ma10':
            text += ('KA10_RTL_FETCH_TOTAL 2 72\n'
                     'KA10_RTL_FETCH_OP 201 1 31\nKA10_RTL_FETCH_OP 202 1 41\n')
        p = root / ('rtl-'+memory+'.txt')
        p.write_text(text)
        result = perf.read_report(p)
        assert result['schema'] == 'p10perf-ka10-rtl-it0-'+memory
        assert result['ticks'] == 70 and result['intervals'] == 2
        for bad in (text.replace(' 2 70\n', ' 2 71\n'),
                    text.replace('HALT 001002 3', 'HALT 001002 4'),
                    text.replace('emulator='+emu, 'emulator=ka10-rtl-'+
                                 ('161c' if memory == 'ma10' else 'ma10')),
                    text+'KA10_RTL_PI_ENTRY 001000 000046 30\n',
                    text.replace('rc=0', 'rc=1')):
            p.write_text(bad)
            try:
                perf.read_report(p)
            except ValueError:
                pass
            else:
                raise AssertionError('invalid RTL archive accepted')
        if memory == 'ma10':
            p.write_text(text.replace(' 2 72\n', ' 2 73\n'))
            try:
                perf.read_report(p)
            except ValueError:
                pass
            else:
                raise AssertionError('wrong MA10 grant aggregate accepted')
        p.write_text(text)
    old = perf.read_report(root/'rtl-ma10.txt')
    new = perf.read_report(root/'rtl-161c.txt')
    try:
        perf.compare(old, new, Decimal(0))
    except ValueError:
        pass
    else:
        raise AssertionError('mixed RTL models compared')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--analyzer', type=Path,
                        default=Path(os.environ['PDP10_PREFIX']) / 'bin/p10perf')
    args = parser.parse_args()
    gates()
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='optimization-audit-test-v3.', dir=tmp) as d:
        root = Path(d)
        run = root / 'run-v1'
        archive(run, 'noopt', 100)
        folder = archive(run, 'opt', 90)
        # KCC diagnostic output can contain non-UTF-8 source bytes.
        # Neither the saved p10run command nor the oracle has changed.
        with (run / 'cells/opt/cell.log').open('ab') as log:
            log.write(b'compiler diagnostic: \xff\n')
        analyzer = args.analyzer
        def cli(name, rc, *extra):
            out = root / name
            p = subprocess.run([sys.executable, str(AUDITOR), '--run-dir', str(run),
                                '--out-dir', str(out), '--analyzer', str(analyzer),
                                '--require-stack', *extra], capture_output=True, text=True)
            assert p.returncode == rc, (name, p.returncode, p.stdout, p.stderr)
            return out
        result = cli('pass-v1', 0)
        log_path = run / 'cells/opt/cell.log'
        log_path.write_bytes(log_path.read_bytes().replace(
            b'compiler diagnostic: \xff\n', b''))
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
        additional_gates(root, analyzer)
    print('Unified optimization audit: PASS')


if __name__ == '__main__':
    main()
