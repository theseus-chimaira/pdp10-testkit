#!/usr/bin/env python3
"""Measure existing source-only sweep artifacts, never recompile or run guests.

Object-word deviations are triage candidates, not verified runtime Policy
failures. Reuse the canonical auditor's DOBJ reader and profile pairing.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
from decimal import Decimal
import hashlib
import importlib.util
import itertools
import os
import re
from pathlib import Path
import struct
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
CPUS = ('pdp6', 'ka10')
CELL = ('machine', 'test', 'compiler', 'family', 'opt', 'kind', 'status', 'asm',
        'asm_sha256', 'object_sha256', 'companion_sha256', 'units',
        'text', 'data', 'bss', 'words', 'error', 'excluded')
PAIR = ('machine', 'test', 'compiler', 'family', 'baseline', 'candidate',
        'metric', 'rule', 'before', 'after', 'delta', 'delta_pct',
        'verdict', 'similarity', 'assembly', 'object', 'before_asm', 'after_asm', 'reason')


def load_auditor():
    spec = importlib.util.spec_from_file_location('quality', HERE / 'audit-optimization-quality-v3.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


AUDIT = load_auditor()


def checkpoint_paths(run):
    with os.scandir(run / 'cells') as entries:
        for ent in entries:
            if any('__' + cpu + '__' in ent.name for cpu in CPUS) and ent.is_dir():
                yield Path(ent.path) / 'status'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def nonassembly_reason(test, compiler):
    """Respect source oracles which intentionally produce non-assembly."""
    source = HERE.parent / test
    if not source.is_file():
        return ''
    text = source.read_text(encoding='ascii', errors='replace')
    if compiler == 'kcc' and re.search(r'codegen-kcc-preprocess\s*:', text):
        return 'preprocessor-only'
    if compiler == 'gcc' and re.search(r'codegen-gcc-output-only\s*:', text):
        return 'compiler-output-only'
    return ''


def measure(path, assembler, tmp):
    r = dict.fromkeys(CELL, '')
    try:
        cp = AUDIT.legacy.checkpoint(path)
        r.update({k: cp.get(k, '') for k in ('machine', 'test', 'compiler', 'kind', 'status', 'asm')})
        if cp['kind'] != 'sources':
            return r
        if cp['compiler'] == 'asm':
            r.update(family=cp['profile'], opt='none')
            companions = []
        else:
            r['family'], r['opt'], companions = AUDIT.profile_parts(cp)
        reason = nonassembly_reason(cp['test'], cp['compiler'])
        if reason and cp['status'] == 'compile_only':
            r['excluded'] = reason
            return r
        if cp['kind'] != 'sources' or cp['status'] != 'compile_only':
            raise ValueError('not a completed source-only checkpoint')
        asm = Path(cp['asm'])
        if not asm.is_file() or not asm.stat().st_size:
            raise ValueError('missing or empty assembly')
        paths = [asm]
        paths.extend(asm.parent / ('companion.s' if len(companions) == 1 else
                                   'companion-%d.s' % (i + 1)) for i in range(len(companions)))
        sizes, hashes, objects = [], [], []
        with tempfile.TemporaryDirectory(dir=tmp, prefix='source-object.') as directory:
            dest = Path(directory) / 'unit.dobj'
            for unit in paths:
                hashes.append(digest(unit))
                proc = subprocess.run([str(assembler), '-c', '-o', str(dest), str(unit)],
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                      timeout=30)
                if proc.returncode:
                    raise ValueError('DAS: ' + proc.stdout.decode('ascii', 'backslashreplace')[-1000:])
                sizes.append(AUDIT.legacy.read_object(dest))
                objects.append(digest(dest))
                dest.unlink()
        r.update(zip(('text', 'data', 'bss'), map(sum, zip(*sizes))))
        r.update(words=sum(map(sum, sizes)), units=len(paths), asm_sha256=hashes[0],
                 object_sha256=objects[0], companion_sha256=':'.join(objects[1:]))
    except (OSError, ValueError, KeyError, struct.error, subprocess.TimeoutExpired) as exc:
        r['error'] = str(exc).replace('\n', ' ').replace('\t', ' ')
    return r


def table(path, fields):
    stream = path.open('w', newline='')
    writer = csv.DictWriter(stream, fieldnames=fields, delimiter='\t', lineterminator='\n')
    writer.writeheader()
    return stream, writer


def compare(group, threshold, semantic_only=None):
    source = next(iter(group.values()))
    compiler = source['compiler']
    if semantic_only is None:
        semantic_only = AUDIT.profile_semantic_only()
    if (source['test'], compiler) in semantic_only:
        # A profile-conditioned source is not equivalent-work evidence.
        return
    # Reuse the canonical metric direction, not the speed direction.
    # In particular, Os must be no larger than every other GCC profile.
    pairs = []
    for a, b in AUDIT.rules(compiler, group):
        baseline, candidate = AUDIT.metric_pair(a, b, 'words')
        rule = ('existing-size-rule' if AUDIT.size_gate(baseline, candidate)
                else 'additional-size-rank')
        pairs.append((baseline, candidate, rule))
    if compiler == 'gcc' and 'o0' in group and 'o2' in group:
        pairs.append(('o0', 'o2', 'additional-size-rank'))
    for baseline, candidate, rule in pairs:
        a, b = group.get(baseline), group.get(candidate)
        source = a or b
        row = dict.fromkeys(PAIR, '')
        row.update({k: source[k] for k in ('machine', 'test', 'compiler', 'family')})
        row.update(baseline=baseline, candidate=candidate, rule=rule, metric='words',
                   before_asm=a['asm'] if a else '', after_asm=b['asm'] if b else '')
        if not a or not b or a['error'] or b['error']:
            row.update(verdict='unverified', reason='missing or failed assembly')
        elif a['companion_sha256'] != b['companion_sha256']:
            row.update(verdict='unverified', reason='fixed companion object differs')
        else:
            x, y = a['words'], b['words']
            change = y - x
            pct = Decimal(change) * 100 / x if x else None
            verdict = AUDIT.legacy.result(x, y)
            row.update(before=x, after=y, delta=change,
                       delta_pct=round(pct, 6) if pct is not None else '', verdict=verdict,
                       similarity='equal' if change == 0 else 'near' if pct is not None and abs(pct) <= threshold else '',
                       assembly='identical' if a['asm_sha256'] == b['asm_sha256'] else 'different',
                       object='identical' if a['object_sha256'] == b['object_sha256'] else 'different')
        yield row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-dir', required=True, type=Path)
    parser.add_argument('--cells-tsv', type=Path,
                        help='reuse saved measurements from the same immutable source archive')
    parser.add_argument('--out-dir', required=True, type=Path)
    parser.add_argument('--jobs', default=4, type=int)
    parser.add_argument('--near-pct', default=Decimal(5), type=Decimal)
    parser.add_argument('--assembler', type=Path, default=Path(os.environ.get('PDP10_PREFIX', str(Path.home() / 'cross'))) / 'bin/das')
    args = parser.parse_args()
    if args.jobs < 1 or not args.near_pct.is_finite() or args.near_pct < 0:
        parser.error('invalid jobs or near threshold')
    if not (args.run_dir / 'cells').is_dir() or not args.assembler.is_file():
        parser.error('missing archive or DAS')
    args.out_dir.mkdir(parents=True, exist_ok=False)
    tmp = Path(os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
    tmp.mkdir(parents=True, exist_ok=True)
    groups, counts = defaultdict(dict), Counter()
    semantic_only = AUDIT.profile_semantic_only()
    def record(r, writer, ew):
        cpu = r['machine']
        if r['kind'] != 'sources':
            counts[cpu, 'excluded_non_source_checkpoints'] += 1
            return
        if 'excluded' not in r:
            r['excluded'] = (nonassembly_reason(r['test'], r['compiler'])
                             if r['status'] == 'compile_only' else '')
            if r['excluded']:
                r['error'] = ''
        writer.writerow(r)
        counts[cpu, 'cells'] += 1
        if r['excluded']:
            counts[cpu, 'excluded_' + r['excluded']] += 1
            return
        if r['status'] != 'compile_only':
            ew.writerow(r)
            counts[cpu, 'prior_' + r['status']] += 1
            return
        if r['error']:
            ew.writerow(r)
            counts[cpu, 'assembly_errors'] += 1
        else:
            counts[cpu, 'assembled_units'] += r['units']
        if r['compiler'] in ('gcc', 'kcc') and r['family']:
            key = tuple(r[k] for k in ('machine', 'test', 'compiler', 'family'))
            if r['opt'] in groups[key]:
                raise ValueError('duplicate cell: ' + repr(key))
            groups[key][r['opt']] = r

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        stream, writer = table(args.out_dir / 'cells.tsv', CELL)
        es, ew = table(args.out_dir / 'assembly-errors.tsv', CELL)
        with stream, es:
            if args.cells_tsv:
                with args.cells_tsv.open(newline='') as saved:
                    for r in csv.DictReader(saved, delimiter='\t'):
                        # The original scan did not store kind; recover it
                        # from the matching unchanged archive checkpoint.
                        if 'kind' not in r:
                            cp = AUDIT.legacy.checkpoint(Path(r['asm']).parent.parent / 'status')
                            if any(cp[k] != r[k] for k in ('test', 'machine', 'compiler', 'status', 'asm')):
                                raise ValueError('archive checkpoint changed: ' + r['asm'])
                            r['kind'] = cp['kind']
                        for k in ('units', 'text', 'data', 'bss', 'words'):
                            if r[k] != '':
                                r[k] = int(r[k])
                        record(r, writer, ew)
            paths = iter(()) if args.cells_tsv else iter(checkpoint_paths(args.run_dir))
            while True:
                batch = list(itertools.islice(paths, 256))
                if not batch:
                    break
                for r in pool.map(lambda p: measure(p, args.assembler, tmp), batch):
                    record(r, writer, ew)
                print('Scanned %d cells' % sum(counts[c, 'cells'] for c in CPUS), flush=True)
    from contextlib import ExitStack
    with ExitStack() as stack:
        writers = {}
        for cpu in CPUS:
            for name in ('comparisons', 'size-regressions', 'similar', 'speed-unverified'):
                stream, writer = table(args.out_dir / (cpu + '-' + name + '.tsv'), PAIR)
                stack.enter_context(stream)
                writers[cpu, name] = writer
        for key, group in sorted(groups.items()):
            if (key[1], key[2]) in semantic_only:
                counts[key[0], 'excluded_profile_conditioned_groups'] += 1
                continue
            for r in compare(group, args.near_pct, semantic_only):
                cpu = r['machine']
                writers[cpu, 'comparisons'].writerow(r)
                counts[cpu, r['rule'], r['verdict']] += 1
                if r['verdict'] == 'regressed' and r['rule'] == 'existing-size-rule':
                    writers[cpu, 'size-regressions'].writerow(r)
                if r['similarity']:
                    writers[cpu, 'similar'].writerow(r)
                    counts[cpu, r['rule'], r['similarity'] + '_size'] += 1
                if r['assembly']:
                    counts[cpu, r['rule'], 'asm_' + r['assembly']] += 1
                if r['object']:
                    counts[cpu, r['rule'], 'obj_' + r['object']] += 1
                if AUDIT.rules(r['compiler'], (r['baseline'], r['candidate'])):
                    # Source-only sweep has no linked runtime or oracle.
                    speed = dict(r, metric='ticks', rule='timing-comparison',
                                 verdict='unverified',
                                 before='', after='', delta='', delta_pct='', similarity='',
                                 reason='no guest timing or correctness evidence in source-only archive')
                    if (r['baseline'], r['candidate']) == ('o2', 'os'):
                        speed.update(baseline='os', candidate='o2',
                                     before_asm=r['after_asm'], after_asm=r['before_asm'])
                    writers[cpu, 'speed-unverified'].writerow(speed)
                    counts[cpu, 'speed_unverified'] += 1
    lines = ['# PDP-6 and KA10 source optimization analysis', '',
             'Archive: `%s`' % args.run_dir.resolve(),
             'DAS: `%s` (SHA256 %s)' % (args.assembler, digest(args.assembler)),
             'No source recompilation, linking or guest execution.',
             'Reused measurements: %s' % (args.cells_tsv or 'none'),
             'Sizes: DOBJ text + data + BSS in target words, including fixed companions.',
             'Existing-size-rule deviations are structural triage candidates, not verified runtime Policy failures.',
             'Os must be no larger than O0, O1 and O2.',
             'O0/O2 and O1/O2 size comparisons are supplementary; only gated regressions enter size-regressions.tsv.',
             'Near size threshold: %s%%. Speed and linked RAM are unverified.' % args.near_pct,
             '', '| CPU | Metric | Count |', '| --- | --- | ---: |']
    lines.extend('| %s | %s | %d |' % (k[0], ' / '.join(k[1:]), counts[k]) for k in sorted(counts))
    summary = '\n'.join(lines) + '\n'
    (args.out_dir / 'report.md').write_text(summary)
    print(summary, end='', flush=True)


if __name__ == '__main__':
    main()
