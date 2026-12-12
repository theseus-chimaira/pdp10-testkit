#!/usr/bin/env python3
"""Rebind existing halfword proofs and ordered request witnesses.

Preserve the historical classification and proof domain. Only replay
current recognition/encoding, exact links, and the bounded request trace.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
R = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-halfword-requests-v257.py'))
V = R['V']
G = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
C = G['C']
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
require = G['require']


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('prefix', 'work', 'output'):
        p.add_argument('--' + key, type=Path, required=True)
    a = p.parse_args()
    prefix, w = a.prefix.resolve(), a.work.resolve()
    w.mkdir()
    bin = prefix / 'bin'
    cc = prefix / 'lib/gcc-lib/pdp10-dec-none/3.2/cc1'

    def load(f, h):
        require(sha(f) == h, 'anchor ' + str(f))
        return json.loads(f.read_text())

    live = load(M / 'PDP6-GCC-PHASE-G-HOST-LINK-20261208-V338.json', 'dc50a1f3894578bd0e2ead0a2f202033f033afa1316b64b972930498b784a654')

    # A separately qualified MRES-only linker superseded v338 during
    # this audit. Preserve the prior classification and verify its
    # successor installation, source and exact rebind reports.
    v124 = Path.home() / 'tmp/dlink-install-v124.Bnb9Dc'
    ext = load(v124 / 'install.json', '491f731a729f1cbb69c72518b2cc6f4d8762ceeeb65cfc5e776bbeed91b5d927')
    require(ext['old'] == live['tool_sha256']['dlink'] == sha(ext['backup']), 'v124 predecessor')
    require(sha(ROOT.parent / 'DAIMOS/tools/host/dlink.c') == ext['source_sha256'], 'v124 source')
    require(ext['new'] == sha(v124 / 'dlink-v124') == sha(bin / 'dlink'), 'v124 binary')
    previous = Path.home() / 'tmp/dlink-rebind-v124.BfWOrf'
    for key, name, count in (('rebind_sha256', 'rebind.json', 4092), ('historical_sha256', 'historical.json', 1308)):
        require(ext[key] == live['reports'][str(Path(live['work']) / name)], 'v124 prior evidence')
        retained = load(previous / name, ext[key]); require(retained['retained_model_runs'] == count, 'v124 retained results')
    matrix = load(Path.home() / 'tmp/dlink-mres-matrix-v124.5l467ihy/result.json', ext['matrix_sha256'])
    require(matrix['candidate_sha256'] == ext['new'] and matrix['dxr'] == 378 and matrix['mres_only'] == 126 and matrix['paired'] == 126 and matrix['negative'] == 9, 'v124 matrix')
    live['tool_sha256']['dlink'] = ext['new']

    def bind():
        for k, h in live['tool_sha256'].items():
            require(sha(bin / k) == h, 'tool drift ' + k)
        for k, h in live['installed_sha256'].items():
            require(sha(prefix / k) == h, 'installed drift ' + k)

    bind()
    parent = load(M / 'PDP6-GCC-SEMANTIC-LEDGER-FINAL-20261207-V257.json', '7b695f7565d6d486e603319a66c9665fed79d5609190dff9d90d834d91910e41')
    old = Path(parent['private_work'])
    proof = load(M / 'PDP6-GCC-BOOLEAN-HALFWORD-20261207-V257.json', '3da6bba5682c0c2aa7d10abab8ca3ba97cfb15e9a9b9af40420bf22af58938ed')
    req = load(M / 'PDP6-GCC-HALFWORD-REQUESTS-20261207-V257.json', '3d561dbb43f50978ff9eb855a4c3227339fb2470bfa58cbeed82a131d7c2429b')
    require(proof['script_sha256'] == sha(ROOT / 'tools/test-gcc-pdp6-boolean-halfword-v257.py') and req['script_sha256'] == sha(ROOT / 'tools/test-gcc-pdp6-halfword-requests-v257.py'), 'original scripts')
    inventory = load(Path.home() / 'tmp/gcc-phase-g-install-v333.1wHs0Pd0/inventory-v333.json', '5a9e6e0a0ddc5d393dba3d073b088399153519db3efcfc73806bf45c29e1e8f8')
    require(inventory['cc1_sha256'] == sha(cc), 'current inventory compiler')
    defs = {(g['code'], alt['index']): d for d in inventory['definitions'] for g in d.get('generated', []) for alt in d.get('alternatives', []) if (g['code'], alt['index']) in V['SPEC']}
    require(set(defs) == set(V['SPEC']) and len(defs) == 30, 'definition domain')
    for r in proof['proofs']:
        require(defs[r['code'], r['alternative']]['sha256'] == r['definition_sha256'], 'changed proof body')
    rows = V['cases'](defs)
    require(json.loads(json.dumps(rows)) == proof['rows'], 'operand/RTL domain changed')
    env = dict(os.environ, PDP10_PREFIX=str(prefix), TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
    for k in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH', 'DAS_SCRATCH', 'SIMH_PDP6'):
        env.pop(k, None)

    def run(cmd, log, cwd=None, extra=None):
        with log.open('wb') as f:
            subprocess.run(cmd, cwd=cwd, env=dict(env, **(extra or {})), stdout=f, stderr=subprocess.STDOUT, check=True, timeout=240)

    def printer(r):
        n = r['profile']; d = w / n; d.mkdir(); prior = old / 'halfword-r4-v257' / n
        for name, key in (('probe.gdb', 'script_sha256'), ('printer.s', 'printer_sha256'), ('seed.s', 'seed_sha256'), ('probe.dobj', 'object_sha256'), ('gdb.log', 'log_sha256')):
            require(sha(prior / name) == r[key], 'old printer ' + n + ' ' + name)
        for name in ('probe.gdb', 'seed.c'):
            shutil.copyfile(prior / name, d / name)
        run(['gdb', '-nx', '-batch', '-x', 'probe.gdb', cc], d / 'gdb.log', d)
        log = (d / 'gdb.log').read_text()
        require('DONE %d\n' % len(rows) in log and 'exited normally' in log, 'printer completion ' + n)
        actual = [tuple(map(int, l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
        require(actual == [(i, c['code'], c['alt'], 1) for i, c in enumerate(rows)], 'current recognizer/length ' + n)
        require(sha(d / 'printer.s') == r['printer_sha256'] == req['printer_sha256'][n], 'printer delta ' + n)
        arch, bits = n.split('-')
        run([cc, '-quiet', '-march=' + arch, '-mlong-long-%sbit' % bits, '-O2', 'seed.c', '-o', 'plain.s'], d / 'plain.log', d)
        require(sha(d / 'seed.s') == sha(d / 'plain.s'), 'seed affected by probe')
        s = d / 'wrapped.s'; s.write_text('.text\n' + (d / 'printer.s').read_text()); o = d / 'probe.dobj'
        run([bin / 'das', '-c', '-o', o, s], d / 'as.log')
        require(sha(o) == r['object_sha256'], 'encoded delta')
        return dict(profile=n, cases=len(rows), printer_sha256=sha(d / 'printer.s'), object_sha256=sha(o), log_sha256=sha(d / 'gdb.log'), seed_sha256=sha(d / 'seed.s'))

    with ThreadPoolExecutor(max_workers=2) as pool:
        profiles = list(pool.map(printer, proof['profiles']))
    print('PASS 4 printer profiles / 1096 records; 30 unchanged proofs', flush=True)
    ob = w / 'observer'; ob.mkdir(); exe, model = R['OBS']['observer'](ob)
    # The observer embeds its generated source path; a rebuild in a
    # versioned directory need not be byte-identical. Require all model
    # inputs and generated sources to be identical and execute fresh.
    for key in ('input_sha256', 'generated_cpu_sha256', 'adapter_sha256', 'model_id'):
        require(model[key] == req['observer'][key], 'observer source identity ' + key)
    require(sha(old / 'requests-v257/observer/pdp6-aap-watch-v202') == req['observer']['observer_sha256'], 'historical observer binary')
    # Bind each marked interval to the exact original generated oracle,
    # including the ordered expected read/write pulses and operand IDs.
    request_cases = {}
    for pr in profiles:
        n = pr['profile']; lines = (w / n / 'printer.s').read_text().splitlines()
        group, wanted, ids = R['groups_for'](defs, rows, lines)
        for i in range(0, len(group), 90):
            request_cases['%s-%03d' % (n, i // 90)] = (group[i:i+90], wanted[i:i+90], ids[i:i+90])
    require(len(request_cases) == len(req['guests']) == 8, 'request domain')

    def relink(j):
        domain, r = j; n = r['cell']; prior = old / ('halfword-r4-v257' if domain == 'semantic' else 'requests-v257') / n; d = w / domain / n; d.mkdir(parents=True)
        roots = [prior / ('%d.dobj' % i) for i in range(len(r['objects']))]
        require([sha(f) for f in roots] == r['objects'] and sha(prior / 'oracle.s') == r['source_sha256'], 'original roots ' + n)
        require(sha(prior / 'guest.dxr') == r['image_sha256'] and sha(prior / 'guest.map') == r['map_sha256'], 'old image/map ' + n)
        bits = r['profile'].split('-')[-1]
        run([bin / 'dlink', '--integer-abi=' + bits, '-b', '1000', '-o', d / 'guest.dxr', '-M', d / 'guest.map', *roots], d / 'link.log')
        addr, link = C['replay'](roots, {}, d, (), False)
        require(all(link[k] == r[k] for k in link), 'image/map delta ' + n)
        expected = r.get('expected', [0, 0])
        G['verify_logs'](prior, addr, ('aap.log', 'simh.log'), expected, [r['aap_log_sha256'], r['simh_log_sha256']])
        result = dict(domain=domain, cell=n, status='IDENTICAL', expected=expected, objects=r['objects'], **link)
        if domain == 'requests':
            group, wanted, ids = request_cases[n]
            require(wanted == r['groups'] and ids == r['ids'] and R['harness'](group) == (prior / 'oracle.s').read_text(), 'request oracle changed')
            require(sha(prior / 'watch.log') == r['watch_sha256'] and sha(prior / 'watch-negative.log') == r['negative_sha256'], 'old trace identity')
            require(R['inspect'](prior / 'watch.log', wanted) == wanted, 'old trace')
            request = d / 'batch-v196.txt'
            request.write_text('P10RUN_BATCH_V1\n%s\n1000\n1000\n100000000\n%s\n' % (d / 'guest.dxr', '\n'.join('%o' % addr[s] for s in ('__test_exit', 'fail_id'))))
            trace = d / 'watch.log'
            run([exe, request], trace, extra=dict(WATCH202_S='%o' % R['DATA'], WATCH202_P='%o' % (R['DATA']+16), WATCH202_M='%o' % R['MARK']))
            require(R['inspect'](trace, wanted) == wanted, 'current trace')
            text = trace.read_text(); line = 'WATCH202 %06o %d %d' % tuple(wanted[0][0]); pos = text.index(line, text.index('WATCH202 %06o ' % R['MARK']))
            neg = d / 'watch-negative.log'; neg.write_text(text[:pos] + ('WATCH202 %06o 1 0\n' % R['DATA']) + text[pos:])
            try:
                R['inspect'](neg, wanted)
            except ValueError:
                pass
            else:
                raise ValueError('extra read accepted')
            result.update(intervals=len(wanted), watch_sha256=sha(trace), negative_sha256=sha(neg), ids=ids, groups=wanted)
        return result

    jobs = [('semantic', r) for r in proof['guests']] + [('requests', r) for r in req['guests']]
    require(len(jobs) == 232, 'guest domain')
    with ThreadPoolExecutor(max_workers=4) as pool:
        guests = list(pool.map(relink, jobs))
    bind()
    report = dict(schema='gcc-pdp6-halfword-rebind-v339', script_sha256=sha(__file__), cc1_sha256=sha(cc), tool_sha256=live['tool_sha256'], proof_sha256=parent['manifests']['PDP6-GCC-BOOLEAN-HALFWORD-20261207-V257.json'], request_sha256=parent['manifests']['PDP6-GCC-HALFWORD-REQUESTS-20261207-V257.json'], proofs=proof['proofs'], profiles=profiles, guests=guests, observer=model, bit_checks=sum(r['checks'] for r in proof['proofs']), retained_model_runs=2*len(guests), retained_negative_runs=2*sum(r['expected'] != [0,0] for r in guests), retained_positive_checks=proof['positive_checks'], fresh_observer_runs=8, marked_intervals=sum(r.get('intervals',0) for r in guests), negative_controls=8, full_context_complete=False)
    require(report['marked_intervals'] == req['marked_intervals'] == 688, 'interval count')
    with a.output.open('x') as out:
        json.dump(report, out, sort_keys=True, indent=2); out.write('\n')
    print('PASS 232 exact guest links; 464 retained model results; 688 fresh request intervals', flush=True)


if __name__ == '__main__':
    main()
