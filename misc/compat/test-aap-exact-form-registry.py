#!/usr/bin/env python3
"""Ensure registered standalone exact-form AAP tests count in static inventory."""
from pathlib import Path
import importlib.util
root=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('coverage',root/'tools/aap-kernel-coverage.py')
coverage=importlib.util.module_from_spec(spec)
spec.loader.exec_module(coverage)
registered={line.split('\t')[3] for line in (root/'SPECIAL_TESTS.tsv').read_text().splitlines() if len(line.split('\t'))>=4}
tested=coverage.verified_family_names()
for filename, families in coverage.GENERATED_EVIDENCE.items():
    if filename.startswith('test-aap-') and not filename.startswith('test-aap-batch-'):
        if 'misc/compat/'+filename in registered:
            assert families <= tested,(filename,families-tested)
assert 'tlz' in tested
print('AAP exact-form registry attribution: PASS')
