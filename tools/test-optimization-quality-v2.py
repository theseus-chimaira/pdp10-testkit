#!/usr/bin/env python3
"""Small host-side tests for archived optimization audit."""
import importlib.util
import os
from pathlib import Path
import struct
import tempfile

spec = importlib.util.spec_from_file_location(
    'audit', Path(__file__).with_name('audit-optimization-quality-v2.py'))
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def main():
    for opt in ('o0', 'o1', 'o2', 'os'):
        profile = dict(compiler='gcc', profile='gcc-base-'+opt+'-with-kcc-opt-with-gcc-o1',
                       companion='first.c second.c')
        assert audit.profile_parts(profile) == (
            'gcc-base-with-kcc-opt-with-gcc-o1', opt, ['first.c', 'second.c'])
    tmp = Path(os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
    tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=tmp) as d:
        p = Path(d) / 'test.dobj'
        p.write_bytes(struct.pack('<5Q', audit.MAGIC, (7 << 18) | 2,
                                  3 << 18, 0, 0) + b'\0' * 72)
        assert audit.read_object(p) == (7, 2, 3)
        for magic in audit.OBJECT_MAGICS:
            for suffix, abi in ((0, 0), (0o41, 71), (0o41, 72), (0o67, 0), (0o70, 71), (0o70, 72)):
                p.write_bytes(struct.pack('<5Q', magic | suffix, (7 << 18) | 2,
                                          3 << 18, abi, 0) + b'\0' * 72)
                assert audit.read_object(p) == (7, 2, 3)
        for magic, abi in ((audit.MAGIC, 71), (audit.MAGIC | 0o41, 0)):
            p.write_bytes(struct.pack('<5Q', magic, 0, 0, abi, 0))
            try:
                audit.read_object(p)
            except ValueError:
                pass
            else:
                raise AssertionError('invalid ABI tag accepted')
        p.write_bytes(b'\0' * 40)
        try:
            audit.read_object(p)
        except ValueError:
            pass
        else:
            raise AssertionError('bad magic accepted')
    base = dict(run='r', test='t.c', compiler='gcc', machine='pdp6',
                family='gcc-pdp6', kind='semantic', status='pass',
                library='same', words='20', text='18', ticks='40', opt='o0')
    rows = [base, dict(base, opt='o1', ticks='30'),
            dict(base, opt='o2', ticks='35'),
            dict(base, opt='os', words='18', text='15', ticks='40')]
    c = {(r['baseline'], r['candidate'], r['metric']):
         (r['verdict'], r['acceptance']) for r in audit.comparisons(rows)}
    assert c == {('o0', 'o1', 'ticks'): ('improved', 'pass'),
                 ('o1', 'o2', 'ticks'): ('regressed', 'fail'),
                 ('os', 'o2', 'ticks'): ('improved', 'pass'),
                 ('o0', 'os', 'ticks'): ('equal', 'fail'),
                 ('o0', 'os', 'words'): ('improved', 'pass'),
                 ('o0', 'os', 'text'): ('improved', 'diagnostic')}
    rows[2]['ticks'] = '30'
    rows[3]['ticks'] = '30'
    c = {(r['baseline'], r['candidate'], r['metric']): r['acceptance']
         for r in audit.comparisons(rows)}
    assert c['o1', 'o2', 'ticks'] == c['os', 'o2', 'ticks'] == 'pass'
    rows[3]['ticks'] = '29'
    assert next(r for r in audit.comparisons(rows)
                if r['baseline'] == 'os')['acceptance'] == 'fail'
    rows[2]['ticks'] = ''
    assert next(r for r in audit.comparisons(rows)
                if r['baseline'] == 'os')['acceptance'] == 'unverified'
    rows[1]['library'] = 'other'
    assert next(audit.comparisons(rows))['verdict'] == 'library_unverified'
    assert audit.result('', '3') == 'missing'
    assert audit.acceptance('correctness_unverified', 'nonincreasing') == 'unverified'
    assert audit.acceptance('equal', 'strict') == 'fail'
    print('optimization audit self-test PASS')


if __name__ == '__main__':
    main()
