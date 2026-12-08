#!/usr/bin/env python3
"""Reconcile v279 small failures without changing the frozen compiler.

Resolve generated instruction codes by reviewed stable MD identities,
not by historical row numbers. Keep the v279 evidence immutable.
"""
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
CC_HASH = '373ce37d744683358c829ed65e847c7709f3f48d3f9839d9705e3b9706fa3f4e'
ANCHORS = {
    'control': '1a0c557becbf373dab020b8a9523a033040e1ad3177a1bfa482010085bce432d',
    'count': 'df38d8335f2607368f983adb425c7344cefd0059302fa74b9f30c74bd0b95a33',
    'logic': '58ca2f29dd263a211fb2c8814dd86ccc8f44d590b2cdb1c8de33d73126228e69',
}
# Exact successor patterns, not heuristic matches on the numerical row.
SUCCESSORS = {
    'define_insn:d9f577314529c049': 'define_insn:bfa4e5a805ecda67',
    'define_insn:da8bd3badb4483bb': 'define_insn:a568397a99a91892',
    'define_insn:b001e06cbff977f6': 'define_insn:1269213572795d22',
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def cases(script):
    line = next(s for s in script.splitlines() if s.startswith('cases='))
    return line, ast.literal_eval(line.split('=', 1)[1])


def code_for(row, definitions):
    identity = row['id'].split('/')[0]
    current = definitions[SUCCESSORS.get(identity, identity)]
    require(any(p['id'].split('/')[-1] == row['id'].split('/')[-1]
                for p in current['alternatives']), 'alternative: ' + identity)
    generated = current['generated']
    require(len(generated) == 1, 'ambiguous generated row: ' + identity)
    return generated[0]['code']


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ('coverage-dir', 'old-work', 'old-md', 'build-gcc', 'work', 'output', 'subreg-report'):
        ap.add_argument('--' + key, type=Path, required=True)
    a = ap.parse_args()
    a.work.mkdir()
    p = a.coverage_dir / 'prefix-v277'
    cc = p / 'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc) == CC_HASH, 'compiler identity')
    frozen = load(M / 'PDP6-GCC-BYTE-MEMORY-BOUNDED-20261207-V277.json')
    require(sha(M / 'PDP6-GCC-BYTE-MEMORY-BOUNDED-20261207-V277.json') == '58bbaf9d6f84129c8e7b9ce0414471fcd946331973f5c2528f6e043d9513cb28', 'v277 anchor')
    gen = a.build_gcc / 'insn-output.c'
    require(sha(gen) == frozen['generated']['insn-output.c'], 'generated table identity')
    inv = runpy.run_path(str(ROOT / 'tools/inventory-gcc-pdp6-md-v122.py'))
    md = a.coverage_dir / 'source-v277/pdp10/pdp10.md'
    require(sha(md) == frozen['source_delta']['pdp10-gcc/gcc/config/pdp10/pdp10.md']['new'], 'frozen MD identity')
    defs, _ = inv['inventory'](md, gen.read_text())
    definitions = {d['id']: d for d in defs}
    old_defs = {d['id']: d for d in load(a.old_md)['definitions']}
    old_inv = load(M / 'PDP6-GCC-SOURCE-INVENTORY-20261206-V230.json')
    # The original inventory itself is bound by the v230 final audit.
    final230 = load(M / 'PDP6-GCC-SOURCE-INVENTORY-FINAL-20261206-V230.json')
    require(sha(M / 'PDP6-GCC-SOURCE-INVENTORY-FINAL-20261206-V230.json') == 'f2c04e01ffe3abfa7782fcce1651396c671bcbbf7e2d78460692a57de33a2de9', 'v230 anchor')
    require(sha(M / 'PDP6-GCC-SOURCE-INVENTORY-20261206-V230.json') == final230['manifests']['PDP6-GCC-SOURCE-INVENTORY-20261206-V230.json'], 'v230 source manifest')
    require(sha(a.old_md) == old_inv['md_inventory_sha256'], 'original MD identity')
    artifact_hashes = {r['path']: r['sha256'] for r in (json.loads(line) for line in (a.coverage_dir / 'artifact-hashes-v279.jsonl').open())}

    def bind_artifact(path):
        require(sha(path) == artifact_hashes[str(path.relative_to(a.coverage_dir))], 'v279 artifact identity: ' + str(path))

    mapping = []
    for old_id, new_id in SUCCESSORS.items():
        old, new = old_defs[old_id], definitions[new_id]
        # The RTL shape preceding the condition is unchanged; code 424
        # additionally admits a disjoint-register alternative.
        left = old['source'].split('\n  ""\n', 1)[0]
        right = new['source'].split('\n  ""\n', 1)[0]
        require(left.replace('"=r"', '"=r,r"').replace('"0"', '"0,r"') == right
                if old_id.endswith('d9f577314529c049') else left == right,
                'successor RTL shape: ' + old_id)
        mapping.append({'old_id': old_id, 'new_id': new_id,
                        'old_sha256': old['sha256'], 'new_sha256': new['sha256'],
                        'old_code': old['generated'][0]['code'],
                        'new_code': new['generated'][0]['code'],
                        'qualification_complete': False})
    env = dict(os.environ, PDP10_PREFIX=str(p), TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
    for key in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH', 'SIMH_PDP6'):
        env.pop(key, None)
    reports = {}
    for family, digest in ANCHORS.items():
        report = M / ('PDP6-GCC-STATIC-' + family.upper() + '-20261207-V261.json')
        require(sha(report) == digest, family + ' anchor')
        reports[family] = load(report)
    jobs = [(family, pr) for family, report in reports.items() for pr in report['profiles']]

    def task(job):
        family, pr = job
        name = pr['profile']
        old = a.old_work / (family + '-v261') / name
        observed = a.coverage_dir / 'strict' / family / name
        d = a.work / family / name
        d.mkdir(parents=True)
        result = {'family': family, 'profile': name, 'status': 'FAIL'}
        try:
            for filename, key in (('printer.gdb', 'script_sha256'), ('printer.s', 'printer_sha256'), ('probe.dobj', 'object_sha256'), ('gdb.log', 'log_sha256')):
                require(sha(old / filename) == pr[key], 'historical artifact ' + filename)
            s = (old / 'printer.gdb').read_text()
            line, rows = cases(s)
            changes = []
            for i, row in enumerate(rows):
                current = code_for(row, definitions)
                if current != row['code']:
                    changes.append([i, row['id'], row['code'], current])
                    row['code'] = current
            if family == 'control':
                require(len(changes) == 8, 'control remap count')
                # Preserve all original operands, guards and oracle words.
                (d / 'printer.gdb').write_text(s.replace(line, 'cases=' + repr(rows), 1))
                (d / 'seed.c').write_bytes((old / 'seed.c').read_bytes())
                with (d / 'gdb.log').open('wb') as log:
                    subprocess.run(['gdb', '-nx', '-batch', '-x', 'printer.gdb', cc], cwd=d, env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=360)
                log = (d / 'gdb.log').read_text()
                require('exited normally' in log and 'PRINT_DONE %d\n' % len(rows) in log, 'control completion')
                marks = [tuple(map(int, x.split()[1:])) for x in log.splitlines() if x.startswith('PRINT ')]
                require(marks == [(i, r['code'], r['alt']) for i, r in enumerate(rows)], 'control markers')
                require(sha(d / 'seed.s') == pr['seed_sha256'], 'seed identity')
                require(sha(d / 'printer.s') == pr['printer_sha256'], 'control printer identity')
                # Exact payload and exact local label/literal wrapper.
                (d / 'assembled.s').write_bytes((old / 'assembled.s').read_bytes())
                subprocess.run([p / 'bin/das', '-c', '-o', d / 'probe.dobj', d / 'assembled.s'], env=env, check=True, timeout=60)
                require(sha(d / 'probe.dobj') == pr['object_sha256'], 'control object identity')
                result.update(status='PASS_REMAP', cases=len(rows), remaps=changes, object_sha256=sha(d / 'probe.dobj'), printer_sha256=sha(d / 'printer.s'), log_sha256=sha(d / 'gdb.log'))
            else:
                require(not changes, 'unexpected code drift in ' + family)
                for filename in ('printer.gdb', 'printer.s', 'gdb.log'):
                    bind_artifact(observed / filename)
                require(sha(observed / 'printer.gdb') == pr['script_sha256'], 'replay script identity')
                log = (observed / 'gdb.log').read_text()
                require('exited normally' in log and 'PRINT_DONE %d\n' % len(rows) in log, 'prior replay completion')
                before = (old / 'printer.s').read_text().splitlines()
                after = (observed / 'printer.s').read_text().splitlines()
                strip = lambda line: line.split(';', 1)[0].strip()
                if family == 'count':
                    require([strip(x) for x in before] == [strip(x) for x in after], 'non-comment count delta')
                    bind_artifact(a.coverage_dir / 'strict-objects/count' / name / 'probe.dobj')
                    require(sha(a.coverage_dir / 'strict-objects/count' / name / 'probe.dobj') == pr['object_sha256'], 'count object identity')
                    result.update(status='PASS_COMMENT_ONLY', cases=len(rows), changed_lines=sum(x != y for x, y in zip(before, after)))
                else:
                    # Code 427 reads an 18-bit zero extraction into the
                    # low half; its high half is zero. Retain the read.
                    expected = []
                    changed = 0
                    for line in before:
                        if '(subreg:HI (zero_extr:SI ' in line and line.strip().startswith('hrrz '):
                            ac, operand = strip(line).split(None, 1)[1].split(',', 1)
                            expected.extend(['move ' + ac + ',' + operand, 'setz ' + ac + ','])
                            changed += 1
                        else:
                            expected.append(strip(line))
                    require(changed == 36 and expected == [strip(x) for x in after], 'unexpected logic delta')
                    require(sum(r['code'] == 427 for r in rows) == changed, 'logic case identity')
                    result.update(status='PASS_KNOWN_V265_REPAIR', cases=len(rows), changed_cases=changed, printer_sha256=sha(observed / 'printer.s'))
        except Exception as exc:
            result['error'] = str(exc)
        print(family, name, result['status'], result.get('error', ''), flush=True)
        return result

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(task, jobs))
    sub = load(a.subreg_report)
    require(sub['cc1_sha256'] == CC_HASH and sub['completed_guests'] == sub['planned_guests'] == 32 and not sub['errors'] and all(g['status'] == 'pass' for g in sub['guests']), 'v265 focused replay')
    require(sha(cc) == CC_HASH, 'compiler drift')
    out = {'schema': 'gcc-pdp6-coverage-small-v280', 'cc1_sha256': CC_HASH, 'tool_sha256': sha(__file__), 'generated_sha256': sha(gen), 'source_mappings': mapping, 'parent_artifact_index_sha256': sha(a.coverage_dir / 'artifact-hashes-v279.jsonl'), 'profiles': results, 'subreg_report_sha256': sha(a.subreg_report), 'source_complete': False, 'deployment_ready': False}
    with a.output.open('x') as stream:
        json.dump(out, stream, indent=2, sort_keys=True)
        stream.write('\n')
    require(all(r['status'].startswith('PASS_') for r in results), 'profile failures retained in output')


if __name__ == '__main__':
    main()
