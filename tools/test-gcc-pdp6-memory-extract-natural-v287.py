#!/usr/bin/env python3
"""Replay v279 natural cells after sharing memory extraction length selection.

Reassemble and independently link every cell; execute both PDP-6 models.
Re-measure the 24 original trace cells and retain every failure.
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

ROOT = Path(__file__).resolve().parents[1]
LIB = Path('lib/gcc-lib/pdp10-dec-none/3.2')
CC_HASH = '20dde6e79feda5cbcbd9f182c45021613b4f5cb074261b43e2a5e0891470fc75'
OLD_HASH = '373ce37d744683358c829ed65e847c7709f3f48d3f9839d9705e3b9706fa3f4e'
V = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-length-rebind-v283.py'))
T = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-narrow-address-v258.py'))
C, O, guest = T['C'], T['O'], T['guest']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return json.loads(Path(path).read_text())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ('coverage-dir', 'baseline-work', 'baseline-report', 'prefix', 'work', 'output'):
        ap.add_argument('--' + key, type=Path, required=True)
    ap.add_argument('--jobs', type=int, default=4)
    a = ap.parse_args()
    a.work.mkdir()
    w = a.coverage_dir
    oldprefix = w / 'prefix-v277'
    cc = a.prefix / LIB / 'cc1'
    require(sha(cc) == CC_HASH and sha(oldprefix / LIB / 'cc1') == OLD_HASH, 'compiler identities')
    for p in oldprefix.rglob('*'):
        if p.is_file() and p.relative_to(oldprefix) != LIB / 'cc1':
            require(sha(p) == sha(a.prefix / p.relative_to(oldprefix)), 'tool/runtime drift: ' + str(p))
    manifest = ROOT / 'manifests/PDP6-GCC-LENGTH-REBIND-20261207-V283.json'
    require(sha(manifest) == '57ee6eb3630f7d019281f6832866a921f423e4ca717a7dedbe92b44850981026', 'v283 manifest')
    require(sha(a.baseline_report) == load(manifest)['report_sha256'], 'v283 report')
    baseline = load(a.baseline_report)
    traces = {r['id']: r for r in baseline['profiles']}
    index = {x['path']: x['sha256'] for x in (json.loads(l) for l in (w / 'artifact-hashes-v279.jsonl').open())}

    def bind(p):
        require(sha(p) == index[str(p.relative_to(w))], 'v279 artifact identity: ' + str(p))

    natural = {}
    dirs = {}
    for folder, report in (('natural', 'natural-results-v279.json'),
                           ('natural-retry', 'natural-retry-results-v279.json'),
                           ('natural-retry2', 'natural-retry2-results-v279.json')):
        bind(w / report)
        for r in load(w / report):
            natural[r['id']] = r
        for p in (w / folder).glob('*/result.json'):
            r = load(p)
            dirs[r['id']] = (r, p.parent)
    require(len(natural) == 68 and all(r['status'] == 'PASS_BOUNDED_EXECUTION' for r in natural.values()), 'baseline extent')
    env = dict(os.environ, PDP10_PREFIX=str(a.prefix), TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
    for key in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH', 'SIMH_PDP6', 'DAS_SCRATCH'):
        env.pop(key, None)

    def task(item):
        identity, original = item
        name = identity.split(':', 1)[1]
        d = a.work / name
        d.mkdir()
        result = dict(id=identity, status='FAIL')
        try:
            r, old = dirs[identity]
            require(r == original, 'natural result identity')
            for n in ('result.json', 'oracle.c', 'oracle.s', 'compile.command.json', 'link.command.json',
                      '0.dobj', '1.dobj', '2.dobj', '3.dobj'):
                bind(old / n)
            (d / 'oracle.c').write_bytes((old / 'oracle.c').read_bytes())

            def run(args, log, timeout):
                with (d / log).open('wb') as f:
                    subprocess.run(list(map(str, args)), cwd=d, env=env, stdout=f,
                                   stderr=subprocess.STDOUT, check=True, timeout=timeout)

            def rebase(arg):
                return str(arg).replace(str(oldprefix), str(a.prefix)).replace(str(old), str(d))

            run([rebase(x) for x in load(old / 'compile.command.json')['command']], 'compile.log', 60)
            plain = sha(d / 'oracle.s')
            if identity in traces:
                tr = traces[identity]
                before = a.baseline_work / name
                for n, k in (('trace.log','log_sha256'), ('boundaries.json','boundary_sha256')):
                    require(sha(before / n) == tr[k], 'v283 trace identity')
                script = (before / 'trace.gdb').read_text().replace(str(oldprefix), str(a.prefix))
                (d / 'trace.gdb').write_text(script)
                run(['gdb', '-nx', '-batch', '-x', 'trace.gdb', cc], 'trace.log', 240)
                require('exited normally' in (d / 'trace.log').read_text(), 'trace incomplete')
                require(sha(d / 'oracle.s') == plain, 'trace changed output')
                rows = V['trace'](d)
                (d / 'boundaries.json').write_text(json.dumps(rows, sort_keys=True) + '\n')
                groups = Counter((q['code'], q['final_length'], q['emitted']) for q in rows if q['final_length'] != q['emitted'])
                result.update(calls=len(rows), mismatches=sum(groups.values()),
                              under=sum(q['final_length'] < q['emitted'] for q in rows),
                              late_extensions=sum(q['code'] in (59,205,206,207,209,211,212) and not q['emitted'] for q in rows),
                              groups=[dict(code=c,length=l,emitted=e,count=n) for (c,l,e),n in sorted(groups.items())],
                              boundary_sha256=sha(d/'boundaries.json'))
            for n in ('0.dobj','2.dobj','3.dobj'):
                (d/n).write_bytes((old/n).read_bytes())
            run([a.prefix/'bin/das','-c','-o',d/'1.dobj',d/'oracle.s'], 'assemble.log',60)
            run([rebase(x) for x in load(old/'link.command.json')['command']], 'link.log',60)
            bits = int(original['bits'])
            raw = 'raw72/' if bits == 72 else ''
            keys = (raw+'freestanding/libp10c-v2.a',
                    ('pdp6/' if original['arch']=='pdp6' else '')+raw+'libgcc.a')
            objs = [d/('%d.dobj'%i) for i in range(4)]
            addr, link = C['replay'](objs,{n:O['archive'](a.prefix/LIB/n) for n in keys},d,(),False)
            logs = guest(a.prefix/'bin', d, addr, env, (0,0), False)
            before = O['object_data'](O['words'](old/'1.dobj'))
            after = O['object_data'](O['words'](d/'1.dobj'))
            result.update(status='PASS', old_words=len(before['text']), new_words=len(after['text']),
                          old_object_sha256=sha(old/'1.dobj'), object_sha256=sha(d/'1.dobj'),
                          assembly_sha256=plain, link=link, **logs)
        except Exception as exc:
            result['error']=str(exc)
        (d/'result.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
        print(name,result['status'],result.get('mismatches',''),result.get('error',''),flush=True)
        return result

    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        results=list(pool.map(task,natural.items()))
    report=dict(schema='gcc-pdp6-memory-extract-natural-v287',cc1_sha256=CC_HASH,script_sha256=sha(__file__),
                parent_sha256=sha(manifest),profiles=results,source_complete=False,deployment_ready=False)
    report['passed']=sum(r['status']=='PASS' for r in results)
    report['guest_runs']=2*report['passed']
    report['changed_objects']=sum(r.get('old_object_sha256')!=r.get('object_sha256') for r in results if r['status']=='PASS')
    for k in ('calls','mismatches','under','late_extensions','old_words','new_words'):
        report[k]=sum(r.get(k,0) for r in results)
    with a.output.open('x') as out:
        json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print({k:v for k,v in report.items() if isinstance(v,int)},flush=True)
    require(report['passed']==68,'failed cells retained')
    require(report['late_extensions']==0,'late extension elisions remain')
    require(report['under']==0,'length underestimate')
    require(report['changed_objects']==0,'object delta')
    require(report['calls']==12492 and report['mismatches']==0,'remaining trace extent')
    require(not any(g['code'] in (30,83,84,85,125) for r in results for g in r.get('groups',[])), 'extraction/movdi discrepancy')
    require(sha(cc)==CC_HASH,'compiler drift')


if __name__=='__main__':
    main()
