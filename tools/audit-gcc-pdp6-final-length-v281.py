#!/usr/bin/env python3
"""Re-measure v279 natural printer boundaries after branch shortening.

The GCC default length is an upper bound for variable-length branches,
not the finalized length. Preserve exact original source, output and
per-instruction boundaries; classify both measurements separately.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

CC_HASH = '373ce37d744683358c829ed65e847c7709f3f48d3f9839d9705e3b9706fa3f4e'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ('coverage-dir', 'work', 'output'):
        ap.add_argument('--' + key, type=Path, required=True)
    ap.add_argument('--jobs', type=int, default=4)
    a = ap.parse_args()
    a.work.mkdir()
    w = a.coverage_dir
    cc = w / 'prefix-v277/lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc) == CC_HASH, 'frozen compiler')
    hashes = {x['path']: x['sha256'] for x in (json.loads(l) for l in (w / 'artifact-hashes-v279.jsonl').open())}

    def bind(p):
        require(sha(p) == hashes[str(p.relative_to(w))], 'v279 artifact identity ' + str(p))

    natural = {}
    directories = {}
    for folder, report in (('natural', 'natural-results-v279.json'), ('natural-retry', 'natural-retry-results-v279.json'), ('natural-retry2', 'natural-retry2-results-v279.json')):
        bind(w / report)
        for r in load(w / report):
            natural[r['id']] = r
        for f in (w / folder).glob('*/result.json'):
            r = load(f)
            directories[r['id']] = (r, f.parent)
    selected = []
    for identity, r in natural.items():
        if identity not in directories:
            continue
        old, d = directories[identity]
        if old == r and r.get('trace_completed') and r.get('trace_output_identical') and (d / 'printer-boundaries.json').exists():
            selected.append((identity, d))
    require(len(selected) == 24, 'expected trace extent')
    env = dict(os.environ, PDP10_PREFIX=str(w / 'prefix-v277'), TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
    for key in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH', 'SIMH_PDP6'):
        env.pop(key, None)

    def task(pair):
        identity, old = pair
        d = a.work / old.name
        d.mkdir()
        result = {'id': identity, 'status': 'FAIL'}
        try:
            for name in ('oracle.c', 'oracle.s', 'plain.s', 'trace.gdb', 'printer-boundaries.json', 'result.json'):
                bind(old / name)
            prior = load(old / 'printer-boundaries.json')
            require(sha(old / 'oracle.s') == sha(old / 'plain.s'), 'original exact output')
            (d / 'oracle.c').write_bytes((old / 'oracle.c').read_bytes())
            run = next(l for l in (old / 'trace.gdb').read_text().splitlines() if l.startswith('run '))
            script = r'''set pagination off
set confirm off
break final.c:2604
commands
silent
printf "START %d %d %ld %d %d %d %d\n", insn->fld[0].rtint, insn_code_number, (long)ftell(asm_out_file), (int)insn_default_length(insn), (int)get_attr_length(insn), (int)insn_variable_length_p(insn), which_alternative
continue
end
break final.c:2683
commands
silent
printf "END %d %d %ld\n", insn->fld[0].rtint, insn_code_number, (long)ftell(asm_out_file)
continue
end
''' + run + '\n'
            (d / 'trace.gdb').write_text(script)
            with (d / 'trace.log').open('wb') as log:
                subprocess.run(['gdb', '-nx', '-batch', '-x', 'trace.gdb', cc], cwd=d, env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=180)
            log = (d / 'trace.log').read_text()
            require('exited normally' in log, 'trace completion')
            require(sha(d / 'oracle.s') == sha(old / 'plain.s'), 'trace changed assembly')
            asm = (d / 'oracle.s').read_bytes()
            rows = []
            start = None
            for line in log.splitlines():
                if line.startswith('START '):
                    start = list(map(int, line.split()[1:]))
                elif line.startswith('END ') and start:
                    end = list(map(int, line.split()[1:]))
                    if start[:2] == end[:2]:
                        seq = asm[start[2]:end[2]].decode()
                        inst = [l.split(';', 1)[0].strip() for l in seq.splitlines() if re.match(r'^\s*[A-Za-z][A-Za-z0-9]*\s', l)]
                        rows.append({'uid': start[0], 'code': start[1], 'length': start[3], 'final_length': start[4], 'variable': start[5], 'alternative': start[6], 'emitted': len(inst), 'instructions': inst})
                    start = None
            require([{k: r[k] for k in ('uid', 'code', 'length', 'emitted', 'instructions')} for r in rows] == prior, 'original default trace differs')
            (d / 'boundaries.json').write_text(json.dumps(rows, indent=2, sort_keys=True) + '\n')
            result.update(status='PASS', calls=len(rows), default_mismatches=sum(r['length'] != r['emitted'] for r in rows), final_mismatches=sum(r['final_length'] != r['emitted'] for r in rows), boundary_sha256=sha(d / 'boundaries.json'), asm_sha256=sha(d / 'oracle.s'), log_sha256=sha(d / 'trace.log'))
        except Exception as exc:
            result['error'] = str(exc)
        print(identity, result['status'], result.get('final_mismatches', result.get('error')), flush=True)
        return result

    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        results = list(pool.map(task, selected))
    groups = Counter()
    for (identity, old), result in zip(selected, results):
        if result['status'] != 'PASS':
            continue
        for r in load(a.work / old.name / 'boundaries.json'):
            if r['length'] != r['emitted'] or r['final_length'] != r['emitted']:
                groups[(r['code'], r['length'], r['final_length'], r['emitted'], r['variable'])] += 1
    require(sha(cc) == CC_HASH, 'compiler drift')
    report = {'schema': 'gcc-pdp6-final-length-v281', 'cc1_sha256': CC_HASH, 'script_sha256': sha(__file__), 'parent_artifact_index_sha256': sha(w / 'artifact-hashes-v279.jsonl'), 'profiles': results, 'groups': [{'code': c, 'default_length': b, 'final_length': f, 'emitted': e, 'variable': v, 'count': n} for (c,b,f,e,v), n in sorted(groups.items())], 'source_complete': False, 'deployment_ready': False}
    for field in ('calls', 'default_mismatches', 'final_mismatches'):
        report[field] = sum(r.get(field, 0) for r in results)
    with a.output.open('x') as out:
        json.dump(report, out, indent=2, sort_keys=True)
        out.write('\n')
    require(all(r['status'] == 'PASS' for r in results), 'incomplete replay')
    require(report['calls'] == 12576 and report['default_mismatches'] == 1078, 'original extent')
    print('PASS', report['calls'], 'calls;', report['default_mismatches'], 'default;', report['final_mismatches'], 'final length differences', flush=True)


if __name__ == '__main__':
    main()
