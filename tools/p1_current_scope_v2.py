"""Reconcile frozen P1 admissions with reviewed, later target scope.

Only documented KCC exclusions and the separately verified historical
flat-address computed-goto exclusion may reduce original coverage.
The original admission ledger remains immutable.
"""
import csv
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / 'manifests/PDP10-KCC-UNSUPPORTED-SCOPE-20261127-v60u.tsv'
FLAT_ADDRESS = 'tests/todo/generic/comp-goto-1.c'


def kcc_scope():
    with SCOPE.open(encoding='ascii', newline='') as stream:
        rows = list(csv.DictReader(stream, delimiter='\t'))
    result = {}
    for row in rows:
        path = row['test']
        count = int(row['previous_failed_cells'])
        if path in result or not row['reason'].strip() or count <= 0 or count % 2:
            raise ValueError('invalid KCC scope record: ' + path)
        result[path] = count
    return result


def check_flat_address(matrix):
    """Use the existing independently tested original/native scope oracle."""
    path = ROOT / 'tools/test-computed-goto-scope-v59y.py'
    spec = importlib.util.spec_from_file_location('computed_goto_scope', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    paths = {module.OLD, module.NATIVE, module.BLT}
    rows = [r for r in matrix if r['test'] in paths]
    if len(rows) != len(paths):
        raise ValueError('computed-goto scope lost registered source')
    try:
        module.validate(rows)
    except AssertionError as error:
        raise ValueError('invalid computed-goto original/native scope') from error


def expected_observation(original, header, expected):
    """Retain all original GCC profiles; accept only whole reviewed KCC scope."""
    path = original['original_source']
    excluded = kcc_scope().get(path, 0)
    if excluded:
        columns = [c for c in header[3:] if '_gcc_' not in c
                   and expected[c] == 'pending']
        if excluded != 2 * len(columns):
            raise ValueError('unexpected partial observation scope: ' + path)
        for c in columns:
            expected[c] = 'unsupported'
    return expected


def observation_matches(original, header, expected, actual):
    """Allow result-state evolution without changing profile applicability."""
    expected = expected_observation(original, header, expected)
    active = {"ok", "pending", "fail", "timeout", "error"}
    if expected["group"].startswith("codegen-"):
        active.update(("codegen", "isa"))
    else:
        active.update(("semantic", "run", "runtime"))
    return (set(expected) == set(actual) and all(
        actual[key] in active if value == "pending" else actual[key] == value
        for key, value in expected.items()))


def expected_count(historical, matrix_row, matrix):
    """Calculate current census from original admission, not current statuses."""
    path = historical['original_source']
    count = int(historical['active_profile_count'])
    excluded = kcc_scope().get(path, 0)
    if path == FLAT_ADDRESS:
        check_flat_address(matrix)
        return 0
    if excluded:
        if matrix_row.get('pdp6') != 'unsupported' or any(
                v not in ('unsupported', 'no_test', 'obsolete', '')
                for c, v in matrix_row.items()
                if c not in ('test', 'group', 'name') and '_gcc_' not in c):
            raise ValueError('reviewed KCC exclusion not reflected in matrix: ' + path)
        if excluded > count:
            raise ValueError('KCC exclusion exceeds historical census: ' + path)
    return count - excluded
