"""Reconcile frozen P1 admissions with reviewed, later target scope.

Only documented KCC exclusions and the separately verified historical
flat-address computed-goto exclusion may reduce original coverage.
The original admission ledger remains immutable.
"""
import csv
import importlib.util
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCOPE = ROOT / 'manifests/PDP10-KCC-UNSUPPORTED-SCOPE-20261127-v60u.tsv'
FLAT_ADDRESS = 'tests/todo/generic/comp-goto-1.c'
ORACLE_LEDGER = ROOT / 'manifests/PDP10-KCC-ORACLE-REPLACEMENTS-20261201-v1.tsv'
ORACLE_TRIAGE = ROOT / 'manifests/PDP10-KCC-FULL-SWEEP-TRIAGE-20261201-v66h.tsv'
KCC_COLUMNS = ('pdp6', 'ka10', 'ki10', 'ks10', 'pdp6_base', 'ka10_base',
               'ki10_base', 'ks10_base', 'ka10_pdp10', 'ki10_pdp10', 'ks10_pdp10')
ACTIVE_SEMANTIC = frozenset(('semantic', 'run', 'runtime', 'ok', 'pending',
                             'fail', 'timeout', 'error'))


def oracle_replacements():
    with ORACLE_LEDGER.open(encoding='ascii', newline='') as stream:
        rows = list(csv.DictReader(stream, delimiter='\t'))
    with ORACLE_TRIAGE.open(encoding='ascii', newline='') as stream:
        historical = {r['test']: r['target_port']
                      for r in csv.DictReader(stream, delimiter='\t')
                      if r['target_port_status'] == 'pass'}
    result = {r['original']: r for r in rows}
    if len(rows) != 6 or len(result) != 6 or set(result) != set(historical):
        raise ValueError('KCC oracle replacement inventory changed')
    if len({r['replacement'] for r in rows}) != 6:
        raise ValueError('duplicate replacement oracle')
    for r in rows:
        old, new, prior = r['original'], r['replacement'], r['prior_port']
        if (r['compiler'] != 'kcc' or r['profile_count'] != '22' or
                not r['reason'].strip() or
                historical[old] != (new if prior == 'not_applicable' else prior)):
            raise ValueError('unreviewed KCC oracle mapping: ' + old)
        for path, digest in ((old, r['original_sha256']),
                             (new, r['replacement_sha256']),
                             (prior, r['prior_port_sha256'])):
            if path == 'not_applicable':
                if digest != path:
                    raise ValueError('invalid prior-port digest')
                continue
            f = ROOT / path
            if (not f.resolve().is_relative_to(ROOT) or not f.is_file() or
                    hashlib.sha256(f.read_bytes()).hexdigest() != digest):
                raise ValueError('KCC oracle source changed: ' + path)
    return result


def validate_oracle_replacements(matrix):
    """Preserve every reviewed KCC profile, with one active oracle owner."""
    by_source = {r['test']: r for r in matrix}
    mappings = oracle_replacements()
    for old, r in mappings.items():
        new, prior = r['replacement'], r['prior_port']
        for path in (old, new) + (() if prior == 'not_applicable' else (prior,)):
            if path not in by_source:
                raise ValueError('missing KCC oracle matrix owner: ' + path)
        for path in (old,) + (() if prior == 'not_applicable' else (prior,)):
            if any(by_source[path][c] != 'obsolete' for c in KCC_COLUMNS):
                raise ValueError('retired KCC oracle still scheduled: ' + path)
        port = by_source[new]
        if (not port['group'].startswith('semantic-') or
                any(port[c] not in ACTIVE_SEMANTIC for c in KCC_COLUMNS) or
                port['pdp6_pdp10'] != 'no_test' or
                any(v != 'no_test' for c, v in port.items() if '_gcc_' in c)):
            raise ValueError('replacement lost KCC-only semantic coverage: ' + new)
    return mappings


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
    if path in oracle_replacements():
        for c in KCC_COLUMNS:
            if expected[c] != 'pending':
                raise ValueError('unexpected original KCC oracle scope: ' + path)
            expected[c] = 'obsolete'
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
    if path in oracle_replacements():
        excluded += 22
    return count - excluded
