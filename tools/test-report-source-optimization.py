#!/usr/bin/env python3
"""Check that compiler-output-only probes never reach the assembler."""
import importlib.util
from pathlib import Path
from decimal import Decimal


path = Path(__file__).with_name('report-source-optimization.py')
spec = importlib.util.spec_from_file_location('report', path)
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


def main():
    prefix = 'tests/codegen/gcc-historical-b04-v1/'
    for name in ('asm-2.c', 'asm-3.c', 'asm-4.c'):
        assert report.nonassembly_reason(prefix + name, 'gcc') == 'compiler-output-only'
    source = 'tests/codegen/kcc-ported/pp-include-next-v1.c'
    assert report.nonassembly_reason(source, 'kcc') == 'preprocessor-only'
    assert report.nonassembly_reason(source, 'gcc') == ''
    assert report.nonassembly_reason('tests/codegen/base/local-absolute-address.c', 'gcc') == ''
    # Use exactly the same metric direction as runtime Policy.
    def group(words):
        return {opt: dict(machine='pdp6', test='fixture.c', compiler='gcc',
                          family='gcc-base', opt=opt, asm=opt + '.s',
                          words=size, error='', companion_sha256='',
                          asm_sha256=opt, object_sha256=opt)
                for opt, size in words.items()}

    rows = list(report.compare(group(dict(o0=120, o1=100, o2=90, os=80)),
                               Decimal(5), {}))
    gates = [r for r in rows if r['rule'] == 'existing-size-rule']
    os_rows = [r for r in gates if r['candidate'] == 'os']
    assert len(gates) == 4 and len(os_rows) == 3
    assert {r['baseline'] for r in os_rows} == {'o0', 'o1', 'o2'}
    assert all(r['verdict'] == 'improved' for r in os_rows)
    assert not any(r['baseline'] == 'os' and r['candidate'] == 'o2'
                   for r in rows)
    growth = list(report.compare(group(dict(o1=100, o2=110)), Decimal(5), {}))
    assert len(growth) == 1
    assert (growth[0]['rule'], growth[0]['verdict'], growth[0]['delta']) == (
        'additional-size-rank', 'regressed', 10)
    worse = list(report.compare(group(dict(o2=90, os=91)), Decimal(5), {}))
    assert len(worse) == 1 and worse[0]['verdict'] == 'regressed'
    assert worse[0]['baseline'] == 'o2' and worse[0]['delta'] == 1
    equal = list(report.compare(group(dict(o2=90, os=90)), Decimal(5), {}))
    assert equal[0]['verdict'] == 'equal'
    assert not list(report.compare(group(dict(o2=90, os=91)), Decimal(5),
                                   {('fixture.c', 'gcc'): 'different source'}))
    print('Source optimization report self-test PASS')


if __name__ == '__main__':
    main()
