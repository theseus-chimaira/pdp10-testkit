#!/usr/bin/env python3
"""Incremental qualification after the v353 pointer-size optimization.

Compare the clean compiler with the private experimental compiler and
v348 natural root objects. Preserve classification. Reuse an existing
result only for exact image/map and model identity; independently link
and execute changed roots. Report new form keys, not classifications.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import traceback

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
V = runpy.run_path(str(ROOT / 'tools/compare-gcc-pdp6-installed-v325.py'))
F = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-floating-rebind-v219.py'))
B = runpy.run_path(str(ROOT / 'tools/run-gcc-pdp6-phase-g-batch-v335.py'))
O, C, require, run = (V[k] for k in ('O', 'C', 'require', 'run'))
T = F['T']
LIB = Path(V['LIB'])
SHA353 = '0c04aa85ef9f7dc22ee98f3c79bda87f16604a5c7e6014f4453b1fa88a4774f8'
ANCHORS = {
    'PDP6-GCC-PHASE-G-POINTER-SIZE-20261208-V353.json': '8f4f0f01a912c1a85eb70ee0d18b2cf42e345f209ca0c76c5625d1d4063cd35d',
    'PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json': '09100713f01779bcf3957eac764445de827ed6cc250bba1d71da006c7bc6f41c',
    'PDP6-GCC-PHASE-G-NATURAL-PRODUCER-20261208-V346.json': 'f808b2ce33370a20db58fb7efcbb9c3775c4e92712a24793d09085f78632f2a4',
    'PDP6-GCC-PHASE-G-RUNTIME-FORMS-20261208-V345.json': '24cb346b968a3acdadb681fda9da79891c56e62c8803f292f778a9291301a085',
    'PDP6-GCC-INSTALL-CANDIDATE-20261208-V325.json': '328a278236ba5a546cb802e238677745be1e5374557663b6cbdb92534a779b38',
    'PDP6-GCC-IMAGE-FORMS-20261207-V261.json': '2ad25249f29c05abe54aff65fccb2a2838b5dcaf1473f043095a472b19504445',
    'PDP6-GCC-PHASE-G-RUNTIME-LINKED-PRICE-20261208-V347.json': '68494d03e71e11af80cf9e895ba58e832853ad341394992a0c47cb634e68eb09',
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ('prefix', 'clean', 'experimental', 'work', 'output'):
        p.add_argument('--' + k, type=Path, required=True)
    a = p.parse_args()
    prefix, clean, exp, w = (x.resolve() for x in (a.prefix, a.clean, a.experimental, a.work))
    w.mkdir()

    def load(f, h):
        require(sha(f) == h, 'anchor ' + str(f))
        return json.loads(Path(f).read_text())

    v353, old, prod, rt, v325, forms, price = [load(M / n, h) for n, h in ANCHORS.items()]
    require(v353['candidate_cc1_sha256'] == SHA353, 'experimental identity')
    require((clean.parent / 'stage').read_text().strip() == 'COMPLETE', 'clean build not completed')
    cleancc = sha(clean / LIB / 'cc1')
    require(cleancc == sha(clean.parent / 'build-v354/gcc/cc1'), 'clean build identity')
    require(sha(clean.parent / 'source-v354/gcc/config/pdp10/pdp10.c') == v353['candidate_source_sha256'], 'clean backend identity')
    nw, pw = Path(old['work']), Path(prod['work'])
    rows = load(nw / 'linked.json', old['reports']['linked.json'])['rows']
    outcomes = {r['cell']: r for r in load(nw / 'guests.json', old['reports']['guests.json'])['rows']}
    previous = {r['cell']: r['candidate'] for r in load(Path(v325['private_work']) / 'compare-v325.json', v325['reports']['compare-v325.json'])['rows']}
    producer = {r['cell']: r for r in load(pw / 'result.json', prod['report_sha256'])['rows']}
    require(len(rows) == len(outcomes) == len(previous) == len(producer) == 924, 'cell extent')
    trace = Path(rt['work']) / 'audit/das-trace-v345'
    require(sha(trace) == rt['trace_binary_sha256'], 'DAS observer')
    known = {tuple(r['form']) for r in forms['forms']} | {tuple(r['form']) for r in old['form_joins']} | {tuple(r['form']) for r in price['form_joins']}
    support = {str(f): sha(f) for d in (ROOT / 'support/gcc', ROOT / 'support/common') for f in d.rglob('*') if f.is_file()}
    support.update({str(ROOT / 'support' / f): sha(ROOT / 'support' / f) for f in ('crt0-upstream-v1.s', 'abort-v1.s')})

    def bind():
        for k, h in v353['tool_sha256'].items():
            require(all(sha(x / 'bin' / k) == h for x in (prefix, clean, exp)), 'tool identity ' + k)
        for k, h in v353['installed_sha256'].items():
            require(sha(prefix / k) == h, 'installed drift ' + k)
            require(sha(clean / k) == (cleancc if k.endswith('/cc1') else h), 'clean identity ' + k)
            require(sha(exp / k) == (SHA353 if k.endswith('/cc1') else h), 'experimental identity ' + k)
        for f, h in support.items():
            require(sha(f) == h, 'support drift ' + f)
        require(sha(trace) == rt['trace_binary_sha256'], 'observer drift')

    bind()
    envs = {}
    selections = {}
    for label, pfx in (('clean', clean), ('experimental', exp)):
        e = dict(os.environ, PDP10_PREFIX=str(pfx), TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
        for k in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH', 'SIMH_PDP6', 'DAS_SCRATCH', 'P10_AAP_INTERLEAVE_V1', 'CPATH', 'C_INCLUDE_PATH'):
            e.pop(k, None)
        envs[label] = e
        driver = pfx / 'bin/pdp10-dec-none-gcc'
        require(Path(subprocess.check_output([driver, '-print-prog-name=cc1'], env=e, text=True).strip()).resolve() == (pfx / LIB / 'cc1').resolve(), 'driver selection ' + label)
        for arch in ('base', 'pdp6'):
            for bits in (71, 72):
                raw = 'raw72/' if bits == 72 else ''
                keys = [raw + 'freestanding/libp10c-v2.a', ('pdp6/' if arch == 'pdp6' else '') + raw + 'libgcc.a']
                libgcc = Path(subprocess.check_output([driver, '-march=' + arch, '-mlong-long-%dbit' % bits, '-print-libgcc-file-name'], env=e, text=True).strip()).resolve()
                require(libgcc == (pfx / LIB / keys[1]).resolve(), 'libgcc selection')
                selections[arch, bits] = keys
    archives = {k: O['archive'](clean / LIB / k) for k in set(k for ks in selections.values() for k in ks)}
    for name, f in (('crt', 'crt0-upstream-v1.s'), ('abort', 'abort-v1.s')):
        run([clean / 'bin/das', '-F', '-C', '-O', w / (name + '.dobj'), ROOT / 'support' / f], w / (name + '.log'), w, envs['clean'])
    startup = [w / 'crt.dobj', w / 'abort.dobj']
    vwork = Path(v325['private_work'])
    for n in ('crt.dobj', 'abort.dobj'):
        require(sha(w / n) == sha(vwork / 'compare-v325/candidate' / n), 'startup identity ' + n)
    state = dict(state='RUNNING', planned=924, completed=0, passed=0, failed=0, changed_roots=0, fresh_images=0, pid=os.getpid())
    B['atomic_json'](w / 'status.json', state)

    def task(x):
        n = x['cell']
        d = w / n
        d.mkdir()
        r = dict(cell=n, status='FAIL')
        try:
            q = outcomes[n]
            prior = previous[n]
            ref = nw / 'audit' / n
            src = pw / n / 'oracle.c'
            require(sha(src) == x['source_sha256'] == producer[n]['source_sha256'], 'source identity')
            require(sha(ref / 'oracle.dobj') == x['object_sha256'], 'baseline root')
            require(all(sha(ref / f) == x[k] == q[k] for f, k in [('guest.dxr', 'image_sha256'), ('guest.map', 'map_sha256')]), 'baseline image/map')
            art = nw / 'guests' / n if q['status'] == 'FRESH_PASS' else Path(prior['artifact'])
            require(q['status'] in ('FRESH_PASS', 'IDENTICAL'), 'prior result')
            logs = [q['aap_log_sha256'], q['simh_log_sha256']] if q['status'] == 'FRESH_PASS' else q['logs']
            require(all(sha(art / f) == x[k] for f, k in [('guest.dxr', 'image_sha256'), ('guest.map', 'map_sha256')]), 'executed baseline image')
            addr = {s: int(v, 8) for s, v in (l.split() for l in (ref / 'guest.map').read_text().splitlines())}
            verified = C['verify_logs'](art, addr, 0)
            require(logs == [verified[k] for k in ('aap_log_sha256', 'simh_log_sha256')], 'baseline logs')
            require(int((art / 'aap.log').read_text().splitlines()[0].split()[-1]) == q['steps'], 'baseline steps')
            (d / 'oracle.c').write_bytes(src.read_bytes())
            args = ['-march=' + x['arch'], '-mlong-long-%dbit' % x['bits'], '-' + x['opt'], '-std=c99', '-fno-builtin', '-fno-common', '-ffreestanding', '-I' + str(ROOT / 'support/gcc'), '-I' + str(ROOT / 'support/common'), '-S', 'oracle.c']
            for label, pfx in (('clean', clean), ('experimental', exp)):
                run([pfx / 'bin/pdp10-dec-none-gcc', *args, '-o', label + '.s'], d / (label + '.log'), d, envs[label])
            require(sha(d / 'clean.s') == sha(d / 'experimental.s'), 'clean/experimental assembly differs')
            run([trace, '-B', '-F', '-C', '-o', 'oracle.dobj', 'clean.s'], d / 'trace.log', d, envs['clean'])
            # Independently confirm that the observer has not changed encoding.
            run([clean / 'bin/das', '-B', '-F', '-C', '-o', 'plain.dobj', 'clean.s'], d / 'assemble.log', d, envs['clean'])
            require(sha(d / 'oracle.dobj') == sha(d / 'plain.dobj'), 'observer encoding differs')
            new = sha(d / 'oracle.dobj')
            o = O['object_data'](O['words'](d / 'oracle.dobj'))
            kinds, rewrites = T['trace'](d / 'trace.log', o['text'] + o['data'])
            require('I' not in kinds[len(o['text']):], 'instruction in data')
            r.update(source_sha256=sha(src), assembly_sha256=sha(d / 'clean.s'), object_sha256=new, trace_sha256=sha(d / 'trace.log'), old_object_sha256=x['object_sha256'], root_changed=new != x['object_sha256'], old_steps=q['steps'], old_image_words=x['image_words'], old_image_sha256=x['image_sha256'], old_map_sha256=x['map_sha256'])
            if new == x['object_sha256']:
                r.update(status='RETAINED', image_sha256=x['image_sha256'], map_sha256=x['map_sha256'], image_words=x['image_words'], steps=q['steps'], logs=verified, prior_artifact=str(art), unknown_forms=[], form_delta=[])
                return r
            keys = selections[x['arch'], x['bits']]
            roots = [startup[0], d / 'oracle.dobj', startup[1]]
            arcs = {k: archives[k] for k in keys}
            run([clean / 'bin/dlink', '--integer-abi=%d' % x['bits'], '-b', '1000', '-o', d / 'guest.dxr', '-M', d / 'guest.map', *roots, *[clean / LIB / k for k in keys]], d / 'link.log', d, envs['clean'])
            addr, link = C['replay'](roots, arcs, d, (), False)
            objs, sel, defs = O['resolve']([O['object_data'](O['words'](f)) for f in roots], arcs)
            tw, dw, bw, _, image = O['replay_image'](objs, defs, 0o1000)
            start = len(objs[0]['text'])
            current = F['form_counts'](o, kinds[:len(o['text'])], image[start:start + len(o['text'])], True)
            oldforms = Counter({tuple(f): c for f, c in x['forms']})
            r.update(**link, image_words=[tw, dw, bw], form_delta=F['pairs'](current - oldforms), removed_forms=F['pairs'](oldforms - current), unknown_forms=F['pairs'](Counter({f: c for f, c in current.items() if f not in known})))
            if link['image_sha256'] == x['image_sha256'] and link['map_sha256'] == x['map_sha256']:
                r.update(status='RETAINED_CHANGED_ROOT', steps=q['steps'], logs=verified, prior_artifact=str(art))
            else:
                logs = C['execute'](clean / 'bin', d, d / 'guest.dxr', addr, envs['clean'], False)
                r.update(status='FRESH_PASS', steps=int((d / 'aap.log').read_text().splitlines()[0].split()[-1]), logs=logs)
        except Exception as e:
            r.update(status='FAIL', error=str(e), traceback=traceback.format_exc())
        return r

    result = []
    with (w / 'progress.jsonl').open('x') as out, ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(task, rows):
            result.append(r)
            out.write(json.dumps(r, sort_keys=True) + '\n')
            out.flush()
            state.update(completed=len(result), passed=sum(x['status'] != 'FAIL' for x in result), failed=sum(x['status'] == 'FAIL' for x in result), changed_roots=sum(x.get('root_changed', False) for x in result), fresh_images=sum(x['status'] == 'FRESH_PASS' for x in result))
            B['atomic_json'](w / 'status.json', state)
            if len(result) % 25 == 0 or r['status'] == 'FAIL':
                print(state, r.get('error', ''), flush=True)
    bind()
    good = [r for r in result if r['status'] != 'FAIL']
    counts = dict(Counter(r['status'] for r in result))
    unknown = {tuple(f) for r in good for f, c in r['unknown_forms']}
    report = dict(schema='gcc-pdp6-natural-delta-v354', parent_sha256=ANCHORS, script_sha256=sha(__file__), clean_cc1_sha256=cleancc, experimental_cc1_sha256=SHA353, support_sha256=support, installed_sha256=v353['installed_sha256'], tool_sha256=v353['tool_sha256'], rows=result, counts=counts, changed_roots=state['changed_roots'], fresh_model_runs=2*state['fresh_images'], retained_model_runs=2*(len(good)-state['fresh_images']), resident_delta=sum(sum(r['image_words'])-sum(r['old_image_words']) for r in good), steps_delta=sum(r['steps']-r['old_steps'] for r in good), larger_cells=sum(sum(r['image_words'])>sum(r['old_image_words']) for r in good), slower_cells=sum(r['steps']>r['old_steps'] for r in good), unknown_forms=[list(f) for f in sorted(unknown)], classification_changed=False, full_qualification_complete=False)
    with a.output.open('x') as f:
        json.dump(report, f, sort_keys=True, indent=2)
        f.write('\n')
    state.update(state='COMPLETE' if len(good)==924 else 'REVIEW_REQUIRED', report_sha256=sha(a.output), counts=counts, unknown_forms=len(unknown))
    B['atomic_json'](w / 'status.json', state)
    print(state, flush=True)
    require(len(good)==924, 'natural delta failures')


if __name__ == '__main__':
    main()
