#!/usr/bin/env python3
"""Unified PDP-6/KA10 optimization audit of explicitly selected testkit runs.

Read archived DOBJ/DXR sizes and p10perf profiles. Never recompile, execute
guests, or edit checkpoints. The v2 auditor remains available for SIMH.
"""
import argparse
import collections
import hashlib
import importlib.util
from importlib.machinery import SourceFileLoader
import json
import os
from pathlib import Path
import re
import shlex
import struct
import sys
from decimal import Decimal

HERE = Path(__file__).resolve().parent
MASK = 0o777777
KEYS = ('run', 'test', 'compiler', 'machine', 'family', 'kind')
MEMORY = ('fast_read', 'fast_write', 'fast_readwrite',
          'core_read', 'core_write', 'core_readwrite')
FIELDS = (*KEYS, 'opt', 'status', 'library', 'asm', 'object',
          'companion', 'companion_digest', 'primary_words', 'companion_words',
          'emulator', 'oracle_status',
          'text', 'data', 'bss', 'words', 'image', 'image_words',
          'image_bss', 'resident_words', 'size_status', 'resident_status',
          'report', 'model', 'schema', 'ticks', 'intervals', *MEMORY,
          'nominal_memory_service_ns', 'oracle', 'speed_status',
          'peak_stack_words', 'stack_capacity_words', 'stack_status')
COMPARISON_FIELDS = (*KEYS, 'baseline', 'candidate', 'metric', 'before',
                     'after', 'delta', 'delta_pct', 'verdict', 'acceptance',
                     'rule', 'before_status', 'after_status', 'model')


def load(name, path):
    spec = importlib.util.spec_from_loader(name, SourceFileLoader(name, str(path)))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


legacy = load('audit_v2', HERE / 'audit-optimization-quality-v2.py')


def sixbit(s):
    n = 0
    for ch in s:
        n = (n << 6) | (ord(ch) - 32)
    return n


def read_image(path):
    """Uncompressed DXR1/DXR2 extent, including reserved BSS/stack."""
    with path.open('rb') as f:
        h = struct.unpack('<3Q', f.read(24))
    if any(v >> 36 for v in h) or h[0] >> 18 != sixbit('DXR'):
        raise ValueError('invalid DXR header')
    image, bss_flags = h[1] >> 18, h[1] & MASK
    if not image or (h[0] & MASK) >= image or bss_flags & 0o100000:
        raise ValueError('unsupported DXR image')
    size = path.stat().st_size
    base = image + (image + 35) // 36
    if size == 8 * (base + 3):
        # Canonical DXR now stores TEXT,,STACK (1..1024). Historical
        # TX2 archives retain their original explicit metadata marker.
        stack = h[2] & MASK
        if h[2] >> 18 > image or not (1 <= stack <= 1024 or
                                      stack == sixbit('TX2')):
            raise ValueError('invalid DXR metadata')
    elif size != 8 * (base + 2):
        raise ValueError('invalid DXR length')
    return image, bss_flags & 0o77777


def verify_stack(image, report, image_words, bss, profile):
    """Independently verify that the recognized startup reserves BSS."""
    metadata = report.read_text().split('========== aap output ==========')[0]
    starts = re.findall(r'^start=([0-7]+)$', metadata, re.M)
    entries = re.findall(r'^entry=([0-7]+)$', metadata, re.M)
    if len(starts) != 1 or len(entries) != 1:
        raise ValueError('missing image start/entry')
    base, entry = int(starts[0], 8), int(entries[0], 8)
    if not 0 <= entry - base < image_words - 1:
        raise ValueError('invalid startup location')
    header_words = image.stat().st_size // 8 - image_words - (image_words + 35) // 36
    with image.open('rb') as f:
        f.seek(8 * (header_words + entry - base))
        first, second = struct.unpack('<2Q', f.read(16))
    if (first >> 18 != (0o201 << 9) | (0o17 << 5) or
            second >> 18 != (0o505 << 9) | (0o17 << 5)):
        raise ValueError('unrecognized linked stack startup')
    low = (first & MASK) + 1
    capacity = MASK + 1 - (second & MASK)
    if (capacity != profile['stack_capacity_words'] or
            low < base + image_words or low + capacity > base + image_words + bss):
        raise ValueError('stack reservation outside linked BSS')


def fresh(path, asm):
    return path.is_file() and asm.is_file() and (
        path.stat().st_mtime_ns >= asm.stat().st_mtime_ns)


def only_file(folder, pattern):
    files = sorted(folder.glob(pattern))
    if len(files) != 1:
        raise ValueError('expected one ' + pattern)
    return files[0]


def read_run_command(log):
    commands = []
    # Compiler diagnostics may contain raw target bytes. Decode only
    # actual shell command records, preserving strict command parsing.
    with log.open('rb') as stream:
        for line in stream:
            if line.startswith(b'$ '):
                words = shlex.split(line[2:].decode('utf-8'))
                if words and Path(words[0]).name == 'p10run':
                    commands.append(words)
    if len(commands) != 1:
        raise ValueError('missing or ambiguous archived p10run command')
    return commands[0]


def read_oracle(cmd, report, machine, emulator):
    """Validate successful termination and the saved named assertions."""
    expected = []
    examines = []
    for i, word in enumerate(cmd):
        if word == '--expect':
            name, value = cmd[i+1].split('=', 1)
            expected.append((name, int(value, 8)))
        elif word == '--examine':
            examines.append(cmd[i+1])
    if not expected or len({n for n, _ in expected}) != len(expected):
        raise ValueError('missing or duplicate oracle labels')
    text = report.read_text()
    if not text.startswith('========== p10run report ==========' ):
        raise ValueError('invalid report')
    metadata, sep, body = text.partition("========== " + emulator + " output ==========\n")
    required = ("machine="+machine, "rc=0", "result=PASS")
    if emulator != "simh":
        required += ("emulator="+emulator, "termination=HALT")
    if not sep or any(metadata.splitlines().count(k) != 1 for k in required):
        raise ValueError("invalid archived successful report")
    output = body.split("========== backend diagnostics ==========\n", 1)[0]
    if emulator == "simh":
        if len(re.findall(r"^HALT instruction(?:,|$)", output, re.M)) != 1:
            raise ValueError("missing or duplicate SIMH HALT")
        if "Step expired" in output:
            raise ValueError("SIMH step limit")
        rows = re.findall(r"^__P10RUN_EXPECT__ (\S+) ([0-7]+) ([0-7]{12})\n"
                          r"([0-7]+):[ \t]+([0-7]{12})$", output, re.M)
        if (len(rows) != len(expected) or
                [(n, int(value, 8)) for n, _, value, _, _ in rows] != expected or
                any(int(addr, 8) != int(actual_addr, 8) or value != actual
                    for _, addr, value, actual_addr, actual in rows) or
                len(re.findall(r"^__P10RUN_EXPECT__ ", output, re.M)) != len(rows)):
            raise ValueError("SIMH archived oracle values disagree")
        return hashlib.sha256(json.dumps(sorted(expected),
                              separators=(',', ':')).encode('ascii')).hexdigest()
    stops = re.findall(r"^P10RUN_STOP_V1 HALT [0-7]{6} [1-9][0-9]*$", output, re.M)
    if len(stops) != 1 or len(re.findall(r"^P10RUN_STOP_V1 ", output, re.M)) != 1:
        raise ValueError("missing or duplicate HALT record")
    # p10run's batch protocol orders all expectations first, then
    # diagnostic examines, regardless of command-line interleaving.
    # Require the full ordered record set, but only assertions enter
    # the semantic oracle digest. Examine values are not expectations.
    actual = []
    for line in output.splitlines():
        if line.startswith('P10RUN_WORD_V1'):
            match = re.fullmatch(r'P10RUN_WORD_V1 (\d+) [0-7]{6} ([0-7]{12})', line)
            if not match:
                raise ValueError('malformed archived word record')
            actual.append((int(match[1]), int(match[2], 8)))
    if [i for i, _ in actual] != list(range(len(expected) + len(examines))) or \
            actual[:len(expected)] != [(i, v) for i, (_, v) in enumerate(expected)]:
        raise ValueError('archived oracle values disagree')
    return hashlib.sha256(json.dumps(sorted(expected),
                          separators=(',', ':')).encode('ascii')).hexdigest()


def profile_parts(checkpoint):
    return legacy.profile_parts(checkpoint)


def archived_objects(folder, asm, companions, family, cmd, log):
    """Read every declared unit's target-word extents, not host bytes."""
    units = [asm]
    if companions:
        # The existing runner archives one source/profile declaration for
        # each independently compiled unit, in the same order as the link.
        choices = family.split('-with-')[1:]
        with log.open('rb') as stream:
            records = ''.join(line.decode('utf-8') for line in stream
                              if line.startswith(b'companion='))
        actual = re.findall(r'^companion=(\S+) profile=(\S+)$', records, re.M)
        expected = [(source, choice.split('-', 1)[0] + '-base-' + choice.split('-', 1)[1])
                    for source, choice in zip(companions, choices)]
        if actual != expected:
            raise ValueError('archived companion policy mismatch')
        units.extend(asm.parent / ('companion.s' if len(companions) == 1
                     else 'companion-%d.s' % (i+1)) for i in range(len(companions)))
        if any(cmd.count(str(unit)) != 1 for unit in units):
            raise ValueError('archived companion command mismatch')
        if [cmd.index(str(unit)) for unit in units] != sorted(cmd.index(str(unit)) for unit in units):
            raise ValueError('archived companion order mismatch')
    sizes, objects = [], []
    digest = hashlib.sha256()
    for i, unit in enumerate(units):
        obj = legacy.archived_object_path(folder, i+2, unit)
        if not fresh(obj, unit):
            raise ValueError('missing or stale compiled unit')
        sizes.append(legacy.read_object(obj))
        objects.append(obj)
        if i:
            digest.update(hashlib.sha256(obj.read_bytes()).digest())
    return sizes, objects, digest.hexdigest() if companions else ''


def scan_run(run, perf, status_paths=None):
    if status_paths is None:
        status_paths = (run / 'cells').glob('*/status')
    for status in sorted(status_paths):
        r = legacy.checkpoint(status)
        if r.get('compiler') not in ('kcc', 'gcc') or r.get('machine') not in ('pdp6', 'ka10'):
            continue
        if r.get('kind') != 'semantic':
            continue
        family, opt, companions = profile_parts(r)
        asm = Path(r.get('asm') or '.')
        folder = status.parent / 'run'
        row = dict(run=str(run.resolve()), test=r['test'], compiler=r['compiler'],
                   machine=r['machine'], family=family, kind=r['kind'],
                   opt=opt, status=r['status'], library=r.get('runtime_library_sha256', ''),
                   asm=str(asm), size_status='missing', resident_status='missing',
                   companion=' '.join(companions), oracle_status='unverified',
                   speed_status='not_measured', stack_status='not_instrumented')
        # Failed or compile-only semantic cells are retained, never silently
        # omitted from correctness checks. No stale artifacts are accepted.
        if row['status'] != 'pass':
            row.update(size_status='correctness_unverified',
                       resident_status='correctness_unverified',
                       speed_status='correctness_unverified')
            yield row
            continue
        try:
            cmd = read_run_command(status.parent / 'cell.log')
            sizes, objects, digest = archived_objects(
                folder, asm, companions, family, cmd, status.parent / 'cell.log')
            row.update(zip(('text', 'data', 'bss'), map(sum, zip(*sizes))))
            row.update(object=' '.join(map(str, objects)), words=sum(map(sum, sizes)),
                       primary_words=sum(sizes[0]), companion_words=sum(map(sum, sizes[1:])),
                       companion_digest=digest, size_status='archived')
        except (OSError, ValueError, IndexError, struct.error):
            row['size_status'] = 'invalid'
            objects = []
        try:
            image = only_file(folder, '*.dxr')
            if not objects or not all(fresh(image, obj) for obj in objects):
                raise ValueError('stale image or missing compiled unit')
            n, bss = read_image(image)
            row.update(image=str(image), image_words=n, image_bss=bss,
                       resident_words=n+bss, resident_status='archived')
        except (OSError, ValueError, struct.error):
            row['resident_status'] = 'unverified'
        try:
            report = only_file(folder, '*.report.txt')
            row['report'] = str(report)
            if not fresh(report, asm) or row['resident_status'] != 'archived' or (
                    report.stat().st_mtime_ns < image.stat().st_mtime_ns):
                raise ValueError('stale report or unverified linked image')
            metadata = report.read_text().split('\n========== ', 1)[0]
            emulators = re.findall(r'^emulator=(\S+)$', metadata, re.M)
            if len(emulators) > 1:
                raise ValueError('duplicate archived emulator')
            emulator = emulators[0] if emulators else 'simh'
            marker = run / 'emulator-v1.txt'
            if marker.is_file() and marker.read_text().strip() != emulator:
                raise ValueError('archived backend identity mismatch')
            oracle = read_oracle(cmd, report, row['machine'], emulator)
            row.update(oracle=oracle, emulator=emulator, oracle_status='verified')
            profile = perf.read_report(report)
            if profile.get('ticks', 0) <= 0 or profile['intervals'] <= 0:
                raise ValueError('no measured clock intervals')
            row.update(model=profile['model'], schema=profile['schema'],
                       ticks=profile['ticks'], intervals=profile['intervals'],
                       speed_status='measured')
            row.update(profile.get('memory_requests', {}))
            row['opcodes'] = profile['opcodes']
            if profile.get('stack_status') == 'measured':
                try:
                    verify_stack(image, report, n, bss, profile)
                    row.update(stack_status='measured',
                               peak_stack_words=profile['peak_stack_words'],
                               stack_capacity_words=profile['stack_capacity_words'])
                except (OSError, ValueError, struct.error) as e:
                    row['stack_status'] = 'unverified: ' + str(e)
            elif 'stack_status' in profile:
                row['stack_status'] = profile['stack_status']
            if 'nominal_memory_service_ns' in profile:
                row['nominal_memory_service_ns'] = profile['nominal_memory_service_ns']
        except (OSError, ValueError, KeyError, IndexError) as e:
            row['speed_status'] = 'unverified: ' + str(e)
        yield row


def rules(compiler, available):
    # General optimization workloads allow equality. Dedicated optimization
    # fixtures may require strict size improvement explicitly.
    if compiler == 'kcc':
        return [('noopt', 'opt')]
    pairs = [('o0', 'o1'), ('o1', 'os'), ('o1', 'o2'),
             ('os', 'o2'), ('o0', 'os')]
    return [(a, b) for a, b in pairs if a in available and b in available]


def metric_pair(baseline, candidate, metric):
    """Orient the optimization pair according to the metric's objective."""
    if (baseline, candidate) == ('os', 'o2') and metric in (
            'words', 'resident_words', 'text'):
        return candidate, baseline
    return baseline, candidate


def size_gate(baseline, candidate):
    """Return whether an oriented size comparison is a Policy gate.

    O2 optimizes speed and may increase size relative to O1.
    Os must remain no larger than every other GCC profile.
    """
    return (baseline, candidate) in (
        ('noopt', 'opt'), ('o0', 'o1'), ('o0', 'os'),
        ('o1', 'os'), ('o2', 'os'))


def profile_semantic_only(path=HERE.parent / 'OPTIMIZATION_PROFILE_SEMANTIC_ONLY.tsv'):
    entries = {}
    for raw in path.read_text(encoding='utf-8').splitlines():
        if not raw or raw.startswith('#'):
            continue
        parts = raw.split('\t')
        if (len(parts) != 3 or parts[1] not in ('gcc', 'kcc')
                or not parts[2].strip() or not (HERE.parent / parts[0]).is_file()):
            raise ValueError('invalid profile semantic-only entry: ' + raw)
        key = tuple(parts[:2])
        if key in entries:
            raise ValueError('duplicate profile semantic-only entry: ' + raw)
        entries[key] = parts[2]
    return entries


def comparisons(rows, threshold=Decimal(0), strict_size=False, require_stack=False, size_only=False):
    semantic_only = profile_semantic_only()
    groups = collections.defaultdict(dict)
    for row in rows:
        key = tuple(row[k] for k in KEYS)
        if row['opt'] in groups[key]:
            raise ValueError('duplicate cell: ' + str(key))
        groups[key][row['opt']] = row
    for key, group in sorted(groups.items()):
        pairs = rules(key[2], group)
        # A partial archive cannot silently pass without a comparison.
        if not pairs:
            yield dict(zip(KEYS, key), metric='correctness',
                       verdict='missing_pair', acceptance='unverified',
                       rule='required')
        for a, b in pairs:
            old, new = group.get(a, {}), group.get(b, {})
            good = old.get('status') == new.get('status') == 'pass'
            common = dict(zip(KEYS, key), baseline=a, candidate=b,
                          before_status=old.get('status', 'missing'),
                          after_status=new.get('status', 'missing'))
            yield dict(common, metric='correctness', rule='required',
                       verdict='pass' if good else 'missing_pair' if not old or not new else 'failed',
                       acceptance='pass' if good else 'unverified' if not old or not new else 'fail')
            if (key[1], key[2]) in semantic_only:
                continue
            metrics = ('words', 'resident_words', 'text') if size_only else (
                'words', 'resident_words', 'ticks', 'text', 'intervals', *MEMORY,
                'nominal_memory_service_ns', 'peak_stack_words')
            for metric in metrics:
                # The two optimized profiles pursue different objectives.
                # O2 should not cost more execution ticks than Os, while
                # Os should not occupy more target words than O2.
                # Preserve the existing measured stack comparison.
                ma, mb = metric_pair(a, b, metric)
                old, new = group.get(ma, {}), group.get(mb, {})
                metric_common = dict(common, baseline=ma, candidate=mb,
                                     before_status=old.get('status', 'missing'),
                                     after_status=new.get('status', 'missing'))
                diagnostic = metric not in ('words', 'resident_words', 'ticks')
                if metric in ('words', 'resident_words') and not size_gate(ma, mb):
                    diagnostic = True
                # Os prioritizes RAM over speed relative to O1.  Preserve
                # timing as a diagnostic without relaxing its other gates.
                if (a, b) == ('o1', 'os') and metric == 'ticks':
                    diagnostic = True
                # SIMH SHOW TIME can screen archived workloads, but is
                # not an instruction-cost model or a speed acceptance gate.
                if metric == 'ticks' and any(r.get('schema') == 'simh-time'
                                             for r in (old, new)):
                    diagnostic = True
                if metric == 'peak_stack_words':
                    diagnostic = not (require_stack or (a, b) == ('o1', 'os') or
                                      old.get('stack_status') == new.get('stack_status') == 'measured')
                strict = strict_size and metric == 'words' and (a, b) in (
                    ('noopt', 'opt'), ('o0', 'os'))
                rule = 'diagnostic' if diagnostic else 'strict' if strict else 'nonincreasing'
                before, after = old.get(metric), new.get(metric)
                verdict = legacy.result(before, after)
                delta = pct = ''
                if before is not None and after is not None:
                    delta = after - before
                    if before:
                        pct = Decimal(delta) * 100 / before
                if not good:
                    verdict = 'correctness_unverified'
                elif not old.get('library') or old['library'] != new.get('library'):
                    verdict = 'library_unverified'
                elif not old.get('oracle') or old['oracle'] != new.get('oracle'):
                    verdict = 'oracle_unverified'
                elif (old.get('companion', '') != new.get('companion', '') or
                        (old.get('companion') and (not old.get('companion_digest') or
                         old['companion_digest'] != new.get('companion_digest')))):
                    verdict = 'companion_unverified'
                elif metric not in ('words', 'text', 'resident_words'):
                    if (old.get('speed_status') != 'measured' or
                            new.get('speed_status') != 'measured'):
                        verdict = 'profile_unverified'
                    elif old.get('oracle') != new.get('oracle'):
                        verdict = 'oracle_unverified'
                    elif (old.get('model') != new.get('model') or
                          old.get('schema') != new.get('schema')):
                        verdict = 'model_unverified'
                    elif metric == 'peak_stack_words' and (
                            old.get('stack_status') != 'measured' or
                            new.get('stack_status') != 'measured'):
                        verdict = 'stack_unverified'
                if verdict not in ('improved', 'equal', 'regressed'):
                    delta = pct = ''
                accepted = legacy.acceptance(verdict, rule)
                if (metric == 'ticks' and not diagnostic and
                        verdict == 'regressed' and pct <= threshold):
                    accepted = 'pass'
                yield dict(metric_common, metric=metric, before=before, after=after,
                           delta=delta, delta_pct=pct, verdict=verdict,
                           acceptance=accepted, rule=rule, model=old.get('model', ''))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-dir', type=Path, action='append', required=True,
                        help='explicit testkit run directory; repeat for more runs')
    parser.add_argument('--out-dir', type=Path, required=True)
    parser.add_argument('--analyzer', type=Path,
                        default=Path(os.environ.get('PDP10_PREFIX', str(Path.home() / 'cross'))) / 'bin/p10perf')
    parser.add_argument('--max-regression-pct', type=Decimal, default=Decimal(0),
                        help='allowed increase of logical ticks; size remains a separate gate')
    parser.add_argument('--strict-size', action='store_true',
                        help='require smaller object for dedicated noopt/opt or o0/os tests')
    parser.add_argument('--require-stack', action='store_true',
                        help='require verified AC17 high-water even when old profiles lack it')
    parser.add_argument('--size-only', action='store_true',
                        help='require correctness and size only; no timing/stack verdict')
    args = parser.parse_args()
    if args.size_only and (args.require_stack or args.max_regression_pct):
        parser.error('--size-only cannot request a timing tolerance or stack gate')
    if not args.max_regression_pct.is_finite() or args.max_regression_pct < 0:
        parser.error('invalid regression threshold')
    try:
        if len(set(p.resolve() for p in args.run_dir)) != len(args.run_dir):
            raise ValueError('duplicate run directory')
        perf = load('p10perf', args.analyzer)
        rows = []
        for run in args.run_dir:
            if not (run / 'cells').is_dir():
                raise ValueError('no cells directory: ' + str(run))
            rows.extend(scan_run(run, perf))
        if not rows:
            raise ValueError('no PDP-6/KA10 C semantic cells selected')
        comp = list(comparisons(rows, args.max_regression_pct, args.strict_size,
                                args.require_stack, args.size_only))
        args.out_dir.mkdir(parents=True, exist_ok=False)
        legacy.write_table(args.out_dir / 'cells.tsv', FIELDS, rows)
        legacy.write_table(args.out_dir / 'comparisons.tsv', COMPARISON_FIELDS, comp)
        legacy.write_table(args.out_dir / 'opcodes.tsv',
                           (*KEYS, 'opt', 'model', 'opcode', 'intervals', 'ticks'),
                           (dict({k: r[k] for k in (*KEYS, 'opt', 'model')},
                                 opcode=opcode, **bucket)
                            for r in rows for opcode, bucket in
                            sorted(r.get('opcodes', {}).items())))
        required = [r for r in comp if r['rule'] != 'diagnostic']
        failures = [r for r in required if r['acceptance'] == 'fail']
        unverified = [r for r in required if r['acceptance'] == 'unverified']
        legacy.write_table(args.out_dir / 'acceptance-failures.tsv', COMPARISON_FIELDS, failures)
        legacy.write_table(args.out_dir / 'acceptance-unverified.tsv', COMPARISON_FIELDS, unverified)
        counts = collections.Counter((r['metric'], r['acceptance']) for r in required)
        lines = ['metric\tacceptance\tcount'] + [
            '%s\t%s\t%d' % (*key, n) for key, n in sorted(counts.items())]
        lines += ['mode=' + ('size-only (no timing/stack acceptance)' if args.size_only
                             else 'size and timing'),
                  'cells=%d' % len(rows),
                  'failures=%d' % len(failures), 'unverified=%d' % len(unverified),
                  'Stack coverage: %d/%d cells (AC17 instruction-boundary high-water).' %
                  (sum(r['stack_status'] == 'measured' for r in rows), len(rows)),
                  'Resident includes reserved BSS; do not add peak stack to it.',
                  'Timing is logical AAP or experimental KA10 RTL IT0 ticks, not physical elapsed time.',
                  'Archive pairing is per run, matching runtime digest and saved named oracle; '
                  'historic source/compiler hashes are not recorded.']
        summary = '\n'.join(lines) + '\n'
        (args.out_dir / 'summary.txt').write_text(summary)
        print(summary, end='')
        return 1 if failures else 2 if unverified else 0
    except (OSError, ValueError, KeyError) as exc:
        print('optimization audit: ' + str(exc), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
