#!/usr/bin/env python3
"""Check that compiler-output-only probes never reach the assembler."""
import importlib.util
from pathlib import Path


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
    print('Source optimization report self-test PASS')


if __name__ == '__main__':
    main()
