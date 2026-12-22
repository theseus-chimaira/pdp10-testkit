#!/usr/bin/env python3
from __future__ import print_function
import argparse
import hashlib
import itertools
import csv
import multiprocessing
import os
import re
import shutil
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path
from stubselect import STUB_SYMBOLS, selected_test_stubs
from freestanding_selection import (select_freestanding, heap_startup_required,
                                        select_console, select_console_streams)
from compiler_stdlib_prefix import (
    POLICY as COMPILER_STDLIB_POLICY, archive_path as compiler_stdlib_archive,
    archive_sha256 as compiler_stdlib_sha256,
    prepare as prepare_compiler_stdlib,
    env_for_cell as compiler_stdlib_env)
from compiler_negative_policy_v1 import (ICE_RE, check_kcc_rejection,
                                         check_gcc_rejection)
from codegen_declared_oracles_v1 import (
    form_failures, macro_probe_source, required_symbol_failures)
from diagnostic_oracles_v1 import (read_oracles, group_oracles,
                                   check_diagnostics)

ROOT = Path(__file__).resolve().parents[1]

# Explicit bare-machine console-stream environment. Do not expose a FILE
# interface to unrelated tests or to KCC via the default include paths.
GCC_CONSOLE_STREAM_SOURCES_V1 = frozenset((
    'tests/semantic/upstream/extensions/stdio-opt-1.c',
    'tests/semantic/upstream/extensions/stdio-opt-3.c',
    'tests/todo/generic/gofast.c',
    'tests/semantic/regression/gcc-console-streams-v1.c',
    'tests/semantic/regression/gcc-stdio-fold-v1.c',
))


def required_prefix():
    val = os.environ.get('PDP10_PREFIX')
    if not val:
        print('ERROR: PDP10_PREFIX must be set', file=sys.stderr)
        sys.exit(2)
    return Path(val).expanduser()


PDP10_PREFIX = required_prefix()


def kcc_include_dir():
    """Locate KCC target headers without assuming a sibling source checkout.

    An explicit path supports development trees. Installed toolchains should
    package the same headers under PDP10_PREFIX/lib/kcc/include.
    """
    override = os.environ.get('KCC_INCLUDE_DIR')
    path = Path(override).expanduser() if override else PDP10_PREFIX / 'lib/kcc/include'
    return path if path.is_dir() else None


DEFAULT_OUTROOT = ROOT / 'workdir' / 'full-sweep-current'
MACHINES = ('pdp6', 'ka10', 'ki10', 'ks10')
GCC_OPTS = (('o0', '-O0'), ('o1', '-O1'), ('o2', '-O2'), ('os', '-Os'))
KCC_OPTS = (('opt', []), ('noopt', ['-n']))
COMPILE_TIMEOUT = int(os.environ.get('P10_SWEEP_COMPILE_TIMEOUT', '20'))
CELL_TIMEOUT = int(os.environ.get('P10_SWEEP_CELL_TIMEOUT', '20'))
P10_TIMEOUT = os.environ.get('P10_SWEEP_TIMEOUT', str(max(1, CELL_TIMEOUT - 2)))

# AAP models the Type 166 at a finer granularity than SIMH. Keep a
# separate host-time budget; never scale the guest instruction limit.
AAP_DEFAULT_TIMEOUT = 600
# RTL executes hardware clock transitions and needs a longer host budget
# than instruction-level emulators. Leave room for linking and cleanup.
RTL_DEFAULT_TIMEOUT = 180
RTL_CELL_MARGIN = 10
RTL_BACKENDS = frozenset(('pdp6-rtl', 'ka10-rtl', 'ka10-rtl-ma10',
                          'ka10-rtl-161c', 'ks10-rtl'))


def semantic_wall_budget(cell, src):
    """Return backend and launcher wall limits, honoring explicit overrides."""
    if ('P10_SWEEP_TIMEOUT' in os.environ
            or 'P10_SWEEP_CELL_TIMEOUT' in os.environ):
        return P10_TIMEOUT, CELL_TIMEOUT
    if cell.get('emulator', 'simh') == 'aap':
        return str(AAP_DEFAULT_TIMEOUT), AAP_DEFAULT_TIMEOUT + 2
    if cell.get('emulator', 'simh') in RTL_BACKENDS:
        return str(RTL_DEFAULT_TIMEOUT), RTL_DEFAULT_TIMEOUT + RTL_CELL_MARGIN
    # Preserve the existing KCC wrap-test allowance on other backends.
    if (cell['compiler'] == 'kcc'
            and src == 'tests/semantic/upstream/generic/961017-2.c'):
        return '60', 62
    return P10_TIMEOUT, CELL_TIMEOUT


# COMPILER_MATRIX.tsv is the compiler cell matrix.  Everything under workdir is a
# restart checkpoint or a report for the currently selected cells.
PASS_STATUSES = set(['pass', 'compile_only', 'ok'])
FAIL_STATUSES = set(['compiler_ice', 'unexpected_compile_success', 'compile_fail',
                    'link_fail', 'run_fail', 'timeout', 'policy_fail', 'setup_fail'])
# A source may fail to compile, link or run without making the harness
# unusable for compiler ICE hunting.  In the opt-in ice-only policy,
# those observations remain failures in the raw result tables, but only
# a compiler ICE, a harness/policy failure or an incomplete cell fails
# the process.  Never accept missing/unrecognized statuses as success.
HARNESS_FATAL_STATUSES = set(['compiler_ice', 'setup_fail', 'policy_fail',
                             'not_run', 'running'])
SEMANTIC_MATRIX_STATUSES = set(['semantic', 'run', 'runtime', 'ok', 'pending', 'fail', 'timeout', 'error', 'rtl_too_long'])
NEGATIVE_MATRIX_STATUSES = set(['negative', 'ok', 'pending', 'fail', 'timeout', 'error'])
CODEGEN_MATRIX_STATUSES = set(['codegen', 'isa', 'ok', 'pending', 'fail',
                              'timeout', 'error'])
DIAGNOSTIC_MATRIX_STATUSES = set(['diagnostic', 'ok', 'pending', 'fail', 'timeout', 'error'])
INACTIVE_MATRIX_STATUSES = set(['', 'no_test', 'unsupported', 'obsolete'])
STATUS_FIELDS = ['test', 'machine', 'compiler', 'profile', 'kind', 'status', 'elapsed', 'asm', 'report']
FAILURE_FIELDS = STATUS_FIELDS

FORBID_BASE = set('''
ADJBP ADJSP JFFO
DMOVE DMOVEM DMOVN DMOVNM
DFAD DFSB DFMP DFDV DFIX DFLTR
GFAD GFSB GFMP GFDV GFIX GFLTR
DDFIX GDFIX DDFLTR DGFLTR
FIX FIXR FLTR
XMOVEI XMOVEM XJRST XJEN XPCW XHLLI XHLLM XHLL XHLR XHRL XHRR
GSNGL GDBLE GSNGLR GDBLER
'''.split())
FORBID_PDP10 = FORBID_BASE - set(['JFFO'])
FORBID_KI10 = set('''
XMOVEI XMOVEM XJRST XJEN XPCW XHLLI XHLLM XHLL XHLR XHRL XHRR
'''.split())

DIRECTIVE_RE = re.compile(
    r'^\s*(?:/\*\s*|\*\s+)((?:codegen|semantic)-[a-z-]+)\s*:\s*(.*?)\s*(?:\*/)?\s*$')
LABEL_RE = re.compile(r'^\s*(?:[A-Za-z_.$%][A-Za-z0-9_.$%]*:\s*)?([A-Za-z][A-Za-z0-9_.]*)\b')
KCC_RUNTIME_SYMBOLS = ('$ADJBP', '$KDFAD', '$KDFSB', '$KDFMP', '$KDFDV', '$ZERO',
                       '__kcc_divdi3', '__kcc_moddi3', '__kcc_udivdi3',
                       '__kcc_umoddi3',
                       '__kcc_dfadd_rt', '__kcc_dfsub_rt',
                       '__kcc_dfmul_rt', '__kcc_dfdiv_rt')
KCC_RUNTIME_MACHINE_STEMS = {
    '$ADJBP': 'adjbp',
    '$KDFAD': 'kdfad',
    '$KDFSB': 'kdfsb',
    '$KDFMP': 'kdfmp',
    '$KDFDV': 'kdfdv',
}
KCC_RUNTIME_COMMON_FILES = {
    '$ZERO': 'kccrt-zero.s',
    '__kcc_divdi3': 'kccrt-dimode-div.s',
    '__kcc_moddi3': 'kccrt-dimode-div.s',
    '__kcc_udivdi3': 'kccrt-dimode-div.s',
    '__kcc_umoddi3': 'kccrt-dimode-div.s',
    '__kcc_dfadd_rt': 'kccrt-dfadd.s',
    '__kcc_dfsub_rt': 'kccrt-dfadd.s',
    '__kcc_dfmul_rt': 'kccrt-dfmul.s',
    '__kcc_dfdiv_rt': 'kccrt-dfdiv.s',
}
KCC_DF62_SYMBOLS = ('__kcc_dfadd_rt', '__kcc_dfsub_rt',
                    '__kcc_dfmul_rt', '__kcc_dfdiv_rt')
KCC_RUNTIME_MACHINE_PREFIX = {
    'pdp6': 'pdp6rt',
    'ka10': 'ka10rt',
    'ki10': 'ka10rt',
    'ks10': 'ks10rt',
}


def die(msg):
    print('ERROR: ' + msg, file=sys.stderr)
    sys.exit(2)


def split_rows():
    with open(ROOT / 'COMPILER_MATRIX.tsv', 'r', encoding='utf-8', errors='replace') as f:
        reader = csv.DictReader((l for l in f if l.strip() and not l.startswith('#')), delimiter='\t')
        return list(reader)


def read_source_list(path, registered):
    """Return an exact, nonempty selection with no silent matrix misses.

    Source lists select already registered tests only.  They never
    register a missing original or override its semantic outcome.
    """
    names = []
    seen = set()
    try:
        with Path(path).expanduser().open('r', encoding='ascii') as stream:
            for number, line in enumerate(stream, 1):
                name = line.partition('#')[0].strip()
                if not name:
                    continue
                parts = Path(name).parts
                if (not name.startswith('tests/') or '..' in parts or
                        not name.endswith(('.c', '.s', '.S'))):
                    raise ValueError('invalid source path at line %d: %s' %
                                     (number, name))
                if name in seen:
                    raise ValueError('duplicate source at line %d: %s' %
                                     (number, name))
                if name not in registered:
                    raise ValueError('source not registered in matrix: ' + name)
                seen.add(name)
                names.append(name)
    except (OSError, UnicodeError) as error:
        raise ValueError('cannot read source selection: ' + str(error))
    if not names:
        raise ValueError('source selection is empty: ' + str(path))
    return tuple(names)


def read_failure_cell_list(path):
    """Read exact prior failures for a bounded, independently run replay.

    This is only a *selection*: old statuses never become new expected
    outcomes.  Every selected cell must still exist in the active matrix,
    and the normal runner applies the original unmodified semantic oracle.
    """
    keys = set()
    required = ('test', 'machine', 'compiler', 'profile', 'kind', 'status')
    try:
        with Path(path).expanduser().open('r', encoding='utf-8',
                                          newline='') as stream:
            reader = csv.DictReader(stream, delimiter='\t')
            if not reader.fieldnames or not all(f in reader.fieldnames
                                                 for f in required):
                raise ValueError('cell list requires TSV fields: ' +
                                 ','.join(required))
            for lineno, row in enumerate(reader, 2):
                key = tuple((row.get(f) or '').strip() for f in required[:5])
                status = (row.get('status') or '').strip()
                if (not key[0].startswith('tests/') or '..' in Path(key[0]).parts or
                        not key[0].endswith(('.c', '.s', '.S'))):
                    raise ValueError('invalid source at line %d' % lineno)
                if status not in FAIL_STATUSES | set(['running', 'not_run']):
                    raise ValueError('not a failing/incomplete cell at line %d: %s' %
                                     (lineno, status))
                if not all(key) or key in keys:
                    raise ValueError('incomplete/duplicate cell at line %d' % lineno)
                keys.add(key)
    except (OSError, UnicodeError) as error:
        raise ValueError('cannot read cell selection: ' + str(error))
    if not keys:
        raise ValueError('empty cell selection: ' + str(path))
    return keys


def safe_name(s):
    s = s.replace('/', '_').replace('.c', '')
    return re.sub(r'[^A-Za-z0-9_.-]+', '_', s)


def execution_name(src):
    """Keep simulator run identifiers bounded without losing uniqueness."""
    name = safe_name(src)
    if len(name) <= 48:
        return name
    return name[:30] + '-' + hashlib.sha256(src.encode('utf-8')).hexdigest()[:16]


def read_text(path):
    try:
        return Path(path).read_text(errors='ignore')
    except OSError:
        return ''


def write_text(path, text):
    Path(path).write_text(text, encoding='utf-8')






def label_exists(asm_text, name):
    symbol = re.escape(name)
    # GCC commonly emits uninitialized test observables with .comm rather
    # than an ordinary label. Both forms define inspectable memory symbols.
    return re.search(r'(?m)^(?:' + symbol + r'\s*:|\s*\.(?:comm|lcomm)\s+' +
                     symbol + r'\s*,)', asm_text) is not None


def exported_label_exists(asm_text, name):
    """Only public definitions appear in the linker's symbol map."""
    symbol = re.escape(name)
    if not label_exists(asm_text, name):
        return False
    if re.search(r'(?m)^\s*\.comm\s+' + symbol + r'\s*,', asm_text):
        return True
    for declaration in re.finditer(r'(?m)^\s*\.(?:globl|global)\s+([^\n;]+)',
                                  asm_text):
        if name in (entry.strip() for entry in declaration.group(1).split(',')):
            return True
    return False


def needed_kcc_runtime_symbols(asm_text):
    return sorted(sym for sym in KCC_RUNTIME_SYMBOLS if sym in asm_text)


def runtime_defines_symbol(rt_text, name):
    return re.search(r'(?m)^\s*' + re.escape(name) + r'\s*:', rt_text) is not None


def kcc_runtime_fragment_name(machine, symbol):
    common = KCC_RUNTIME_COMMON_FILES.get(symbol)
    if common:
        return common
    stem = KCC_RUNTIME_MACHINE_STEMS.get(symbol)
    prefix = KCC_RUNTIME_MACHINE_PREFIX.get(machine)
    if stem is None or prefix is None:
        return None
    return '%s-%s.s' % (prefix, stem)


def kcc_runtime_fragments(machine, required_symbols):
    paths = []
    missing_files = []
    wrong_files = []
    for symbol in required_symbols:
        name = kcc_runtime_fragment_name(machine, symbol)
        path = find_kcc_rt(name) if name else None
        if path is None:
            missing_files.append('%s:%s' % (symbol, name or 'unmapped'))
            continue
        if not runtime_defines_symbol(read_text(path), symbol):
            wrong_files.append('%s:%s' % (symbol, path))
            continue
        if path not in paths:
            paths.append(path)
    if any(symbol in KCC_DF62_SYMBOLS for symbol in required_symbols):
        core = find_kcc_rt('kccrt-dfcore.s')
        if core is None:
            missing_files.append('D-format:kccrt-dfcore.s')
        elif not all(runtime_defines_symbol(read_text(core), sym) for sym in
                     ('__kcc_dfenter', '__kcc_dfround',
                      '__kcc_dfpack', '__kcc_dfzero')):
            wrong_files.append('D-format:' + str(core))
        elif core not in paths:
            paths.append(core)
    if missing_files:
        return paths, 'missing runtime fragment(s): %s' % ','.join(missing_files)
    if wrong_files:
        return paths, 'runtime fragment(s) do not define requested symbol: %s' % ','.join(wrong_files)
    return paths, None


def normalize_kcc_multiline_literals(asm_text):
    """Rewrite KCC two-word bracket literals into private data labels.

    Some KCC KI output uses MACRO-style two-word literals such as:
        dmove   1,[202400000000
                0]
    The current test assembler does not accept that syntax.  Normalize it to a
    local data label, preserving the original file as *.raw when changed.
    """
    lines = asm_text.splitlines()
    out = []
    data_defs = []
    i = 0
    n = 0
    pat = re.compile(r'^(?P<prefix>.*)\[(?P<w1>[0-7]+)\s*$')
    pat2 = re.compile(r'^\s*(?P<w2>[0-7]+)\]\s*(?P<tail>.*)$')
    while i < len(lines):
        m = pat.match(lines[i])
        if m and i + 1 < len(lines):
            m2 = pat2.match(lines[i + 1])
            if m2:
                label = '$KLIT%04d' % n
                n += 1
                out.append('%s%s%s' % (m.group('prefix'), label, m2.group('tail')))
                data_defs.append((label, m.group('w1'), m2.group('w2')))
                i += 2
                continue
        out.append(lines[i])
        i += 1
    if not data_defs:
        return asm_text
    out.append('')
    out.append('\t.data')
    for label, w1, w2 in data_defs:
        out.append('%s:' % label)
        out.append('\t%s' % w1)
        out.append('\t%s' % w2)
    out.append('\t.text')
    return '\n'.join(out) + '\n'


def normalize_kcc_asm_file(asm_path, log_path):
    text = read_text(asm_path)
    norm = normalize_kcc_multiline_literals(text)
    if norm != text:
        raw_path = Path(str(asm_path) + '.raw')
        try:
            raw_path.write_text(text)
            Path(asm_path).write_text(norm)
            with open(log_path, 'a') as log:
                log.write('normalized KCC multi-word literals: raw=%s normalized=%s\n' %
                          (raw_path, asm_path))
        except OSError as e:
            with open(log_path, 'a') as log:
                log.write('normalization write failed: %s\n' % e)


def normalize_asm_line(line):
    line = re.sub(r'[;!].*$', '', line)
    return line.strip()


def asm_mnemonics(asm_text):
    out = []
    for line in asm_text.splitlines():
        s = normalize_asm_line(line)
        if not s or s.startswith('.'):
            continue
        if re.match(r'^\s*[A-Za-z_.$%][A-Za-z0-9_.$%]*:\s*$', s):
            continue
        m = LABEL_RE.match(s)
        if not m:
            continue
        op = m.group(1).upper()
        if op.endswith(':') or op.startswith('.'):
            continue
        out.append(op)
    return set(out)


def directives(src):
    out = {}
    try:
        with open(src, 'r', encoding='utf-8', errors='replace') as f:
            in_comment = False
            for line in f:
                stripped = line.lstrip()
                if stripped.startswith('/*'):
                    in_comment = True
                if in_comment:
                    m = DIRECTIVE_RE.match(line)
                    if m:
                        key, value = m.group(1), shlex.split(m.group(2))
                        if key == 'semantic-link-unit':
                            out.setdefault(key, []).append(value)
                        else:
                            out.setdefault(key, []).extend(value)
                if '*/' in line:
                    in_comment = False
    except OSError:
        pass
    return out


def default_forbidden(arch):
    if arch == 'base':
        return set(FORBID_BASE)
    if arch == 'pdp10':
        return set(FORBID_PDP10)
    return set()


def policy_for(src, arch, compiler='kcc', optname=None):
    d = directives(src)
    forb = default_forbidden(arch)
    # Historical KCC instruction patterns are not portable to GCC.  Keep
    # target-architecture restrictions, but make source-specific checks an
    # explicit KCC-only policy when the fixture opts into sharing its C input.
    if compiler == 'gcc' and 'codegen-kcc-policy-only' in d:
        return forb, set(), [], []
    if 'codegen-forbid' in d:
        forb |= set(x.upper() for x in d['codegen-forbid'])
    if 'codegen-allow' in d:
        forb -= set(x.upper() for x in d['codegen-allow'])
    req = set(x.upper() for x in d.get('codegen-require', []))
    forbid_regex = d.get('codegen-forbid-regex', [])
    require_regex = d.get('codegen-require-regex', [])
    if compiler == 'kcc' and any(k.startswith(('codegen-kcc-opt-', 'codegen-kcc-noopt-')) for k in d) and optname not in ('opt', 'noopt'):
        raise ValueError('explicit optimization mode required for ' + str(src))
    if compiler == 'kcc' and optname in ('opt', 'noopt'):
        prefix = 'codegen-kcc-' + optname + '-'
        forbid_regex = forbid_regex + d.get(prefix + 'forbid-regex', [])
        require_regex = require_regex + d.get(prefix + 'require-regex', [])
    return forb, req, forbid_regex, require_regex


def regex_policy_failures(asm_text, forbid_regex, require_regex):
    bad = []
    miss = []
    invalid = []
    for pattern in forbid_regex:
        try:
            if re.search(pattern, asm_text):
                bad.append(pattern)
        except re.error as e:
            invalid.append('%s: %s' % (pattern, e))
    for pattern in require_regex:
        try:
            if re.search(pattern, asm_text) is None:
                miss.append(pattern)
        except re.error as e:
            invalid.append('%s: %s' % (pattern, e))
    return bad, miss, invalid


def wait_process_after_signal(proc, seconds):
    deadline = time.time() + seconds
    while time.time() < deadline:
        rc = proc.poll()
        if rc is not None:
            return rc
        time.sleep(0.05)
    return None


def report_file_result(path):
    if path is None:
        return None
    try:
        text = Path(path).read_text(errors='ignore')
    except OSError:
        return None
    m = re.search(r'(?m)^result=([A-Z_]+)\s*$', text)
    if not m:
        return None
    return m.group(1)


def kill_process_group(proc, sig):
    try:
        os.killpg(proc.pid, sig)
    except OSError:
        pass


def run_cmd(cmd, cwd, log_path, stdin_text=None, timeout=None, done_report_path=None,
            env=None):
    with open(log_path, 'a') as log:
        log.write('$ ' + ' '.join(shlex.quote(str(x)) for x in cmd) + '\n')
        log.flush()
        try:
            if stdin_text is not None:
                p = subprocess.run([str(x) for x in cmd], cwd=str(cwd), input=stdin_text,
                                   text=True, stdout=log, stderr=subprocess.STDOUT,
                                   timeout=timeout, env=env)
                return p.returncode
            p = subprocess.Popen([str(x) for x in cmd], cwd=str(cwd),
                                 stdout=log, stderr=subprocess.STDOUT,
                                 start_new_session=True, env=env)
            deadline = None
            if timeout is not None:
                deadline = time.time() + timeout
            while True:
                rc = p.poll()
                if rc is not None:
                    return rc
                result = report_file_result(done_report_path)
                if result in ('PASS', 'FAIL'):
                    log.write('PY_REPORT_DONE result=%s; terminating process group %s\n' %
                              (result, p.pid))
                    log.flush()
                    kill_process_group(p, signal.SIGTERM)
                    rc = wait_process_after_signal(p, 1.0)
                    if rc is None:
                        kill_process_group(p, signal.SIGKILL)
                        wait_process_after_signal(p, 1.0)
                    return 0 if result == 'PASS' else 1
                if deadline is not None and time.time() >= deadline:
                    log.write('PY_TIMEOUT after %s seconds; terminating process group %s\n' %
                              (timeout, p.pid))
                    log.flush()
                    kill_process_group(p, signal.SIGTERM)
                    rc = wait_process_after_signal(p, 2.0)
                    if rc is None:
                        log.write('PY_TIMEOUT: SIGTERM did not finish; killing process group %s\n' %
                                  p.pid)
                        log.flush()
                        kill_process_group(p, signal.SIGKILL)
                        wait_process_after_signal(p, 2.0)
                    return 124
                time.sleep(0.05)
        except OSError as e:
            log.write('EXEC_ERROR %s\n' % e)
            return 127


def binary_candidates():
    b = PDP10_PREFIX / 'bin'
    return {
        'kcc': [b / 'kcc', b / 'kcc10', b / 'pdp10-kcc'],
        'gcc': [b / 'pdp10-dec-none-gcc', b / 'pdp10-gcc'],
        'p10run': [b / 'p10run'],
    }


def find_one(name):
    for p in binary_candidates()[name]:
        if p.is_file():
            return p
    die('cannot find %s under %s/bin' % (name, PDP10_PREFIX))




def find_libgcc1():
    cands = [
        PDP10_PREFIX / 'share/gcc-pdp10/config/pdp10/libgcc1.s',
        PDP10_PREFIX / 'lib/gcc-lib/pdp10-dec-none/3.2/libgcc1.s',
        PDP10_PREFIX / 'lib/gcc/pdp10-dec-none/3.2/libgcc1.s',
        PDP10_PREFIX / 'lib/gcc/pdp10-dec-none/libgcc1.s',
    ]
    for p in cands:
        if p.is_file():
            return p
    return None


def setup_prefix_env(needed_compilers):
    os.environ['PATH'] = str(PDP10_PREFIX / 'bin') + os.pathsep + os.environ.get('PATH', '')
    # Normalize every legacy installed-tool path variable.  They remain in the
    # child environment only for older helper compatibility, never as inputs.
    os.environ['PDP10_PREFIX'] = str(PDP10_PREFIX)
    if 'kcc' in needed_compilers:
        os.environ['KCC'] = str(find_one('kcc'))
    if 'gcc' in needed_compilers:
        os.environ['PDP10_GCC'] = str(find_one('gcc'))
    os.environ['PDP10_AS'] = str(PDP10_PREFIX / 'bin' / 'pdp10-dec-none-as')
    os.environ['PDP10_ASM'] = os.environ['PDP10_AS']
    if needed_compilers:
        os.environ['P10RUN'] = str(PDP10_PREFIX / 'bin' / 'p10run')
    os.environ['KCC_LIBDIR'] = str(PDP10_PREFIX / 'lib' / 'kcc')


def find_kcc_rt(name):
    cands = [
        PDP10_PREFIX / 'lib/kcc' / name,
        PDP10_PREFIX / 'share/kcc' / name,
    ]
    for p in cands:
        if p.is_file():
            return p
    return None


def find_kcc_freestanding(name):
    """Locate installed OS-independent PDP-6 libc assembly fragments."""
    override = os.environ.get('KCC_FREESTANDING_DIR')
    directory = (Path(override).expanduser() if override else
                 PDP10_PREFIX / 'lib/kcc/freestanding')
    path = directory / name
    return path if path.is_file() else None


def find_gcc_freestanding(name):
    """Locate GCC's OS-independent PDP-6 C library fragments."""
    override = os.environ.get('GCC_FREESTANDING_DIR')
    directory = (Path(override).expanduser() if override else
                 PDP10_PREFIX / 'lib/gcc-lib/pdp10-dec-none/3.2/freestanding')
    path = directory / name
    return path if path.is_file() else None


def gcc_target_include_dir():
    """Use the compiler's installed target libc declarations, when present."""
    override = os.environ.get('GCC_INCLUDE_DIR')
    path = (Path(override).expanduser() if override else
            PDP10_PREFIX / 'pdp10-dec-none/include')
    return path if path.is_dir() else None


def asm_defines_symbol_text(asm_text, name):
    return re.search(r'(?m)^\s*' + re.escape(name) + r':', asm_text) is not None


def libgcc_defined_runtime_symbols(libgcc1, names):
    if libgcc1 is None:
        return set()
    text = read_text(libgcc1)
    return set(name for name in names if asm_defines_symbol_text(text, name))


def test_stubs(asm_text, outdir, exclude=None):
    return selected_test_stubs(asm_text, outdir, exclude=exclude)


def matrix_kind(group):
    if group.startswith('diagnostic'):
        return 'diagnostic'
    if group.startswith('semantic') or group.startswith('validation'):
        return 'semantic'
    if group.startswith('negative'):
        return 'negative'
    if group.startswith('codegen'):
        return 'codegen'
    if group == 'isa':
        # The 105 pdp10-insn/*.c sources are compiler assembly/codegen
        # tests with no runtime entry point.  Previously the known ISA
        # matrix status was never scheduled by any runner.  Do not
        # confuse these C-to-ISA tests with the separate KL10 .s guest.
        return 'codegen'
    return None




def source_exists(test):
    return (ROOT / test).is_file()


def known_test_counts(rows):
    semantic = set()
    codegen = set()
    negative = set()
    for row in rows:
        test = row.get('test', '')
        if not test or not source_exists(test):
            continue
        kind = matrix_kind(row.get('group', ''))
        if kind == 'semantic':
            semantic.add(test)
        elif kind == 'codegen':
            codegen.add(test)
        elif kind == 'negative':
            negative.add(test)
    return len(semantic), len(codegen), len(negative)


FILTER_CHOICES = {
    'family': set(['native', 'base', 'pdp10']),
    'cpu': set(MACHINES),
    'opt': set(['opt', 'noopt', 'o0', 'o1', 'o2', 'os', 'none']),
}


def parse_csv_set(value, label=None, allowed=None):
    if value is None or value == '' or value == 'all':
        return None
    out = set()
    for part in value.split(','):
        part = part.strip().lower()
        if part:
            out.add(part)
    if allowed is not None:
        bad = sorted(out - allowed)
        if bad:
            die('invalid %s filter value(s): %s; expected all or comma-list from: %s' %
                (label, ','.join(bad), ','.join(sorted(allowed))))
    return out or None


def emulator_matrix():
    """Runtime CPU/backend applicability, independent of compiler applicability."""
    matrix = {}
    with (ROOT / 'EMULATOR_MATRIX.tsv').open(encoding='ascii', newline='') as f:
        for row in csv.DictReader(f, delimiter='\t'):
            backend, cpu = row['emulator'], row['cpu']
            if (row['scope'] != 'matrix' or cpu not in MACHINES or
                    not re.fullmatch(r'[a-z0-9-]+', backend)):
                die('invalid EMULATOR_MATRIX.tsv row: ' + repr(row))
            cpus = matrix.setdefault(backend, set())
            if cpu in cpus:
                die('duplicate emulator matrix row: ' + repr(row))
            cpus.add(cpu)
    if matrix.get('simh') != set(MACHINES):
        die('SIMH must cover all canonical compiler matrix CPUs')
    return matrix


def parse_args(argv):
    ap = argparse.ArgumentParser(
        description='Restartable local PDP-10 semantic/codegen sweep runner.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''\
Selection model:
  COMPILER_MATRIX.tsv is the compiler-cell source of truth.
  --family chooses native, base, pdp10, or all.
  --cpu chooses pdp6, ka10, ki10, ks10, or all.
  --emulator defaults to all registered backends; nonsemantic cells run once.
  --cell-file requires an explicit single emulator.
  --opt chooses compiler optimization profile.
  --kind negative checks rejection without requiring a specific diagnostic.
  Source-located diagnostic checks run separately through run-misc-tests.sh.
  pdp10-family cells are never scheduled on pdp6.

Default output:
  summary.txt          current selected-cell totals only
  failures.tsv         current selected-cell failures only
  cells/*/status       per-cell restart checkpoint
  cells/*/cell.log     per-cell details

Common examples:
  ./run-tests.sh --list-only --compiler kcc --family all --cpu all --opt all
  ./run-tests.sh --compiler kcc --family base --cpu pdp6 --opt noopt
  ./run-tests.sh --compiler gcc --family pdp10 --cpu ka10,ki10 --opt o2,os
  ./run-tests.sh --compiler gcc --family base --cpu pdp6 --opt os --kind codegen -j 32
  ./run-tests.sh --skip-failures

Restart behavior:
  Existing passing cells are skipped; semantic compile-only checkpoints are retried.
  Existing failures are rerun by default.
  Add --skip-failures to skip existing failures too.
  Add --reset to remove selected cell checkpoints and reports.
''')
    ap.add_argument('--out-dir', default=os.environ.get('P10_SWEEP_OUTDIR', str(DEFAULT_OUTROOT)),
                    help='stable restart/output directory; default: workdir/full-sweep-current')
    ap.add_argument('--compiler', default=os.environ.get('P10_SWEEP_COMPILER', 'all'),
                    choices=('all', 'kcc', 'gcc', 'asm'), help='compiler or standalone assembly; default: all')
    ap.add_argument('--family', default=os.environ.get('P10_SWEEP_FAMILY', 'all'),
                    metavar='LIST',
                    help='compiler target family/families: all,native,base,pdp10 or comma list')
    ap.add_argument('--cpu', default=os.environ.get('P10_SWEEP_CPU', 'all'),
                    metavar='LIST',
                    help='emulator/runtime CPU(s): all,pdp6,ka10,ki10,ks10 or comma list')
    ap.add_argument('--emulator', choices=('all', *emulator_matrix()),
                    default='all',
                    help='execution backend (default: all); all runs SIMH plus compatible '
                         'alternate semantic backends from EMULATOR_MATRIX.tsv')
    ap.add_argument('--opt', '--optlevel', default=os.environ.get('P10_SWEEP_OPT', 'all'),
                    metavar='LIST',
                    help='optimization profile(s): all,opt,noopt,o0,o1,o2,os or comma list')
    ap.add_argument('--kind', default=os.environ.get('P10_SWEEP_KIND', 'all'),
                    choices=('all', 'semantic', 'codegen', 'negative', 'diagnostic'),
                    help='test kind to run; default: all')
    source_group = ap.add_mutually_exclusive_group()
    source_group.add_argument('--source', default=None,
                              help='run only this exact COMPILER_MATRIX.tsv source path')
    source_group.add_argument('--source-file', default=None, metavar='PATH',
                              help='read exact matrix source paths, one per line; '
                                   'comments and blanks allowed, duplicates rejected')
    source_group.add_argument('--cell-file', default=None, metavar='PATH',
                              help='replay only exact failing/incomplete cells '
                                   'listed in prior checkpoint TSV (no PASS cells)')
    ap.add_argument('--include-rtl-too-long', action='store_true',
                    help='include runtime-budget exclusions on RTL backends')
    ap.add_argument('--archive-sources', metavar='DIR',
                    help='execute archived source-only assembly with the normal '
                         'semantic oracle, without recompiling the test')
    ap.add_argument('--skip-failures', action='store_true',
                    help='also skip old failing cells, not only pass/compile_only cells')
    ap.add_argument('--exit-policy', choices=('strict', 'ice-only'),
                    default='strict',
                    help='strict: fail on any non-PASS; ice-only: preserve all '
                         'failures but exit nonzero only for compiler ICE, '
                         'harness/policy failures or incomplete coverage')
    ap.add_argument('--reset', action='store_true',
                    help='remove selected cell checkpoints and current reports, then exit')
    ap.add_argument('--list-only', action='store_true',
                    help='print selected cell count and exit without running')
    ap.add_argument('--sources-only', action='store_true',
                    help='emit assembler sources only, without assembling, linking or '
                         'running emulators; use a separate output/checkpoint directory')
    ap.add_argument('-j', '--jobs', type=int, default=int(os.environ.get('P10_SWEEP_JOBS', '1')),
                    help='parallel test cells; default: 1')
    ap.add_argument('--overall-v1', nargs=3, type=int, default=None,
                    help=argparse.SUPPRESS)
    return ap.parse_args(argv)


def profile_selected(cell, compiler_filter, family_filter, cpu_filter, opt_filter):
    if compiler_filter != 'all' and cell.get('compiler') != compiler_filter:
        return False
    if family_filter is not None and cell.get('family') not in family_filter:
        return False
    if cpu_filter is not None and cell.get('machine') not in cpu_filter:
        return False
    if opt_filter is not None and cell.get('optname') not in opt_filter:
        return False
    return True


def validate_filter_combo(family_filter, cpu_filter):
    if family_filter == set(['pdp10']) and cpu_filter == set(['pdp6']):
        die('invalid filter combination: family pdp10 cannot run on cpu pdp6')


def kcc_profiles():
    out = []
    for optname, extra in KCC_OPTS:
        for mach in MACHINES:
            out.append({'compiler': 'kcc', 'profile': 'kcc-' + mach + '-' + optname,
                        'family': 'native', 'arch': mach, 'machine': mach,
                        'extra': extra, 'optname': optname, 'matrix_column': mach})
        for mach in MACHINES:
            out.append({'compiler': 'kcc', 'profile': 'kcc-base-' + optname,
                        'family': 'base', 'arch': 'base', 'machine': mach,
                        'extra': extra, 'optname': optname, 'matrix_column': mach + '_base'})
        for mach in ('ka10', 'ki10', 'ks10'):
            out.append({'compiler': 'kcc', 'profile': 'kcc-pdp10-' + optname,
                        'family': 'pdp10', 'arch': 'pdp10', 'machine': mach,
                        'extra': extra, 'optname': optname, 'matrix_column': mach + '_pdp10'})
    return out


def gcc_profiles():
    out = []
    for optname, optflag in GCC_OPTS:
        for mach in MACHINES:
            out.append({'compiler': 'gcc', 'profile': 'gcc-' + mach + '-' + optname,
                        'family': 'native', 'arch': mach, 'machine': mach,
                        'opt': optflag, 'optname': optname, 'matrix_column': mach + '_gcc_' + optname})
        for mach in MACHINES:
            out.append({'compiler': 'gcc', 'profile': 'gcc-base-' + optname,
                        'family': 'base', 'arch': 'base', 'machine': mach,
                        'opt': optflag, 'optname': optname, 'matrix_column': mach + '_gcc_base_' + optname})
        for mach in ('ka10', 'ki10', 'ks10'):
            out.append({'compiler': 'gcc', 'profile': 'gcc-pdp10-' + optname,
                        'family': 'pdp10', 'arch': 'pdp10', 'machine': mach,
                        'opt': optflag, 'optname': optname, 'matrix_column': mach + '_gcc_pdp10_' + optname})
    return out


def all_profiles():
    # Standalone architectural guests have no C compiler/optimization.
    assembly = [dict(compiler='asm', profile='asm-' + cpu,
                     family='native', arch=cpu, machine=cpu,
                     optname='none', matrix_column=cpu)
                for cpu in ('pdp6', 'ka10')]
    return kcc_profiles() + gcc_profiles() + assembly


def active_matrix_status(kind, value):
    value = (value or '').strip().lower()
    if kind == 'semantic':
        return value in SEMANTIC_MATRIX_STATUSES
    if kind == 'codegen':
        return value in CODEGEN_MATRIX_STATUSES
    if kind == 'negative':
        return value in NEGATIVE_MATRIX_STATUSES
    if kind == 'diagnostic':
        return value in DIAGNOSTIC_MATRIX_STATUSES
    return False


def linkage_profiles(test, profile, policy, candidates):
    """Expand explicit per-unit compiler choices using ordinary profiles.

    Only the shared base normalized-71 ABI is admitted. Separate units
    keep their declared order and each is independently compiled.
    """
    units = policy.get('semantic-link-unit', [])
    if (not units or policy.get('semantic-link-abi') != ['normalized71']
            or profile['family'] != 'base'):
        raise ValueError('invalid semantic linkage policy: ' + test)
    choices = []
    paths = {(ROOT / test).resolve()}
    for unit in units:
        if len(unit) < 2:
            raise ValueError('missing semantic companion profile: ' + test)
        source = unit[0]
        path = (ROOT / source).resolve()
        if (not path.is_relative_to(ROOT) or not path.is_file() or
                path.suffix != '.c' or path in paths or
                Path(source).is_absolute() or '..' in Path(source).parts or
                any(ch.isspace() for ch in source)):
            raise ValueError('invalid/duplicate semantic companion: ' + source)
        paths.add(path)
        seen = set()
        profiles = []
        for choice in unit[1:]:
            key = tuple(choice.split(':')) + (profile['machine'], profile['family'])
            if key in seen or key not in candidates or key[0] not in ('gcc', 'kcc'):
                raise ValueError('invalid/duplicate semantic companion profile: ' + choice)
            seen.add(key)
            profiles.append((source, candidates[key]))
        choices.append(profiles)
    for companions in itertools.product(*choices):
        cell = dict(profile, companions=companions)
        cell['profile'] += ''.join('-with-' + peer['compiler'] + '-' +
                                   peer['optname'] for _, peer in companions)
        yield cell


def companion_sources(cell):
    """Keep the original single-unit checkpoint spelling."""
    return ' '.join(source for source, _ in cell.get('companions', ()))


def build_cells(rows, profiles, kind_filter=None):
    semantic_cells = []
    codegen_cells = []
    missing = []
    ignored_status = {}
    peer_profiles = {(p['compiler'], p['optname'], p['machine'], p['family']): p
                     for p in all_profiles()}
    for row in rows:
        test = row.get('test', '')
        kind = matrix_kind(row.get('group', ''))
        if not kind or not test:
            continue
        if kind_filter is not None and kind != kind_filter:
            continue
        if not source_exists(test):
            missing.append(test)
            continue
        linkage = (directives(ROOT / test)
                   if row.get('group') == 'semantic-linkage' else None)
        assembly = row.get('group') == 'semantic-assembly'
        for profile in profiles:
            if assembly != (profile['compiler'] == 'asm'):
                continue
            col = profile.get('matrix_column', '')
            value = (row.get(col, '') or '').strip().lower()
            if active_matrix_status(kind, value):
                cell = dict(profile)
                cell['kind'] = kind
                cell['matrix_status'] = value
                cell['matrix_column'] = col
                if kind == 'semantic':
                    if linkage is not None:
                        semantic_cells.extend((test, linked) for linked in
                            linkage_profiles(test, cell, linkage, peer_profiles))
                    else:
                        semantic_cells.append((test, cell))
                else:
                    codegen_cells.append((test, cell))
            elif value not in INACTIVE_MATRIX_STATUSES:
                ignored_status[value] = ignored_status.get(value, 0) + 1
    return semantic_cells, codegen_cells, sorted(set(missing)), ignored_status


def cell_key(src, cell, kind=None):
    return (src, cell.get('machine', ''), cell.get('compiler', ''), cell.get('profile', ''), kind or cell.get('kind', ''))


def cell_dir(outroot, src, cell):
    name = safe_name('%s__%s__%s__%s' % (cell['compiler'], cell['profile'], cell['machine'], src))
    return outroot / 'cells' / name


def status_path(outroot, src, cell):
    return cell_dir(outroot, src, cell) / 'status'


def read_status_file(path):
    if not path.is_file():
        return None
    row = {}
    try:
        with open(path, 'r', encoding='utf-8', errors='replace') as f:
            for line in f:
                line = line.rstrip('\n')
                if not line or line.startswith('#') or '=' not in line:
                    continue
                key, value = line.split('=', 1)
                row[key] = value
    except OSError:
        return None
    return row or None

def semantic_runtime_compiler(compiler):
    # A standalone fixture uses the existing non-OS runtime prefix.
    return 'kcc' if compiler == 'asm' else compiler


def read_cell_status(outroot, src, cell, archive_digests=None):
    row = read_status_file(status_path(outroot, src, cell))
    if not row:
        return None
    key = (row.get('test', ''), row.get('machine', ''), row.get('compiler', ''),
           row.get('profile', ''), row.get('kind', ''))
    if key != cell_key(src, cell):
        return None
    if cell.get('kind') == 'sources':
        if row.get('companion', '') != companion_sources(cell):
            return None
        if row.get('status') == 'compile_only':
            artifacts = [row.get('asm', '')]
            adir = cell_dir(outroot, src, cell) / 'asm'
            companions = cell.get('companions', ())
            artifacts += [adir / ('companion.s' if len(companions) == 1
                                  else 'companion-%d.s' % (i + 1))
                          for i in range(len(companions))]
            if not all(path and Path(path).is_file() for path in artifacts):
                return None
    if cell.get('kind') == 'semantic':
        # A semantic checkpoint without guest execution is not a PASS.
        # Retry it even when the previous runner classified it compile_only.
        if row.get('status') == 'compile_only':
            return None
        # A historical PASS linked against the generic lib/libc.a must
        # never be reused as evidence for the compiler-owned stdlib.
        # Also invalidate a PASS after the installed compiler archive
        # changes. This is specific to execution, not codegen-only tests.
        if row.get('runtime_library_policy') != COMPILER_STDLIB_POLICY:
            return None
        if row.get('companion', '') != companion_sources(cell):
            return None
        compiler = semantic_runtime_compiler(cell['compiler'])
        if archive_digests is None:
            digest = compiler_stdlib_sha256(PDP10_PREFIX, compiler)
        else:
            if compiler not in archive_digests:
                archive_digests[compiler] = compiler_stdlib_sha256(
                    PDP10_PREFIX, compiler)
            digest = archive_digests[compiler]
        if row.get('runtime_library_sha256') != digest:
            return None
    return row


def write_status_file(outroot, line, companion=None):
    src, machine, compiler, profile, kind = line[:5]
    cdir = outroot / 'cells' / safe_name('%s__%s__%s__%s' % (compiler, profile, machine, src))
    cdir.mkdir(parents=True, exist_ok=True)
    path = cdir / 'status'
    row = dict(zip(STATUS_FIELDS, line))
    with open(path, 'w', encoding='utf-8') as f:
        f.write('# transient restart checkpoint; COMPILER_MATRIX.tsv is the only matrix\n')
        for key in STATUS_FIELDS:
            f.write('%s=%s\n' % (key, row.get(key, '')))
        if companion:
            f.write('companion=%s\n' % companion)
        if kind == 'semantic':
            f.write('runtime_library_policy=%s\n' % COMPILER_STDLIB_POLICY)
            f.write('runtime_library_sha256=%s\n' %
                    compiler_stdlib_sha256(PDP10_PREFIX,
                                            semantic_runtime_compiler(compiler)))



class SweepProgress:
    """Rate-limited ASCII progress; use complete lines in redirected logs."""

    def __init__(self, label, total, stream=None, overall=None):
        self.label = label
        self.total = total
        self.stream = sys.stderr if stream is None else stream
        self.tty = self.stream.isatty() and os.environ.get('TERM') != 'dumb'
        self.start = time.monotonic()
        self.last = self.start
        self.lines = 0
        self.drawn_size = None
        # (all selected cells, already credited cells), not a second
        # execution counter. The parent supplies the previous stages.
        self.overall = overall

    def terminal_size(self):
        """Measure the terminal actually receiving the progress display."""
        if not self.tty:
            return None
        try:
            size = os.get_terminal_size(self.stream.fileno())
        except (AttributeError, OSError, ValueError):
            return None
        if size.columns < 2 or size.lines < (2 if self.overall else 1):
            return None
        return size

    def clear(self):
        if not self.lines:
            return
        if self.terminal_size() == self.drawn_size:
            self.stream.write('\r\x1b[2K' +
                              '\x1b[1A\r\x1b[2K' * (self.lines - 1))
        else:
            # A resize can reflow the old frame into a different number
            # of physical rows. Leave it in scrollback rather than erase
            # unrelated output using an outdated cursor position.
            self.stream.write('\r\n')
        self.stream.flush()
        self.lines = 0
        self.drawn_size = None

    @staticmethod
    def line(label, done, total):
        fraction = min(1.0, done / total) if total else 1.0
        filled = int(24 * fraction)
        return '%s [%s%s] %d/%d %5.1f%%' % (
            label, '#' * filled, '-' * (24 - filled), done, total,
            100 * fraction)

    def update(self, done, detail='', force=False, final=False):
        now = time.monotonic()
        if not (force or final) and now - self.last < 2:
            return
        self.last = now
        local = self.line(self.label, done, self.total)
        local += ' elapsed %.0fs%s' % (now - self.start,
                                       (' ' + detail) if detail else '')
        lines = [local]
        if self.overall is not None:
            total, offset = self.overall
            lines.insert(0, self.line('Overall processed', offset + done,
                                      total))
        self.clear()
        size = self.terminal_size()
        if size is not None:
            # The last column may trigger automatic wrapping. Explicit
            # CR before every LF (and at the start of the frame) works
            # even on terminals without ONLCR newline translation.
            width = size.columns - 1
            self.stream.write('\r' + '\r\n'.join(
                line[:width] for line in lines) + ('\r\n' if final else '\r'))
            if not final:
                self.lines = len(lines)
                self.drawn_size = size
        elif self.tty:
            # No trustworthy geometry: report complete lines without
            # cursor-up operations, which could overwrite other output.
            self.stream.write('\r' + '\r\n'.join(lines) + '\r\n')
        else:
            self.stream.write('\n'.join(lines) + '\n')
        self.stream.flush()


def checkpoint_scan(outroot, semantic_cells, codegen_cells, progress=None):
    """Stream checkpoints; hash each runtime once per scan.

    A fresh or empty cells directory needs no per-cell filesystem lookups.
    Recompute the digest cache for each new scan, not across runs.
    """
    total = len(semantic_cells) + len(codegen_cells)
    bar = SweepProgress(progress, total) if progress else None
    if bar:
        bar.update(0, force=True)
    try:
        with os.scandir(outroot / 'cells') as entries:
            empty = next(entries, None) is None
    except FileNotFoundError:
        empty = True
    digests = {}
    scanned = 0
    try:
        for cells in (semantic_cells, codegen_cells):
            for src, cell in cells:
                row = None if empty else read_cell_status(
                    outroot, src, cell, digests)
                yield src, cell, row
                scanned += 1
                if bar:
                    bar.update(scanned)
    finally:
        if bar:
            detail = 'no previous checkpoints' if empty else ''
            if scanned != total:
                detail = 'interrupted'
            bar.update(scanned, detail, final=True)


def collect_selected_statuses(outroot, semantic_cells, codegen_cells,
                              progress=None):
    rows = []
    for src, cell, row in checkpoint_scan(
            outroot, semantic_cells, codegen_cells, progress):
        if row:
            rows.append(row)
        else:
            rows.append({'test': src, 'machine': cell['machine'], 'compiler': cell['compiler'],
                         'profile': cell['profile'], 'kind': cell['kind'], 'status': 'not_run',
                         'elapsed': '', 'asm': '', 'report': ''})
    return rows


def write_rows_tsv(path, fields, rows):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=fields, delimiter='\t', lineterminator='\n', extrasaction='ignore')
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def write_failures(outroot, semantic_cells, codegen_cells, selected_rows=None):
    if selected_rows is None:
        selected_rows = collect_selected_statuses(outroot, semantic_cells,
                                                  codegen_cells)
    rows = [r for r in selected_rows if r.get('status') not in PASS_STATUSES]
    # Incomplete or missing checkpoints must be reported as failures too.
    # Do not add `running` to FAIL_STATUSES: an interrupted cell must always
    # be retried, even when --skip-failures is requested.
    write_rows_tsv(outroot / 'failures.tsv', FAILURE_FIELDS, rows)
    return rows



def plan_restart(outroot, semantic_cells, codegen_cells, skip_failures,
                 progress=None):
    counts = {
        'selected': len(semantic_cells) + len(codegen_cells),
        'old_green': 0,
        'old_fail': 0,
        'old_other': 0,
        'old_skipped': 0,
        'new_missing': 0,
        'to_run': 0,
    }
    old_status_counts = {}
    semantic_run = []
    codegen_run = []

    def classify(row):
        if not row:
            counts['new_missing'] += 1
            counts['to_run'] += 1
            return True
        status = row.get('status', '')
        old_status_counts[status] = old_status_counts.get(status, 0) + 1
        if status in PASS_STATUSES:
            counts['old_green'] += 1
            counts['old_skipped'] += 1
            return False
        if status in FAIL_STATUSES:
            counts['old_fail'] += 1
            if skip_failures:
                counts['old_skipped'] += 1
                return False
        else:
            counts['old_other'] += 1
        counts['to_run'] += 1
        return True

    for src, cell, row in checkpoint_scan(
            outroot, semantic_cells, codegen_cells, progress):
        if classify(row):
            target = semantic_run if cell['kind'] == 'semantic' else codegen_run
            target.append((src, cell))
    return semantic_run, codegen_run, counts, old_status_counts


def remove_selected_cells(outroot, semantic_cells, codegen_cells):
    removed = 0
    for src, cell in semantic_cells + codegen_cells:
        cdir = cell_dir(outroot, src, cell)
        if cdir.exists():
            shutil.rmtree(str(cdir))
            removed += 1
    for name in ('summary.txt', 'failures.tsv', 'all-results.tsv', 'selected-cells.tsv', 'results.tsv'):
        try:
            (outroot / name).unlink()
        except OSError:
            pass
    return removed


# The dual-compiler C99 contract is explicit. Never use support headers
# to supply a missing mandatory header in a conformance probe.
C99_DUAL_SOURCES = frozenset(
    line.split('\t')[1] for line in
    (ROOT / 'manifests/PDP10-C99-DUAL-COMPILER-20261201-v9.tsv').read_text().splitlines()[1:])
C99_HEADER_PROBES = frozenset('tests/semantic/c99/c99-'+name+'-v1.c' for name in
    ('float-limits','stddef','stdarg','stdbool-iso646','stdint','ucn-literal'))

def compile_to_asm(cell, src, asm_path, log_path, bins, extra_options=()):
    # The extended pragma fixture was admitted first for KCC.  Keep
    # its original bytes and historical manifest, and now run both
    # compilers in the same strict language mode.
    c99 = (src in C99_DUAL_SOURCES or
           (cell['compiler'] == 'gcc' and
            src in ('tests/semantic/regression/kcc-c99-pragma-v66k.c',
                    'tests/semantic/regression/kcc-c99-inline-linkage-v66m.c')))
    compiler_headers_only = src in C99_HEADER_PROBES
    if cell['compiler'] == 'kcc':
        source_directives = directives(ROOT / src)
        extra_kcc = source_directives.get('codegen-kcc-extra', [])
        if c99:
            extra_kcc = extra_kcc + ['-Pc99']
        # The unchanged entry/exit profiling test requires real hooks.
        # This is an explicit test compile option, not an optimization.
        if src in ('tests/semantic/upstream/extensions/eeprof-1.c',
                   'tests/semantic/regression/kcc-instrument-abi-v66f.c'):
            extra_kcc = extra_kcc + ['-finstrument-functions']
        # The imported test already exposes a small-target byte budget.
        # Two default arrays exceed the 4096-word automatic heap; use
        # 16000 of its 16384 target bytes, reserving 384 for metadata.
        # Preserve the original source and full independent array oracle.
        if src == 'tests/todo/generic/960521-1.c':
            extra_kcc = extra_kcc + ['-DSTACK_SIZE=16000']
        # The imported large-struct codegen test also provides a target
        # size knob. Two 10,000,003-word objects cannot be represented in
        # flat PDP-10 memory; use 16,387 words per object (32,774 total),
        # retaining both global objects and all member stores.
        if src == 'tests/codegen/upstream-gcc/torture-unsorted/stuct.c':
            extra_kcc = extra_kcc + ['-DSTACK_SIZE=131072']
        # Enable the original noreturn link oracle only for this test
        # and optimized KCC profiles. Other tests may assume GCC-only
        # transformations if the macro is supplied globally.
        if src in ('tests/todo/generic/builtin-noret-1.c',
                   'tests/semantic/regression/kcc-noreturn-linkage-v65v.c') and cell['optname'] == 'opt':
            extra_kcc = extra_kcc + ['-D__OPTIMIZE__=1']
        preprocess_kind = source_directives.get('codegen-kcc-preprocess', [])
        if preprocess_kind:
            kind = preprocess_kind[0]
            generated_input = kind in ('long-macro', 'long-string')
            if kind == 'source':
                source_path = ROOT / src
            elif kind in ('long-macro', 'long-string'):
                # The cell directory already provides uniqueness.  Avoid
                # repeating the long test identity in this generated input:
                # old KCC rejects input pathnames over 169 characters.
                source_path = asm_path.parent / 'input.c'
                if kind == 'long-macro':
                    macro = 'DAIMON_' + 'X' * 4096
                    source_path.write_text('#define ' + macro + ' 1\n#ifdef ' +
                                           macro + '\nint long_macro_ok;\n#endif\n')
                else:
                    source_path.write_text('char *s = "' + 'a' * 400000 + '";\n')
            else:
                raise RuntimeError('unknown preprocessor regression kind: ' + kind)
            target_include = kcc_include_dir()
            if generated_input:
                # Use a cell-local CWD and basename for synthetic inputs.
                # Even an arbitrarily deep --out-dir then cannot exceed
                # KCC's legacy pathname-length limit for the input token.
                source_arg = source_path.name
                compile_dir = source_path.parent
                include_flags = [
                    '-I' + str(ROOT / Path(src).parent),
                    '-I' + str(ROOT / 'support/kcc'),
                    '-I' + str(ROOT / 'support/common'),
                    '-I' + str(ROOT / 'support/include')]
            else:
                source_arg = str(source_path)
                compile_dir = ROOT
                include_flags = [
                    '-I' + str(Path(src).parent),
                    '-Isupport/kcc/',
                    '-Isupport/common/',
                    '-Isupport/include/']
            cmd = [str(bins['kcc']), '-E'] + list(cell.get('extra', [])) + extra_kcc + [
                '-x=' + cell['arch']] + include_flags + (
                ['-I' + str(target_include)] if target_include else []) + [source_arg]
            try:
                with open(asm_path, 'w') as output, open(log_path, 'w') as errors:
                    result = subprocess.run(cmd, cwd=str(compile_dir), stdout=output,
                                            stderr=errors, timeout=COMPILE_TIMEOUT)
                if result.returncode < 0 or result.returncode > 128:
                    return 'signal'
                return 'pass' if result.returncode == 0 else 'fail'
            except subprocess.TimeoutExpired:
                return 'timeout'
        # KCC limits filenames to 169 characters.  Compiler output goes to
        # the existing private per-cell ASM directory with a short -R name;
        # atomically rename the result to the stable checkpoint filename.
        # This works even when callers choose a deeply nested --out-dir.
        kcc_output = asm_path.parent / 'unit.s'
        if kcc_output.exists():
            kcc_output.unlink()
        compile_dir = asm_path.parent
        extra_kcc = [('-I' + str(ROOT / option[2:])
                      if option.startswith('-I') and
                      not Path(option[2:]).is_absolute() else option)
                     for option in extra_kcc]
        target_include = kcc_include_dir()
        cmd = [str(bins['kcc']), '-S', '-v=nostats'] + list(cell.get('extra', [])) + list(extra_options) + extra_kcc + [
            '-x=' + cell['arch'],
            # KCC does not implicitly search the directory containing a
            # relative input C file for adjacent quote/macro includes.
            '-I' + str(ROOT / Path(src).parent),
            '-I' + str(ROOT / 'support/kcc'),
            '-I' + str(ROOT / 'support/common'),
            '-I' + str(ROOT / 'support/include'),
        ] + (['-I' + str(target_include)] if target_include else []) + [
            '-R=unit',
            str(ROOT / src),
        ]
    elif cell['compiler'] == 'gcc':
        target_include = gcc_target_include_dir()
        # GCC header-chain regressions need source-specific include paths,
        # just as the KCC preprocessor tests do.  Do not use KCC flags:
        # the two compiler command lines have independent contracts.
        extra_gcc = directives(ROOT / src).get('codegen-gcc-extra', [])
        if c99:
            extra_gcc = extra_gcc + ['-std=iso9899:1999', '-pedantic-errors', '-ffreestanding']
        # The upstream function-entry/exit profiling test requires the
        # explicit instrumentation option. Preserve the original source.
        if src == 'tests/semantic/upstream/extensions/eeprof-1.c':
            extra_gcc = extra_gcc + ['-finstrument-functions', '-D__pdp10__']
        if src in GCC_CONSOLE_STREAM_SOURCES_V1:
            extra_gcc = extra_gcc + ['-I' + str(ROOT / 'support/gcc/console-include-v1')]
        # The original 960521 test exposes STACK_SIZE for small targets.
        # Its default two 32768-word arrays cannot fit in a 64K machine.
        # The v59x automatic heap supplies 16384 target C bytes; budget
        # 16000 for the two payloads, leaving 384 for allocator metadata.
        # Keep the original source and the independent 4096-word-array
        # regression intact.  This is GCC-only target configuration.
        if src == 'tests/todo/generic/960521-1.c':
            extra_gcc = extra_gcc + ['-DSTACK_SIZE=16000']
        if src == 'tests/semantic/regression/kcc-bool-field-storage-v66h.c':
            extra_gcc = extra_gcc + ['-std=gnu99']
        # Historical batch06 runtime tests require ISO C99. Keep the
        # immutable sources intact and select the original language mode.
        if src in (
                'tests/semantic/gcc-historical-b06-v1/c99-complit-1.c',
                'tests/semantic/gcc-historical-b06-v1/c99-fordecl-1.c',
                'tests/semantic/gcc-historical-b06-v1/c99-scope-1.c',
                'tests/semantic/gcc-historical-b06-v1/c99-scope-2.c'):
            extra_gcc = extra_gcc + ['-std=iso9899:1999', '-pedantic-errors']
        # These compile-only originals require C99 array decay and restrict.
        # GNU99 also retains the original __typeof conditional-type oracle.
        if src in (
                'tests/codegen/gcc-historical-b05-v1/c99-array-lval-3.c',
                'tests/codegen/gcc-historical-b06-v1/c99-condexpr-1.c'):
            extra_gcc = extra_gcc + ['-std=gnu99']
        cmd = [str(bins['gcc']), '-S', cell['opt'], '-march=' + cell['arch']] + list(extra_options) + extra_gcc + [
               '-I' + str(ROOT / 'support/gcc'),
               '-I' + str(ROOT / 'support/common'),
               '-I' + str(ROOT / 'support/include')] + (
               ['-I' + str(target_include)] if target_include else []) + [
               str(ROOT / src), '-o', str(asm_path)]
    else:
        raise RuntimeError('unsupported compiler family: %s' % cell['compiler'])
    if compiler_headers_only:
        cmd = [arg for arg in cmd if not arg.startswith('-I' + str(ROOT / 'support'))]
    rc = run_cmd(cmd, compile_dir if cell['compiler'] == 'kcc' else ROOT,
                 log_path, timeout=COMPILE_TIMEOUT)
    if cell['compiler'] == 'kcc' and rc == 0 and kcc_output.is_file():
        kcc_output.replace(asm_path)
    if rc == 124:
        return 'timeout'
    # 125..127 are launcher/command failure statuses, not diagnosed C
    # errors.  Negative tests must never treat exit 127 as a PASS.
    if rc in (125, 126, 127):
        return 'setup_fail'
    if rc < 0 or rc >= 128:
        return 'signal'
    if rc == 0:
        return 'pass' if asm_path.is_file() else 'no_output'
    return 'fail'


def compile_failure_status(result, diagnostics=''):
    """Classify a failed compile without losing launch/ICE information."""
    if result in ('timeout', 'setup_fail'):
        return result
    if result == 'signal' or (result == 'fail' and ICE_RE.search(diagnostics)):
        return 'compiler_ice'
    return 'compile_fail'


def codegen_macro_probe(cell, source_directives, cdir, bins, log_path):
    """Check the original compiler target macros, not a source heuristic.

    This runs only when a registered codegen source explicitly declares a
    macro oracle.  A failed preprocessor check is a real failing policy
    assertion, while a crash/timeout/launcher error keeps its own status.
    """
    required = source_directives.get('codegen-require-macro', [])
    forbidden = source_directives.get('codegen-forbid-macro', [])
    if not required and not forbidden:
        return 'pass'
    source, errors = macro_probe_source(required, forbidden)
    if errors:
        with log_path.open('a') as log:
            log.write('invalid codegen macro policy: %s\n' % ' | '.join(errors))
        return 'policy_fail'
    directory = cdir / 'asm'
    probe = directory / 'macro-oracle-v1.c'
    probe.write_text(source, encoding='ascii')
    if cell['compiler'] == 'kcc':
        cmd = [str(bins['kcc']), '-E'] + list(cell.get('extra', [])) + [
            '-x=' + cell['arch'], probe.name]
    else:
        cmd = [str(bins['gcc']), '-E', cell['opt'],
               '-march=' + cell['arch'], probe.name]
    rc = run_cmd(cmd, directory, log_path, timeout=COMPILE_TIMEOUT)
    diagnostic = read_text(log_path)
    if rc == 0:
        return 'pass'
    if rc == 124:
        return 'timeout'
    if rc in (125, 126, 127):
        return 'setup_fail'
    if rc < 0 or rc >= 128 or ICE_RE.search(diagnostic):
        return 'compiler_ice'
    with log_path.open('a') as log:
        log.write('codegen macro policy failed for %s %s\n' %
                  (cell['compiler'], cell['arch']))
    return 'policy_fail'


def p10run_step_limit_exhausted(report_path):
    """Inspect the simulator report without loading its trace into RAM."""
    try:
        with open(report_path, 'r', errors='replace') as stream:
            return any('Step expired, PC:' in line for line in stream)
    except OSError:
        return False


def p10run_simulator_wall_timeout(report_path):
    """Recognize SIMH timeout from p10run's own report status, not exit 1.

    p10run itself returns 1 for an unmet expectation, but also returns 1
    when SIMH times out with rc=124. The simulator never reaches the
    guest exit/readback in the latter case. Require the report's own
    explicit rc=124 and failed result, not just the word 'timeout' in a
    transient log or an old report.
    """
    try:
        with open(report_path, 'r', errors='replace') as stream:
            header = []
            for line in stream:
                if line.startswith('========== simh output'):
                    break
                header.append(line.strip())
                if len(header) > 32:
                    break
        return 'rc=124' in header and 'result=FAIL' in header
    except OSError:
        return False


def p10run_failure_status(returncode, output, step_limit_exhausted=False):
    """Distinguish an unresolved/failed target link from a guest failure.

    A p10run return code alone cannot differentiate a target linker error
    from an assertion failed by a running PDP-10 program.  Keep the actual
    linker failure observable instead of reporting a nonexistent runtime.
    """
    if returncode == 0:
        return 'pass'
    if returncode == 124:
        return 'timeout'
    # These are launcher failures, not PDP-10 program failures. A host
    # process killed by a signal likewise provides no guest assertion.
    if returncode in (125, 126, 127) or returncode < 0 or returncode >= 128:
        return 'setup_fail'
    if 'p10run: link failed' in output:
        return 'link_fail'
    # SIMH's STEP command can stop normally after its instruction budget
    # without executing HALT or the test's exit path.  The startup's
    # initial __test_exit=1 is then not a failed guest assertion.
    if step_limit_exhausted:
        return 'timeout'
    return 'run_fail'


def write_cell_result(outroot, line):
    write_status_file(outroot, line)


def begin_cell_run(outroot, src, cell, kind):
    """Prepare a selected cell for a fresh attempt.

    A cell directory may contain stale asm, logs, and p10run report files from
    an earlier failed or timed-out attempt.  Delete the directory before each
    real attempt so a current timeout cannot be paired with an old PASS report.
    Write a transient running checkpoint immediately after the cleanup; if the
    runner is killed, restart planning sees old_other/running and retries it.
    """
    cdir = cell_dir(outroot, src, cell)
    if cdir.exists():
        shutil.rmtree(str(cdir))
    cdir.mkdir(parents=True, exist_ok=True)
    write_status_file(outroot, [src, cell['machine'], cell['compiler'],
                                cell['profile'], kind, 'running', '0.00', '', ''])
    return cdir


def run_assembly_cell(idx, total, src, cell, outroot, bins, announce=True):
    # Assembly is an ordinary semantic cell, with its own explicit
    # readback/HALT oracle instead of the C startup/return contract.
    cdir = begin_cell_run(outroot, src, cell, 'semantic')
    rdir = cdir / 'run'
    rdir.mkdir()
    log_path = cdir / 'cell.log'
    log_path.write_text('')
    t0 = time.time()
    source = ROOT / src
    text = read_text(source)
    expectations = re.findall(r'(?m)^; semantic-expect: (.*)$', text)
    budgets = re.findall(r'(?m)^; semantic-step-limit: (.*)$', text)
    report = log_path
    if (not expectations or
            not all(re.fullmatch(r'\w+=[0-7]+', item) for item in expectations) or
            len({item.split('=')[0] for item in expectations}) != len(expectations) or
            len(budgets) != 1 or not re.fullmatch(r'[1-9][0-9]*', budgets[0])):
        status = 'policy_fail'
        log_path.write_text('missing assembly result or instruction budget policy\n')
    else:
        emulator = cell.get('emulator', 'simh')
        run_name = execution_name(src)
        p10_timeout, cell_timeout = semantic_wall_budget(cell, src)
        cmd = [str(bins['p10run']), '--machine', cell['machine'],
               '--emulator', emulator, '--mode', 'deposit', '--exec-mode', 'step',
               '--step-limit', budgets[0], '--timeout', p10_timeout,
               '--workdir', str(rdir), '--name', run_name]
        for expectation in expectations:
            cmd += ['--expect', expectation]
        cmd.append(str(source))
        runtime_env = compiler_stdlib_env(outroot, PDP10_PREFIX, 'kcc')
        runtime_env['P10RUN_EMULATOR'] = emulator
        report_path = rdir / (run_name + '.report.txt')
        rc = run_cmd(cmd, ROOT, log_path, timeout=cell_timeout,
                     done_report_path=report_path if emulator == 'simh' else None,
                     env=runtime_env)
        if report_path.is_file():
            report = report_path
        step_exhausted = (p10run_step_limit_exhausted(report_path) or
                          p10run_simulator_wall_timeout(report_path))
        status = p10run_failure_status(rc, read_text(log_path), step_exhausted)
        if status == 'pass':
            # Successful readbacks alone cannot prove guest termination.
            halted = passed = False
            if report_path.is_file():
                with report_path.open(encoding='ascii', errors='replace') as stream:
                    for line in stream:
                        halted |= ('HALT instruction' in line if emulator == 'simh'
                                   else line.strip() == 'termination=HALT')
                        passed |= line.strip() == 'result=PASS'
            if not (halted and passed):
                status = 'timeout' if step_exhausted else 'run_fail'
    line = [src, cell['machine'], 'asm', cell['profile'], 'semantic',
            status, '%.2f' % (time.time() - t0), str(source), str(report)]
    write_cell_result(outroot, line)
    return status


def archived_assembly(src, cell, dest, log, index=None):
    """Copy one exact archived cell input; never fall back to compilation."""
    directory = cell_dir(Path(cell['archive_root']), src, cell).resolve()
    row = read_status_file(directory / 'status')
    expected = dict(test=src, machine=cell['machine'], compiler=cell['compiler'],
                    profile=cell['profile'], kind='sources', status='compile_only')
    if not row or any(row.get(k) != v for k, v in expected.items()):
        raise ValueError('missing or mismatched archived source cell: ' + str(directory))
    if row.get('companion', '') != companion_sources(cell):
        raise ValueError('archived companion list differs: ' + str(directory))
    primary = Path(row['asm']).resolve()
    if primary.parent != directory / 'asm':
        raise ValueError('assembly outside archived cell: ' + str(primary))
    source = primary if index is None else primary.parent / (
        'companion.s' if len(cell['companions']) == 1 else 'companion-%d.s' % (index + 1))
    if not source.is_file() or source.stat().st_size == 0:
        raise ValueError('missing archived assembly: ' + str(source))
    shutil.copyfile(source, dest)
    with log.open('a') as f:
        f.write('archived_asm=%s sha256=%s\n' %
                (source, hashlib.sha256(dest.read_bytes()).hexdigest()))
    return 'pass'


def run_semantic_cell(idx, total, src, cell, outroot, bins, libgcc1, announce=True):
    if cell['compiler'] == 'asm':
        return run_assembly_cell(idx, total, src, cell, outroot, bins, announce)
    cdir = begin_cell_run(outroot, src, cell, 'semantic')
    adir = cdir / 'asm'
    rdir = cdir / 'run'
    adir.mkdir(parents=True, exist_ok=True)
    rdir.mkdir(parents=True, exist_ok=True)
    log_path = cdir / 'cell.log'
    log_path.write_text('')
    asm_path = adir / (safe_name(src) + '.s')
    if announce:
        print('[%06d/%06d] semantic %-3s %-18s %-5s %s' % (idx, total, cell['compiler'], cell['profile'], cell['machine'], src))
        sys.stdout.flush()
    t0 = time.time()
    companions = cell.get('companions', ())
    peer_asms = []
    compilers = {cell['compiler']} | {peer['compiler'] for _, peer in companions}
    abi_flags = ['-mlong-long-71bit'] if companions and cell['compiler'] == 'gcc' else []
    if cell.get('archive_root'):
        compile_status = archived_assembly(src, cell, asm_path, log_path)
    elif abi_flags:
        compile_status = compile_to_asm(cell, src, asm_path, log_path, bins,
                                        extra_options=abi_flags)
    else:
        compile_status = compile_to_asm(cell, src, asm_path, log_path, bins)
    for index, (source, peer) in enumerate(companions):
        if compile_status != 'pass':
            break
        peer_asm = adir / ('companion.s' if len(companions) == 1
                           else 'companion-%d.s' % (index + 1))
        with open(log_path, 'a') as log:
            log.write('companion=%s profile=%s\n' % (source, peer['profile']))
        peer_flags = ['-mlong-long-71bit'] if peer['compiler'] == 'gcc' else []
        if cell.get('archive_root'):
            compile_status = archived_assembly(src, cell, peer_asm, log_path, index)
        else:
            compile_status = compile_to_asm(peer, source, peer_asm,
                                            log_path, bins, extra_options=peer_flags)
        if compile_status == 'pass':
            if peer['compiler'] == 'kcc':
                normalize_kcc_asm_file(peer_asm, log_path)
            peer_asms.append(peer_asm)
    if compile_status != 'pass':
        status = compile_failure_status(compile_status, read_text(log_path))
        report = str(log_path)
    else:
        if cell['compiler'] == 'kcc' and not directives(ROOT / src).get('codegen-kcc-preprocess'):
            normalize_kcc_asm_file(asm_path, log_path)
        asm_text = read_text(asm_path)
        if not label_exists(asm_text, 'main'):
            # A semantic test requires a runnable entry point.  An
            # intentional compile-only source belongs in codegen instead.
            status = 'policy_fail'
            with open(log_path, 'a') as log:
                log.write('Semantic test has no main entry point; '
                          'check matrix classification or compiler output.\n')
            report = str(log_path)
        else:
            for peer_asm in peer_asms:
                asm_text += '\n' + read_text(peer_asm)
            upstream_startup = not label_exists(asm_text, '__test_exit')
            p10_timeout, cell_timeout = semantic_wall_budget(cell, src)
            run_name = execution_name(src)
            cmd = [str(bins['p10run']), '--machine', cell['machine'], '--mode', 'deposit', '--exec-mode', 'step',
                   '--step-limit', os.environ.get('P10_SWEEP_STEP_LIMIT', '100000000'),
                   '--timeout', p10_timeout,
                   '--workdir', str(rdir), '--name', run_name]
            emulator = cell.get('emulator', 'simh')
            if emulator != 'simh':
                cmd += ['--emulator', emulator]
            perf_profile = (emulator == 'simh' and
                            os.environ.get('P10_SWEEP_PROFILE', '0') == '1'
                            and cell['machine'] == 'pdp6')
            if perf_profile:
                cmd.append('--opcode-profile')
            # Even imported tests without an explicit status variable must
            # prove successful termination.  The upstream CRT implements
            # exit()/abort() and records main's return, never a fake stub.
            cmd += ['--expect', '__test_exit=0']
            if label_exists(asm_text, 'fail_id'):
                cmd += ['--expect', 'fail_id=0']
            if label_exists(asm_text, 'semantic_fail_id'):
                cmd += ['--expect', 'semantic_fail_id=0']
            for label in ('got', 'got1', 'got2', 'got3', 'got4', 'got5', 'semantic_sink'):
                # Optional observation must use the exported symbol map.
                # A private C static still participates in the program's
                # own assertions, but cannot be named by the simulator.
                if exported_label_exists(asm_text, label):
                    cmd += ['--examine', label]
            stub_exclude = set()
            if 'gcc' in compilers:
                # The assembly was compiled separately. Select libgcc using
                # its compiler architecture, not the emulator's machine.
                # Preserve source-specific architecture/ABI overrides in
                # the same order as compile_to_asm.
                link_options = ['-march=' + cell['arch']]
                if companions:
                    link_options.append('-mlong-long-71bit')
                link_options += [flag for flag in directives(ROOT / src).get(
                    'codegen-gcc-extra', []) if flag.startswith((
                        '-march=', '-mcpu=', '-mtune=', '-mlong-long-'))]
                for flag in link_options:
                    cmd += ['--gcc-extra', flag]
                # __main is owned by libgcc, not a testkit stub.
                stub_exclude.add('__main')
            startup = ('support/crt0-upstream-v1.s' if upstream_startup
                       else 'support/crt0.s')
            if (cell['compiler'] == 'gcc' and upstream_startup and
                    src == 'tests/semantic/upstream/generic/nestfunc-4.c'):
                # The original 1000-call chain needs about 2000 stack
                # words. Keep its depth; provision a bounded stack.
                startup = 'support/crt0-upstream-stack4096-v1.s'
            cmd += [str(ROOT / startup), str(asm_path)]
            cmd.extend(str(path) for path in peer_asms)
            # Keep termination independent of startup selection and do not
            # redefine exit/abort when a test supplies its own implementation.
            for symbol in ('exit', 'abort'):
                if not label_exists(asm_text, symbol):
                    cmd.append(str(ROOT / ('support/%s-v1.s' % symbol)))
            setup_error = None
            runtime_inputs = [asm_text]
            # Freestanding library implementations belong to KCC's target
            # runtime, not DAIMOS's OS-dependent libc. Select only fragments
            # referenced by the test; never manufacture passing stub bodies.
            if cell['compiler'] in ('kcc', 'gcc'):
                streams = (cell['compiler'] == 'gcc' and
                           src in GCC_CONSOLE_STREAM_SOURCES_V1)
                fragments, libc_symbols = select_freestanding(
                    asm_text, cell['machine'], cell['compiler'], streams=streams)
                stub_exclude.update(libc_symbols)
                console, backend = select_console(asm_text, cell['machine'],
                                                   cell['compiler'])
                if console:
                    # Compile only missing definitions with the same compiler
                    # as the installed formatter: va_list is compiler-private.
                    console_src = 'support/gcc/console-stdio-v61e.c'
                    defines = ['-DP10_CONSOLE_' + symbol.upper()
                               for symbol in console]
                    if cell['compiler'] == 'gcc':
                        cmd += ['--gcc-extra', '-Os', '--gcc-extra', '-std=c99']
                        for define in defines:
                            cmd += ['--gcc-extra', define]
                        cmd.append(str(ROOT / console_src))
                    else:
                        console_dir = adir / 'console'
                        console_dir.mkdir(exist_ok=True)
                        console_asm = console_dir / 'console-v1.s'
                        console_status = compile_to_asm(
                            cell, console_src, console_asm, log_path, bins,
                            extra_options=['-Pgnu99', '-m=gas'] + defines)
                        if console_status != 'pass':
                            setup_error = ('KCC console adapter compilation: ' +
                                           console_status)
                        else:
                            normalize_kcc_asm_file(console_asm, log_path)
                            cmd.append(str(console_asm))
                    cmd.append(str(ROOT / 'support/gcc' / backend))
                    stub_exclude.update(console)
                    with open(log_path, 'a') as log:
                        log.write('%s_test_console=%s:%s\n' %
                                  (cell['compiler'], backend, ','.join(console)))
                if streams:
                    stream_symbols = select_console_streams(
                        asm_text, cell['machine'], cell['compiler'])
                    stream_asm = adir / 'console-streams-v1.s'
                    stream_status = compile_to_asm(
                        cell, 'support/gcc/console-streams-v1.c', stream_asm,
                        log_path, bins, extra_options=['-Os', '-std=c99', '-fno-builtin'] +
                        ['-DP10_STREAM_' + symbol.upper() for symbol in stream_symbols])
                    if stream_status != 'pass':
                        setup_error = 'GCC stream adapter compilation: ' + stream_status
                    else:
                        cmd.append(str(stream_asm))
                        if not console and any(s in stream_symbols for s in
                                               ('fputc', 'fputs', 'fwrite', 'fprintf')):
                            stream_backend = ('console-ks10-v61e.s' if cell['machine'] == 'ks10'
                                              else 'console-cty-v61e.s')
                            cmd.append(str(ROOT / 'support/gcc' / stream_backend))
                    stub_exclude.update(stream_symbols)
                    with open(log_path, 'a') as log:
                        log.write('gcc_test_console_streams=%s\n' % ','.join(stream_symbols))
                if heap_startup_required(asm_text, fragments):
                    heap_startup = ('support/crt0-upstream-heap-v59x.s'
                                    if upstream_startup else 'support/crt0-heap-v59x.s')
                    cmd[cmd.index(str(ROOT / startup))] = str(ROOT / heap_startup)
                    cmd.append(str(ROOT / 'support/heap-environment-v59x.s'))
                for fragment in fragments:
                    path = (find_kcc_freestanding(fragment) if cell['compiler'] == 'kcc'
                            else find_gcc_freestanding(fragment))
                    if path is None:
                        setup_error = 'missing %s freestanding libc fragment: %s' % (
                            cell['compiler'], fragment)
                        break
                    cmd.append(str(path))
                    if cell['compiler'] == 'kcc':
                        runtime_inputs.append(read_text(path))
                with open(log_path, 'a') as log:
                    log.write('kcc_freestanding=%s\n' % ','.join(fragments))
            cmd += test_stubs(asm_text, rdir, exclude=stub_exclude)
            if 'kcc' in compilers:
                required = needed_kcc_runtime_symbols("\n".join(runtime_inputs))
                runtime_files = []
                if required:
                    runtime_files, runtime_error = kcc_runtime_fragments(
                        cell['machine'], required)
                    if runtime_error and setup_error is None:
                        setup_error = runtime_error
                    cmd += [str(path) for path in runtime_files]
                with open(log_path, 'a') as log:
                    log.write('kcc_runtime_required=%s\n' % (','.join(required) if required else 'none'))
                    log.write('kcc_runtime_files=%s\n' %
                              (','.join(str(path) for path in runtime_files) if runtime_files else 'none'))
            if setup_error:
                with open(log_path, 'a') as log:
                    log.write('SETUP_FAIL %s\n' % setup_error)
                status = 'setup_fail'
                report = str(log_path)
            else:
                report_path = rdir / (run_name + '.report.txt')
                runtime_env = compiler_stdlib_env(
                    outroot, PDP10_PREFIX, cell['compiler'])
                # Never let an ambient override contaminate SIMH evidence.
                runtime_env['P10RUN_EMULATOR'] = emulator
                with open(log_path, 'a') as log:
                    log.write('emulator=%s\n' % emulator)
                    log.write('p10_timeout=%s\ncell_timeout=%s\n' %
                              (p10_timeout, cell_timeout))
                    log.write('runtime_library_policy=%s\n' %
                              COMPILER_STDLIB_POLICY)
                    log.write('runtime_library_archive=%s\n' %
                              compiler_stdlib_archive(
                                  PDP10_PREFIX, cell['compiler']))
                    log.write('runtime_library_sha256=%s\n' %
                              compiler_stdlib_sha256(
                                  PDP10_PREFIX, cell['compiler']))
                rc = run_cmd(cmd, ROOT, log_path, timeout=cell_timeout,
                             done_report_path=report_path if emulator == 'simh' else None,
                             env=runtime_env)
                report = str(report_path if report_path.is_file() else log_path)
                step_exhausted = (rc != 0 and report_path.is_file() and
                                  (p10run_step_limit_exhausted(report_path)
                                   or p10run_simulator_wall_timeout(report_path)))
                status = p10run_failure_status(
                    rc, read_text(log_path), step_exhausted)
                if status == 'pass' and perf_profile:
                    # Profiling is post-correctness; reject missing/incomplete
                    # counters instead of silently reporting zero instructions.
                    simh_output = rdir / (run_name + '.out')
                    metrics = rdir / 'opcode-profile-v1.json'
                    profile_cmd = [sys.executable, str(ROOT / 'tools/report-pdp6-opcodes-v1.py'),
                                   str(simh_output), '--json', str(metrics)]
                    weight_file = os.environ.get('P10_PDP6_COST_WEIGHTS')
                    if weight_file:
                        profile_cmd.extend(['--weights', weight_file])
                    profile_rc = run_cmd(profile_cmd, ROOT, log_path, timeout=CELL_TIMEOUT)
                    if profile_rc != 0 or not metrics.is_file():
                        status = 'setup_fail'
                        report = str(log_path)
    elapsed = '%.2f' % (time.time() - t0)
    line = [src, cell['machine'], cell['compiler'], cell['profile'], 'semantic', status, elapsed, str(asm_path), report]
    if companions:
        write_status_file(outroot, line, companion_sources(cell))
    else:
        write_cell_result(outroot, line)
    return status


def run_negative_cell(idx, total, src, cell, outroot, bins, announce=True):
    """Expected compilation rejection; crashes, signals and timeouts never pass."""
    cdir = begin_cell_run(outroot, src, cell, 'negative')
    adir = cdir / 'asm'
    adir.mkdir(parents=True, exist_ok=True)
    log_path = cdir / 'cell.log'
    log_path.write_text('')
    asm_path = adir / (safe_name(src) + '.s')
    if announce:
        print('[%06d/%06d] negative %-3s %-18s %-5s %s' %
              (idx, total, cell['compiler'], cell['profile'], cell['machine'], src), flush=True)
    start = time.time()
    result = compile_to_asm(cell, src, asm_path, log_path, bins)
    diagnostics = read_text(log_path)
    if result == 'timeout':
        status = 'timeout'
    elif result == 'setup_fail' or 'EXEC_ERROR ' in diagnostics:
        status = 'setup_fail'
    elif result == 'signal' or ICE_RE.search(diagnostics):
        status = 'compiler_ice'
    elif result in ('pass', 'no_output'):
        status = 'unexpected_compile_success'
    elif result == 'fail':
        if cell['compiler'] == 'kcc':
            # A failed KCC process alone does not prove a diagnosed source
            # rejection. An I/O failure or fatal setup diagnostic must not
            # become a green negative-test cell merely because it printed
            # more than one log line.
            status = ('pass' if check_kcc_rejection(1, diagnostics) is None
                      else 'policy_fail')
        else:
            # GCC 3.2 diagnostics need not say `error:`. Require a real
            # source-location diagnostic, however; otherwise a failed driver
            # invocation could turn a negative test green.
            status = ('pass' if check_gcc_rejection(1, diagnostics) is None
                      else 'policy_fail')
    else:
        status = 'compile_fail'
    line = [src, cell['machine'], cell['compiler'], cell['profile'], 'negative',
            status, '%.2f' % (time.time() - start), str(asm_path), str(log_path)]
    write_cell_result(outroot, line)
    return status


def run_diagnostic_cell(idx, total, src, cell, outroot, bins,
                        announce=True):
    """Exercise source-located diagnostics under their original options.

    Unlike generic negative cells, a nonzero compiler exit is insufficient:
    the exact declared source location, warning/error class, regexp and
    original options must be tested.  KCC has separate equivalent wording.
    """
    cdir = begin_cell_run(outroot, src, cell, 'diagnostic')
    adir = cdir / 'asm'
    adir.mkdir(parents=True, exist_ok=True)
    log_path = cdir / 'cell.log'
    log_path.write_text('')
    asm_path = adir / (safe_name(src) + '.s')
    if announce:
        print('[%06d/%06d] diagnostic %-3s %-18s %-5s %s' %
              (idx, total, cell['compiler'], cell['profile'],
               cell['machine'], src), flush=True)
    start = time.time()
    try:
        oracles = group_oracles(read_oracles(), src, cell['compiler'])
    except ValueError as error:
        with log_path.open('a') as log:
            log.write('SETUP_FAIL %s\n' % error)
        status = 'setup_fail'
        report = str(log_path)
    else:
        options = shlex.split(oracles[0]['options'])
        result = compile_to_asm(cell, src, asm_path, log_path, bins,
                                extra_options=options)
        status, errors = check_diagnostics(cell['compiler'],
                                           oracles[0]['outcome'], oracles,
                                           result, read_text(log_path))
        report = str(log_path)
        if errors:
            path = cdir / 'diagnostic-policy.report.txt'
            with path.open('w') as output:
                output.write('test=%s\ncompiler=%s\nprofile=%s\n' %
                             (src, cell['compiler'], cell['profile']))
                for error in errors:
                    output.write('failure=%s\n' % error)
            report = str(path)
    write_cell_result(outroot, [src, cell['machine'], cell['compiler'],
                                cell['profile'], 'diagnostic', status,
                                '%.2f' % (time.time() - start),
                                str(asm_path), report])
    return status


def run_codegen_cell(idx, total, src, cell, outroot, bins, announce=True):
    cdir = begin_cell_run(outroot, src, cell, 'codegen')
    adir = cdir / 'asm'
    adir.mkdir(parents=True, exist_ok=True)
    log_path = cdir / 'cell.log'
    log_path.write_text('')
    asm_path = adir / (safe_name(src) + '.s')
    if announce:
        print('[%06d/%06d] codegen  %-3s %-18s %-5s %s' % (idx, total, cell['compiler'], cell['profile'], cell['machine'], src))
        sys.stdout.flush()
    t0 = time.time()
    special = directives(ROOT / src).get('codegen-kcc-special', [])
    if special:
        if cell['compiler'] != 'kcc' or len(special) != 1:
            errors = ['invalid special KCC test profile/directive']
        else:
            from kcc_special_checks import run as run_special_kcc
            errors = run_special_kcc(special[0], cdir, bins['kcc'])
        status = 'policy_fail' if errors else 'pass'
        if errors:
            log_path.write_text('\n'.join(errors) + '\n')
        elapsed = '%.2f' % (time.time() - t0)
        write_cell_result(outroot, [src, cell['machine'], cell['compiler'],
                                    cell['profile'], 'codegen', status,
                                    elapsed, '', str(log_path)])
        return status
    compile_status = compile_to_asm(cell, src, asm_path, log_path, bins)
    source_directives = directives(ROOT / src)
    expects_rejection = bool(
        source_directives.get('codegen-expect-compile-fail') or
        (cell['compiler'] == 'kcc' and
         source_directives.get('codegen-kcc-expect-compile-fail')))
    if expects_rejection:
        diagnostics = read_text(log_path)
        errors = []
        if compile_status != 'fail':
            errors.append('source was not rejected (status=' + compile_status + ')')
        diagnostic_prefix = 'codegen-' + cell['compiler'] + '-diagnostic-'
        for pattern in source_directives.get(diagnostic_prefix + 'require-regex', []):
            try:
                if not re.search(pattern, diagnostics):
                    errors.append('missing diagnostic: ' + pattern)
            except re.error as error:
                errors.append('invalid diagnostic regex: ' + str(error))
        internal_error_patterns = ([r'\[Internal error\]']
                                   if cell['compiler'] == 'kcc' else [])
        for pattern in (internal_error_patterns +
                        source_directives.get(diagnostic_prefix + 'forbid-regex', [])):
            try:
                if re.search(pattern, diagnostics):
                    errors.append('forbidden diagnostic: ' + pattern)
            except re.error as error:
                errors.append('invalid diagnostic regex: ' + str(error))
        report = str(log_path)
        if compile_status in ('timeout', 'setup_fail', 'signal'):
            status = compile_failure_status(compile_status)
        elif ICE_RE.search(diagnostics):
            status = 'compiler_ice'
        else:
            status = 'policy_fail' if errors else 'pass'
        if errors:
            with open(log_path, 'a') as f:
                f.write('\nnegative compile policy failures: ' + ' | '.join(errors) + '\n')
    elif compile_status != 'pass':
        status = compile_failure_status(compile_status, read_text(log_path))
        report = str(log_path)
    else:
        status = codegen_macro_probe(cell, source_directives, cdir,
                                     bins, log_path)
        if status != 'pass':
            write_cell_result(outroot, [src, cell['machine'],
                                        cell['compiler'], cell['profile'],
                                        'codegen', status,
                                        '%.2f' % (time.time() - t0),
                                        str(asm_path), str(log_path)])
            return status
        if cell['compiler'] == 'kcc' and not source_directives.get('codegen-kcc-preprocess'):
            normalize_kcc_asm_file(asm_path, log_path)
        asm_text = read_text(asm_path)
        mnems = asm_mnemonics(asm_text)
        forbidden, required, forbid_regex, require_regex = policy_for(
            ROOT / src, cell['arch'], cell['compiler'], cell['optname'])
        bad = sorted(mnems & forbidden)
        miss = sorted(required - mnems)
        bad_regex, miss_regex, invalid_regex = regex_policy_failures(
            asm_text, forbid_regex, require_regex)
        structured_failures = form_failures(
            asm_text, source_directives.get('codegen-forbid-form', []))
        structured_failures.extend(required_symbol_failures(
            asm_text, source_directives.get('codegen-require-symbol', [])))
        if cell['compiler'] == 'kcc':
            check_names = (source_directives.get('codegen-kcc-check', []) +
                           source_directives.get('codegen-kcc-' + cell['optname'] + '-check', []))
            if check_names:
                from kcc_assembly_checks import failures
                for check_name in check_names:
                    structured_failures.extend(failures(check_name, asm_text,
                                                        machine=cell['machine'],
                                                        optname=cell['optname']))
            diagnostic_patterns = directives(ROOT / src).get(
                'codegen-kcc-diagnostic-forbid-regex', [])
            for pattern in diagnostic_patterns:
                try:
                    if re.search(pattern, read_text(log_path)):
                        structured_failures.append('forbidden compiler diagnostic: ' + pattern)
                except re.error as error:
                    structured_failures.append('invalid diagnostic regex: ' + str(error))
            diagnostic_required = directives(ROOT / src).get(
                'codegen-kcc-diagnostic-require-regex', [])
            for pattern in diagnostic_required:
                try:
                    if not re.search(pattern, read_text(log_path)):
                        structured_failures.append('missing compiler diagnostic: ' + pattern)
                except re.error as error:
                    structured_failures.append('invalid diagnostic regex: ' + str(error))
            diagnostic_counts = directives(ROOT / src).get(
                'codegen-kcc-diagnostic-count-regex', [])
            for item in diagnostic_counts:
                try:
                    expected_text, pattern = item.split(':', 1)
                    expected = int(expected_text)
                    actual = len(re.findall(pattern, read_text(log_path)))
                    if actual != expected:
                        structured_failures.append(
                            'diagnostic count %d (expected %d): %s' %
                            (actual, expected, pattern))
                except (ValueError, re.error) as error:
                    structured_failures.append('invalid diagnostic count policy: ' + str(error))
        if bad or miss or bad_regex or miss_regex or invalid_regex or structured_failures:
            status = 'policy_fail'
            rpt = cdir / 'policy.report.txt'
            with open(rpt, 'w') as f:
                f.write('test=%s\ncompiler=%s\nprofile=%s\nmachine=%s\narch=%s\nasm=%s\n' %
                        (src, cell['compiler'], cell['profile'], cell['machine'], cell['arch'], asm_path))
                if bad:
                    f.write('forbidden_mnemonics=%s\n' % ','.join(bad))
                if miss:
                    f.write('missing_required_mnemonics=%s\n' % ','.join(miss))
                if bad_regex:
                    f.write('forbidden_regex_matches=%s\n' %
                            ' | '.join(bad_regex))
                if miss_regex:
                    f.write('missing_required_regex=%s\n' %
                            ' | '.join(miss_regex))
                if invalid_regex:
                    f.write('invalid_regex=%s\n' %
                            ' | '.join(invalid_regex))
                if structured_failures:
                    f.write('structured_check_failures=%s\n' %
                            ' | '.join(structured_failures))
            report = str(rpt)
        else:
            status = 'pass'
            report = str(log_path)
    elapsed = '%.2f' % (time.time() - t0)
    line = [src, cell['machine'], cell['compiler'], cell['profile'], 'codegen', status, elapsed, str(asm_path), report]
    write_cell_result(outroot, line)
    return status



def run_source_cell(idx, total, src, cell, outroot, bins, announce=True):
    """Produce source artifacts without invoking assembly or runtime helpers."""
    cdir = begin_cell_run(outroot, src, cell, 'sources')
    adir = cdir / 'asm'
    adir.mkdir()
    log_path = cdir / 'cell.log'
    log_path.write_text('Source generation only; no runtime or codegen oracle run.\n')
    asm_path = adir / (safe_name(src) + '.s')
    if announce:
        print('[%06d/%06d] sources %-3s %-18s %-5s %s' %
              (idx, total, cell['compiler'], cell['profile'], cell['machine'], src),
              flush=True)
    start = time.time()
    companions = cell.get('companions', ())
    if cell['compiler'] == 'asm':
        shutil.copyfile(ROOT / src, asm_path)
        result = 'pass'
    else:
        flags = ['-mlong-long-71bit'] if companions and cell['compiler'] == 'gcc' else []
        result = compile_to_asm(cell, src, asm_path, log_path, bins,
                                extra_options=flags)
    for index, (source, peer) in enumerate(companions):
        if result != 'pass':
            break
        peer_path = adir / ('companion.s' if len(companions) == 1
                            else 'companion-%d.s' % (index + 1))
        flags = ['-mlong-long-71bit'] if peer['compiler'] == 'gcc' else []
        result = compile_to_asm(peer, source, peer_path, log_path, bins,
                                extra_options=flags)
    status = ('compile_only' if result == 'pass' else
              compile_failure_status(result, read_text(log_path)))
    write_status_file(outroot, [src, cell['machine'], cell['compiler'],
                                cell['profile'], 'sources', status,
                                '%.2f' % (time.time() - start),
                                str(asm_path), str(log_path)],
                      companion=companion_sources(cell))
    return status


def run_cell_worker(task, announce=False):
    idx, total, kind, src, cell, outroot, bins, libgcc1 = task
    try:
        if kind == 'sources':
            status = run_source_cell(idx, total, src, cell, outroot, bins,
                                     announce=announce)
        elif kind == 'semantic':
            status = run_semantic_cell(idx, total, src, cell, outroot, bins,
                                       libgcc1, announce=announce)
        elif kind == 'negative':
            status = run_negative_cell(idx, total, src, cell, outroot, bins,
                                       announce=announce)
        elif kind == 'diagnostic':
            status = run_diagnostic_cell(idx, total, src, cell, outroot,
                                         bins, announce=announce)
        else:
            status = run_codegen_cell(idx, total, src, cell, outroot, bins,
                                      announce=announce)
        return (idx, kind, src, cell.get('compiler', ''), cell.get('profile', ''),
                cell.get('machine', ''), status, None)
    except KeyboardInterrupt:
        raise
    except BaseException as e:
        detail = repr(e)
        try:
            # The parent must never see a failed worker with a stale
            # `running` or missing checkpoint. Otherwise the final summary
            # could report success while stdout reported a setup failure.
            path = cell_dir(outroot, src, cell)
            path.mkdir(parents=True, exist_ok=True)
            log_path = path / 'cell.log'
            with log_path.open('a', encoding='utf-8') as log:
                log.write('WORKER_EXCEPTION ' + detail + '\n')
            write_cell_result(outroot, [src, cell['machine'],
                                       cell['compiler'], cell['profile'],
                                       kind, 'setup_fail', '0.00', '',
                                       str(log_path)])
        except BaseException as save_error:
            detail += '; checkpoint write failed: ' + repr(save_error)
        return (idx, kind, src, cell.get('compiler', ''), cell.get('profile', ''),
                cell.get('machine', ''), 'setup_fail', detail)


def run_cells_parallel(semantic_run, codegen_run, outroot, bins, libgcc1, jobs,
                       overall=None, backend=None):
    tasks = []
    total = len(semantic_run) + len(codegen_run)
    idx = 0
    for src, cell in semantic_run:
        idx += 1
        tasks.append((idx, total, 'semantic', src, cell, outroot, bins, libgcc1))
    for src, cell in codegen_run:
        idx += 1
        tasks.append((idx, total, cell['kind'], src, cell, outroot, bins, libgcc1))

    label = 'Execution' + (' ' + backend if backend else '')
    if jobs < 1:
        jobs = 1
    if jobs == 1:
        passed = 0
        compile_only = 0
        failed = 0
        bar = SweepProgress(label, total, overall=overall)
        bar.update(0, force=True)
        for task in tasks:
            bar.clear()
            idx, total, kind, src, cell, _outroot, _bins, _libgcc1 = task
            _idx, _kind, _src, _comp, _profile, _machine, status, error = (
                run_cell_worker(task, announce=True))
            if error:
                print('[%06d/%06d] %s setup_fail %s: %s' %
                      (idx, total, kind, src, error), flush=True)
            if status == 'pass':
                passed += 1
            elif status == 'compile_only':
                compile_only += 1
            else:
                failed += 1
            bar.update(idx, "pass=%d compile_only=%d fail=%d" %
                       (passed, compile_only, failed))
        bar.update(total, final=True)
        return total, passed, compile_only, failed

    passed = 0
    compile_only = 0
    failed = 0
    completed = 0
    print('parallel jobs:     %d' % jobs, flush=True)
    bar = SweepProgress(label, total, overall=overall)
    bar.update(0, force=True)
    if not total:
        bar.update(0, 'no new cells to run', final=True)
        return total, passed, compile_only, failed
    pool = multiprocessing.Pool(processes=jobs)
    try:
        results = pool.imap_unordered(run_cell_worker, tasks)
        while completed < total:
            try:
                result = results.next(timeout=2.0)
            except multiprocessing.TimeoutError:
                bar.update(completed, 'pass=%d compile_only=%d fail=%d' %
                           (passed, compile_only, failed))
                continue
            idx, kind, src, compiler, profile, machine, status, error = result
            completed += 1
            if status == 'pass':
                passed += 1
            elif status == 'compile_only':
                compile_only += 1
            else:
                failed += 1
            if error or status not in PASS_STATUSES:
                bar.clear()
                print('[%06d/%06d] %-8s %-3s %-18s %-5s %s %s%s' %
                      (idx, total, kind, compiler, profile, machine, status,
                       src, (' ' + error) if error else ''), flush=True)
            bar.update(completed, 'pass=%d compile_only=%d fail=%d' %
                       (passed, compile_only, failed),
                       final=(completed == total))
    except BaseException:
        bar.update(completed, 'interrupted', final=True)
        pool.terminate()
        pool.join()
        raise
    else:
        pool.close()
        pool.join()
    return total, passed, compile_only, failed

def selected_counts_by_compiler(semantic_cells, codegen_cells):
    counts = {}
    for _src, cell in semantic_cells + codegen_cells:
        comp = cell.get('compiler', 'unknown')
        counts[comp] = counts.get(comp, 0) + 1
    return counts

def status_counts(rows):
    out = {}
    for row in rows:
        st = row.get('status', 'not_run') or 'not_run'
        out[st] = out.get(st, 0) + 1
    return out


def failure_count_from_counts(counts):
    # Any selected cell without a known passing checkpoint is a failure,
    # including running, not_run, or a future/invalid status value.
    return sum(v for k, v in counts.items() if k not in PASS_STATUSES)


def exit_failure_count(counts, policy, missing_sources=(), ignored_status=None):
    """Exit code policy, independent from honest raw failure accounting.

    In ICE-only mode syntax errors, link failures, assertion failures and
    guest timeouts remain in failures.tsv and in summary fail=.  They do
    not block the compiler ICE integration sweep.  Unknown/incomplete
    statuses and source registration mistakes are harness defects and
    must always block.  This is not an assertion expectation override.
    """
    if policy == 'strict':
        bad = failure_count_from_counts(counts)
    elif policy == 'ice-only':
        observed = set(['compile_fail', 'link_fail', 'run_fail', 'timeout',
                        'unexpected_compile_success'])
        allowed = PASS_STATUSES | observed
        bad = sum(v for k, v in counts.items()
                  if k in HARNESS_FATAL_STATUSES or k not in allowed)
    else:
        raise ValueError('unknown exit policy: ' + str(policy))
    return bad + len(missing_sources) + sum((ignored_status or {}).values())


def write_summary(path, outroot, args, semantic_test_count, codegen_test_count, negative_test_count, diagnostic_test_count, scheduled_total,
                  selected_by_compiler, account, skipped, ran, new_pass, new_compile_only, new_fail, final_counts,
                  missing_sources, ignored_status):
    final_fail = failure_count_from_counts(final_counts)
    exit_fail = exit_failure_count(final_counts, args.exit_policy,
                                   missing_sources, ignored_status)
    with open(path, 'w', encoding='utf-8') as f:
        f.write('output=%s\n' % outroot)
        f.write('compiler_filter=%s\n' % args.compiler)
        f.write('family_filter=%s\n' % args.family)
        f.write('cpu_filter=%s\n' % args.cpu)
        f.write('emulator=%s\n' % getattr(args, 'emulator', 'simh'))
        f.write('opt_filter=%s\n' % args.opt)
        f.write('kind_filter=%s\n' % args.kind)
        f.write('source_filter=%s\n' % (args.source or 'all'))
        f.write('source_file=%s\n' % (args.source_file or 'none'))
        f.write('cell_file=%s\n' % (args.cell_file or 'none'))
        f.write('exit_policy=%s\n' % args.exit_policy)
        f.write('rtl_too_long_skipped=%d\n' % getattr(args, 'rtl_too_long_skipped', 0))
        f.write('checkpoint_model=per-cell status\n')
        f.write('matrix=COMPILER_MATRIX.tsv\n')
        f.write('semantic_tests=%d\n' % semantic_test_count)
        f.write('codegen_tests=%d\n' % codegen_test_count)
        f.write('negative_tests=%d\n' % negative_test_count)
        f.write('diagnostic_tests=%d\n' % diagnostic_test_count)
        f.write('selected_cells=%d\n' % scheduled_total)
        for comp in sorted(selected_by_compiler):
            f.write('selected_%s=%d\n' % (comp, selected_by_compiler[comp]))
        f.write('old_green=%d\n' % account['old_green'])
        f.write('old_fail=%d\n' % account['old_fail'])
        f.write('old_other=%d\n' % account['old_other'])
        f.write('old_skipped=%d\n' % account['old_skipped'])
        f.write('new_missing=%d\n' % account['new_missing'])
        f.write('planned_to_run=%d\n' % account['to_run'])
        f.write('skipped_existing=%d\n' % skipped)
        f.write('ran_this_invocation=%d\n' % ran)
        f.write('new_pass=%d\n' % new_pass)
        f.write('new_compile_only=%d\n' % new_compile_only)
        f.write('new_fail=%d\n' % new_fail)
        for st in sorted(final_counts):
            f.write('%s=%d\n' % (st, final_counts[st]))
        f.write('fail=%d\n' % final_fail)
        f.write('exit_fail=%d\n' % exit_fail)
        f.write('failures=%s\n' % (outroot / 'failures.tsv'))
        f.write('missing_source_rows=%d\n' % len(missing_sources))
        if missing_sources:
            f.write('missing_sources=%s\n' % ','.join(missing_sources))
        if ignored_status:
            f.write('ignored_nonactive_statuses=%s\n' % ','.join('%s:%d' % (k, ignored_status[k]) for k in sorted(ignored_status)))


def print_selection(args, outroot, semantic_test_count, codegen_test_count, negative_test_count, diagnostic_test_count, profiles,
                    scheduled_total, selected_by_compiler, account, old_status_counts, missing_sources, ignored_status):
    print('output:         %s' % outroot)
    print('compiler:       %s' % args.compiler)
    print('family:         %s' % args.family)
    print('cpu:            %s' % args.cpu)
    print('emulator:       %s' % args.emulator)
    print('opt:            %s' % args.opt)
    print('kind:           %s' % args.kind)
    print('semantic tests: %d' % semantic_test_count)
    print('codegen tests:  %d' % codegen_test_count)
    print('negative tests: %d' % negative_test_count)
    print('diagnostic tests: %d' % diagnostic_test_count)
    print('profiles:       %d' % len(profiles))
    print('test cells:     %d' % scheduled_total)
    if selected_by_compiler:
        print('by compiler:    %s' % ' '.join('%s=%d' % (k, selected_by_compiler[k]) for k in sorted(selected_by_compiler)))
    print('old green:      %d' % account['old_green'])
    print('old failures:   %d' % account['old_fail'])
    print('old other:      %d' % account['old_other'])
    print('old skipped:    %d' % account['old_skipped'])
    print('new missing:    %d' % account['new_missing'])
    print('to run now:     %d' % account['to_run'])
    if old_status_counts:
        print('old status:     %s' % ' '.join('%s=%d' % (k, old_status_counts[k]) for k in sorted(old_status_counts)))
    if missing_sources:
        print('missing sources:%d' % len(missing_sources))
    if ignored_status:
        print('ignored status: %s' % ' '.join('%s=%d' % (k, ignored_status[k]) for k in sorted(ignored_status)))














def rtl_budget_excluded(cell, backend, include=False):
    """Budget exclusions affect semantic RTL execution only."""
    return (not include and backend in RTL_BACKENDS and
            cell.get('matrix_status') == 'rtl_too_long')


def select_matrix_cells(args):
    """Select exactly the cells used by both planning and execution."""
    compiler_filter = args.compiler
    family_filter = parse_csv_set(args.family, 'family', FILTER_CHOICES['family'])
    cpu_filter = parse_csv_set(args.cpu, 'cpu', FILTER_CHOICES['cpu'])
    opt_filter = parse_csv_set(args.opt, 'opt', FILTER_CHOICES['opt'])
    validate_filter_combo(family_filter, cpu_filter)

    rows = split_rows()
    requested_cells = None
    if args.source is not None:
        rows = [row for row in rows if row.get('test') == args.source]
        if len(rows) != 1:
            die('source not uniquely registered in compiler matrix: ' +
                args.source)
    elif args.source_file is not None:
        try:
            names = set(read_source_list(
                args.source_file, set(row['test'] for row in rows)))
        except ValueError as error:
            die(str(error))
        rows = [row for row in rows if row['test'] in names]
        if len(rows) != len(names):
            die('source selection lost a matrix row')
    elif args.cell_file is not None:
        try:
            requested_cells = read_failure_cell_list(args.cell_file)
        except ValueError as error:
            die(str(error))
        names = set(k[0] for k in requested_cells)
        rows = [row for row in rows if row.get('test') in names]
        if len(rows) != len(names):
            die('cell selection contains sources not uniquely registered '
                'in COMPILER_MATRIX.tsv: %s' %
                ','.join(sorted(names - set(r['test'] for r in rows))))
    profiles_all = all_profiles()
    profiles = [p for p in profiles_all if profile_selected(p, compiler_filter, family_filter, cpu_filter, opt_filter)]
    kind_filter = None if args.kind == 'all' else args.kind
    semantic_cells, codegen_cells, missing_sources, ignored_status = build_cells(rows, profiles, kind_filter)
    if requested_cells is not None:
        found = set(cell_key(src, cell) for src, cell in
                    semantic_cells + codegen_cells)
        unregistered = requested_cells - found
        if unregistered:
            die('cell selection has %d missing/inactive matrix cells; '
                'first: %s' % (len(unregistered), sorted(unregistered)[0]))
        semantic_cells = [(src, cell) for src, cell in semantic_cells
                          if cell_key(src, cell) in requested_cells]
        codegen_cells = [(src, cell) for src, cell in codegen_cells
                         if cell_key(src, cell) in requested_cells]
    before = len(semantic_cells)
    semantic_cells = [(src, cell) for src, cell in semantic_cells
                      if not rtl_budget_excluded(cell, args.emulator,
                                                 args.include_rtl_too_long)]
    args.rtl_too_long_skipped = before - len(semantic_cells)
    return rows, profiles, semantic_cells, codegen_cells, missing_sources, ignored_status


def run_all_emulators(args, matrix):
    """Run each backend in its own restart domain; compile-only cells once."""
    if args.cell_file is not None:
        die('--cell-file requires a specific emulator for exact replay')
    cpu_filter = parse_csv_set(args.cpu, 'cpu', FILTER_CHOICES['cpu'])
    family_filter = parse_csv_set(args.family, 'family', FILTER_CHOICES['family'])
    validate_filter_combo(family_filter, cpu_filter)
    cpus = cpu_filter or set(MACHINES)
    selections = []
    for backend, supported in matrix.items():
        selected = cpus & supported
        if not selected or (backend != 'simh' and
                            args.kind not in ('all', 'semantic')):
            continue
        if family_filter == {'pdp10'} and selected == {'pdp6'}:
            continue
        selections.append((backend, selected))
    print('Counting selected cells across all emulator backends...',
          file=sys.stderr, flush=True)
    (rows, profiles, semantic, nonsemantic, missing, ignored) = select_matrix_cells(args)
    if missing or ignored:
        die('invalid matrix selection: %d missing source rows, %d '
            'ignored source/profile statuses' %
            (len(missing), sum(ignored.values())))
    semantic_by_cpu = {}
    long_by_cpu = {}
    for _, cell in semantic:
        cpu = cell['machine']
        semantic_by_cpu[cpu] = semantic_by_cpu.get(cpu, 0) + 1
        if cell.get('matrix_status') == 'rtl_too_long':
            long_by_cpu[cpu] = long_by_cpu.get(cpu, 0) + 1
    counts = {
        backend: (sum(semantic_by_cpu.get(cpu, 0) for cpu in selected) +
                  (len(nonsemantic) if backend == 'simh' else 0) -
                  (sum(long_by_cpu.get(cpu, 0) for cpu in selected)
                   if backend in RTL_BACKENDS and not args.include_rtl_too_long else 0))
        for backend, selected in selections
    }
    # Keep only integer counts; do not retain the full parent matrix
    # while the child runs its own selection and worker pool.
    del rows, profiles, semantic, nonsemantic
    total = sum(counts.values())
    print('Overall selected cells: %d across %d backends' %
          (total, len(selections)), flush=True)
    for backend, _ in selections:
        print('  %-12s %d' % (backend, counts[backend]), flush=True)
    result = 0
    processed = 0
    overall_bar = SweepProgress('Overall processed', total)
    for index, (backend, selected) in enumerate(selections, 1):
        cmd = [sys.executable, str(Path(__file__).resolve()),
               '--emulator', backend, '--cpu', ','.join(sorted(selected)),
               '--out-dir', args.out_dir, '--compiler', args.compiler,
               '--family', args.family, '--opt', args.opt, '--kind', args.kind,
               '--exit-policy', args.exit_policy, '--jobs', str(args.jobs)]
        for flag, value in (('--source', args.source),
                            ('--source-file', args.source_file)):
            if value is not None:
                cmd += [flag, value]
        for flag, enabled in (('--list-only', args.list_only),
                              ('--reset', args.reset),
                              ('--skip-failures', args.skip_failures),
                              ('--include-rtl-too-long', args.include_rtl_too_long)):
            if enabled:
                cmd.append(flag)
        cmd += ['--overall-v1', str(total), str(processed),
                str(counts[backend])]
        print('=== emulator %d/%d: %s (%s), %d selected cells ===' %
              (index, len(selections), backend, ','.join(sorted(selected)),
               counts[backend]), flush=True)
        rc = subprocess.run(cmd).returncode
        if rc:
            result = max(result, rc if rc > 0 else 2)
        if not (args.list_only or args.reset):
            # Only normal completion (including test failures) credits
            # this backend. Setup errors and aborted stages do not.
            if rc in (0, 1):
                processed += counts[backend]
            else:
                print('Backend incomplete: %s; not credited to overall total' %
                      backend, file=sys.stderr, flush=True)
    if not (args.list_only or args.reset):
        overall_bar.update(processed, 'selected cells; exit=%d' % result,
                           final=True)
    return result


def main():
    args = parse_args(sys.argv[1:])
    if args.archive_sources:
        if args.kind != 'semantic' or args.emulator != 'simh':
            die('--archive-sources requires --kind semantic --emulator simh')
        if getattr(args, 'sources_only', False):
            die('--archive-sources cannot generate source-only cells')
        archive = Path(args.archive_sources).expanduser().resolve()
        output = Path(args.out_dir).expanduser().resolve()
        if not (archive / 'cells').is_dir():
            die('missing source-only archive cells')
        if output == archive or archive in output.parents or output in archive.parents:
            die('archive and runtime evidence must be separate directories')
        manifest = archive / 'completed-state.tsv'
        if not manifest.is_file():
            die('archive replay requires completed-state.tsv')
        origin = str(archive) + '\n' + hashlib.sha256(manifest.read_bytes()).hexdigest() + '\n'
        marker = output / 'source-archive-origin.txt'
        if output.exists() and any(output.iterdir()):
            if not marker.is_file() or marker.read_text() != origin:
                die('runtime evidence belongs to a different or unidentified archive')
        elif not args.list_only:
            output.mkdir(parents=True, exist_ok=True)
            marker.write_text(origin)
    if args.sources_only:
        if args.emulator != 'all':
            die('--sources-only cannot be combined with --emulator')
        if args.cell_file:
            die('--sources-only does not accept runtime --cell-file checkpoints; '
                'use --source or --source-file')
        args.emulator = 'none'
    print("Initializing PDP-10 sweep: jobs=%d, emulator=%s" %
          (args.jobs, args.emulator), file=sys.stderr, flush=True)
    matrix = emulator_matrix()
    if args.emulator == 'all':
        return run_all_emulators(args, matrix)
    outroot = Path(args.out_dir).expanduser()
    if not args.sources_only and args.emulator != 'simh':
        supported = matrix[args.emulator]
        requested = parse_csv_set(args.cpu, 'cpu', FILTER_CHOICES['cpu'])
        if requested is None:
            args.cpu = ','.join(sorted(supported))
        elif not requested <= supported:
            die(args.emulator + ' requires CPU(s): ' + ','.join(sorted(supported)))
        if args.kind not in ('all', 'semantic'):
            die('alternative emulators support semantic execution tests only')
        args.kind = 'semantic'
        outroot = outroot.with_name(outroot.name + '-' + args.emulator + '-v1')
    if args.sources_only:
        outroot = outroot.with_name(outroot.name + '-sources-v1').resolve()
    compiler_filter = args.compiler
    print("Reading compiler matrix and selecting cells...",
          file=sys.stderr, flush=True)
    (rows, profiles, semantic_cells, codegen_cells,
     missing_sources, ignored_status) = select_matrix_cells(args)
    if args.archive_sources:
        for src, cell in semantic_cells:
            if cell['compiler'] == 'asm':
                die('archive execution currently requires C compiler cells')
            cell['archive_root'] = str(archive)
    if args.sources_only:
        # Deliberately invalid inputs have no assembly to compare. Keep their
        # rejection/diagnostic oracles in the ordinary test suites, including
        # rejection contracts declared inside otherwise codegen-group sources.
        candidates = semantic_cells + codegen_cells
        semantic_cells = []
        codegen_cells = []
        rejection_sources = {}
        for src, cell in candidates:
            if cell['kind'] in ('negative', 'diagnostic'):
                continue
            if cell['kind'] == 'codegen':
                if src not in rejection_sources:
                    declared = directives(ROOT / src)
                    rejection_sources[src] = any(
                        key.startswith('codegen-') and key.endswith('expect-compile-fail')
                        and value for key, value in declared.items())
                if rejection_sources[src]:
                    continue
            cell['kind'] = 'sources'
            codegen_cells.append((src, cell))
        print('sources-only: excluded %d rejection/diagnostic cells' %
              (len(candidates) - len(codegen_cells)), flush=True)
        exported_sources = {src for src, _ in codegen_cells}
        rows = [row for row in rows if row.get('test') in exported_sources]
    print('rtl_too_long skipped: %d' % args.rtl_too_long_skipped)
    for _, cell in semantic_cells:
        cell['emulator'] = args.emulator
    scheduled_total = len(semantic_cells) + len(codegen_cells)
    if args.overall_v1 is not None:
        overall_total, overall_offset, expected = args.overall_v1
        if (overall_offset < 0 or expected != scheduled_total or
                overall_offset + expected > overall_total):
            die('overall selection changed or invalid progress context')
    selected_by_compiler = selected_counts_by_compiler(semantic_cells, codegen_cells)
    semantic_test_count, codegen_test_count, negative_test_count = known_test_counts(rows)
    diagnostic_test_count = sum(1 for row in rows
                                if matrix_kind(row.get('group','')) == 'diagnostic'
                                and source_exists(row.get('test','')))
    needed_compilers = set(p['compiler'] for _, p in semantic_cells + codegen_cells)
    needed_compilers.update(peer['compiler'] for _, p in semantic_cells + codegen_cells
                            for _, peer in p.get('companions', ()))
    setup_prefix_env(needed_compilers)

    outroot.mkdir(parents=True, exist_ok=True)
    # Checkpoint identity is separate from the canonical compiler matrix.
    # A SIMH sweep must never resume an alternate-emulator PASS.
    marker = outroot / 'emulator-v1.txt'
    if marker.is_file():
        if marker.read_text(encoding='ascii') != args.emulator + '\n':
            die('output directory belongs to another emulator')
    elif args.emulator != 'simh':
        if any(outroot.iterdir()):
            die('alternate emulator output directory is not empty or marked')
        marker.write_text(args.emulator + '\n', encoding='ascii')

    if args.reset:
        removed = remove_selected_cells(outroot, semantic_cells, codegen_cells)
        print('reset output:    %s' % outroot)
        print('compiler:        %s' % compiler_filter)
        print('family:          %s' % args.family)
        print('cpu:             %s' % args.cpu)
        print('opt:             %s' % args.opt)
        print('selected cells:  %d' % scheduled_total)
        print('removed cells:   %d' % removed)
        return 0

    print('Selected %d cells; checkpoint directory: %s' %
          (scheduled_total, outroot), file=sys.stderr, flush=True)
    if args.overall_v1 is not None and not args.list_only:
        SweepProgress('Overall processed', overall_total).update(
            overall_offset, 'before scanning this backend', final=True)
    semantic_run, codegen_run, account, old_status_counts = plan_restart(
        outroot, semantic_cells, codegen_cells, args.skip_failures,
        progress='Restart scan')

    if args.list_only:
        print_selection(args, outroot, semantic_test_count, codegen_test_count, negative_test_count, diagnostic_test_count, profiles,
                        scheduled_total, selected_by_compiler, account, old_status_counts, missing_sources, ignored_status)
        # A dry-run is the principal full-matrix admission gate.  It
        # must not print an apparently clean plan while dropping source
        # rows or profile-kind mismatches (previously 36 VLA cells).
        return 2 if missing_sources or ignored_status else 0

    if missing_sources or ignored_status:
        die('invalid matrix selection: %d missing source rows, %d '
            'ignored source/profile statuses' %
            (len(missing_sources), sum(ignored_status.values())))

    bins = {}
    if not args.sources_only and (semantic_cells or any(
            cell['kind'] not in ('negative', 'diagnostic')
            for _, cell in codegen_cells)):
        bins['p10run'] = find_one('p10run')
    if 'kcc' in needed_compilers:
        bins['kcc'] = find_one('kcc')
    if 'gcc' in needed_compilers:
        bins['gcc'] = find_one('gcc')

    # Prepare compiler-specific runtime prefixes before any concurrent
    # semantic cells. Do not add the installed generic lib/libc.a:
    # p10run would silently pull unrelated hosted OS implementations.
    semantic_compilers = {semantic_runtime_compiler(cell['compiler'])
                          for _, cell in semantic_run}
    if semantic_compilers:
        print("Preparing compiler runtime libraries...",
              file=sys.stderr, flush=True)
        prepare_compiler_stdlib(outroot, PDP10_PREFIX, semantic_compilers)

    setup_log = outroot / 'setup.log'
    with setup_log.open('a', encoding='utf-8') as f:
        f.write('--- run %s ---\n' % time.strftime('%Y%m%d-%H%M%S'))
        f.write('pdp10_prefix=%s\n' % PDP10_PREFIX)
        f.write('outroot=%s\n' % outroot)
        f.write('compiler_filter=%s\n' % compiler_filter)
        f.write('family_filter=%s\n' % args.family)
        f.write('cpu_filter=%s\n' % args.cpu)
        f.write('emulator=%s\n' % getattr(args, 'emulator', 'simh'))
        f.write('opt_filter=%s\n' % args.opt)
        f.write('kind_filter=%s\n' % args.kind)
        f.write('source_filter=%s\n' % (args.source or 'all'))
        f.write('source_file=%s\n' % (args.source_file or 'none'))
        f.write('cell_file=%s\n' % (args.cell_file or 'none'))
        f.write('skip_failures=%s\n' % ('yes' if args.skip_failures else 'no'))
        f.write('jobs=%d\n' % args.jobs)
        f.write('matrix=COMPILER_MATRIX.tsv\n')
        f.write('checkpoint_model=per-cell status\n')
        f.write('semantic_runtime_library_policy=%s\n' %
                COMPILER_STDLIB_POLICY)
        for compiler in sorted(semantic_compilers):
            f.write('compiler_stdlib_%s=%s\n' % (
                compiler, compiler_stdlib_archive(PDP10_PREFIX, compiler)))
            f.write('compiler_stdlib_%s_sha256=%s\n' % (
                compiler, compiler_stdlib_sha256(PDP10_PREFIX, compiler)))
        f.write('kcc=%s\n' % bins.get('kcc', 'not-selected'))
        f.write('gcc=%s\n' % bins.get('gcc', 'not-selected'))
        f.write('p10run=%s\n' % bins.get('p10run', 'not-needed'))
        default_p10_timeout, default_cell_timeout = semantic_wall_budget(
            {'compiler':'gcc', 'emulator':getattr(args, 'emulator', 'simh')}, '')
        f.write('compile_timeout=%s\ncell_timeout=%s\np10_timeout=%s\n' %
                (COMPILE_TIMEOUT, default_cell_timeout, default_p10_timeout))
        if 'kcc' in needed_compilers:
            f.write('kcc_libdir=%s\n' % (PDP10_PREFIX / 'lib/kcc'))
            for machine in MACHINES:
                files = []
                for symbol in KCC_RUNTIME_SYMBOLS:
                    name = kcc_runtime_fragment_name(machine, symbol)
                    if name and name not in files:
                        files.append(name)
                found = [str(find_kcc_rt(name) or ('not-found:' + name)) for name in files]
                f.write('kcc_%s_runtime=%s\n' % (machine, ','.join(found)))

    libgcc1 = None
    if 'gcc' in needed_compilers:
        with setup_log.open('a', encoding='utf-8') as f:
            f.write('libgcc=canonical driver archive via p10run\n')

    print('full sweep output: %s' % outroot)
    print('compiler filter:   %s' % compiler_filter)
    print('family filter:     %s' % args.family)
    print('cpu filter:        %s' % args.cpu)
    print('opt filter:        %s' % args.opt)
    print('kind filter:       %s' % args.kind)
    print('semantic tests:    %d' % semantic_test_count)
    print('codegen tests:     %d' % codegen_test_count)
    print('negative tests:    %d' % negative_test_count)
    print('diagnostic tests:  %d' % diagnostic_test_count)
    print('selected cells:    %d' % scheduled_total)
    if selected_by_compiler:
        print('by compiler:       %s' % ' '.join('%s=%d' % (k, selected_by_compiler[k]) for k in sorted(selected_by_compiler)))
    print('old green skipped: %d' % account['old_green'])
    print('old failures:      %d%s' % (account['old_fail'], ' skipped' if args.skip_failures else ' to retry'))
    print('old other to retry:%d' % account['old_other'])
    print('new missing cells: %d' % account['new_missing'])
    print('to run now:        %d' % account['to_run'])
    print('jobs:              %d' % args.jobs)
    if old_status_counts:
        print('old status counts: %s' % ' '.join('%s=%d' % (k, old_status_counts[k]) for k in sorted(old_status_counts)))

    sys.stdout.flush()
    skipped = account['old_skipped']
    overall = None
    if args.overall_v1 is not None:
        overall = (overall_total, overall_offset + skipped)
        print('Overall progress includes %d skipped checkpoints in this backend' %
              skipped, flush=True)
    idx, passed, compile_only, failed = run_cells_parallel(
        semantic_run, codegen_run, outroot, bins, libgcc1, args.jobs,
        overall=overall, backend=args.emulator)

    selected_rows = collect_selected_statuses(
        outroot, semantic_cells, codegen_cells, progress="Final accounting")
    write_failures(outroot, semantic_cells, codegen_cells, selected_rows)
    final_counts = status_counts(selected_rows)
    summary = outroot / 'summary.txt'
    write_summary(summary, outroot, args, semantic_test_count, codegen_test_count, negative_test_count, diagnostic_test_count, scheduled_total,
                  selected_by_compiler, account, skipped, idx, passed, compile_only, failed, final_counts,
                  missing_sources, ignored_status)
    final_fail = failure_count_from_counts(final_counts)
    exit_fail = exit_failure_count(final_counts, args.exit_policy,
                                   missing_sources, ignored_status)
    print('complete: selected=%d old_green_skipped=%d ran=%d skipped=%d new_pass=%d new_compile_only=%d new_fail=%d' %
          (scheduled_total, account['old_green'], idx, skipped, passed, compile_only, failed))
    print('selected latest status: %s' % ' '.join('%s=%d' % (k, final_counts[k]) for k in sorted(final_counts)))
    print('exit policy: %s, raw failures=%d, blocking=%d' %
          (args.exit_policy, final_fail, exit_fail))
    print('summary:  %s' % summary)
    print('failures: %s' % (outroot / 'failures.tsv'))
    return 0 if exit_fail == 0 else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(2)
