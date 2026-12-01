#!/usr/bin/env python3
"""Check reviewed scope transitions without invoking any target compiler."""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('p1_audit',
                                              HERE / 'audit-p1-original-harness-v1.py')
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
ledger = audit.read(audit.LEDGER)
matrix = audit.read(audit.MATRIX, True)
special = audit.read(audit.SPECIAL)
expected = audit.read(audit.MANIFEST)
assert audit.build(ledger, matrix, special) == expected

# A genuine execution result can change pending into another active state.
def mutate(path, column, value):
    copy = [dict(row) for row in matrix]
    row = next(r for r in copy if r['test'] == path)
    row[column] = value
    return copy

source = 'tests/todo/generic/20000914-1.c'
assert audit.build(ledger, mutate(source, 'pdp6', 'semantic'), special) == expected
controls = (
    ('tests/todo/generic/bf64-1.c', 'pdp6', 'pending'),
    ('tests/semantic/regression/kcc-runtime-bf64-1-v66c.c', 'pdp6', 'obsolete'),
    ('tests/semantic/regression/kcc-runtime-20010915-1-v66i.c', 'pdp6_gcc_o0', 'pending'),
    ('tests/semantic/regression/kcc-runtime-20010915-1-v66h.c', 'pdp6', 'pending'),
    (source, 'pdp6', 'unsupported'),
    (source, 'pdp6_gcc_o0', 'no_test'),
    ('tests/semantic/upstream/extensions/20010904-1.c', 'pdp6', 'pending'),
    ('tests/semantic/upstream/extensions/20010904-1.c', 'pdp6_gcc_o0', 'unsupported'),
    ('tests/todo/generic/20020412-1.c', 'pdp6', 'no_test'),
    ('tests/todo/generic/comp-goto-1.c', 'pdp6_gcc_o0', 'pending'),
    ('tests/semantic/regression/pdp10-heap-computed-goto-v59x.c', 'pdp6', 'unsupported'),
)
for path, column, status in controls:
    try:
        audit.build(ledger, mutate(path, column, status), special)
    except ValueError:
        continue
    raise AssertionError('unreviewed profile transition accepted: ' + path + ' ' + column)
print('PASS: reviewed P1 scope, one active result transition, eleven rejection controls')
