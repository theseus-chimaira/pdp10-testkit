#!/usr/bin/env python3
"""Run bounded Phase G requalification stages as a standalone local job.

The job only creates evidence in its private work directory. It does
not change the compiler, installed libraries, or tracked status files.
Each stage records its own result, even if an earlier stage fails.
A changed installation or test script stops qualification immediately.
"""
import argparse
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'manifests/PDP6-GCC-PHASE-G-STATIC-20261208-V334.json'
MANIFEST_SHA = '49d7eaa72011fd8f1144a2745a8f5f06b8eeded7e60ebaf1231bc82b0cd020a5'
CC = 'de3b1fa515fba2cb970c81f70f114146caff54d8be6756fab378f320f58d7403'
DYNAMIC = ROOT / 'tools/audit-gcc-pdp6-dynamic-replay-v309.py'
COMBINED = ROOT / 'tools/test-gcc-pdp6-combined-repair-v330.py'
SPECS = {
    'addition-v313': (52, 464),
    'halfword-stores-v314': (118, 224),
    'bitfield-v316': (538, 1032),
    'wide-arith-v318': (74, 118),
    'memory-roots-v319': (188, 332),
    'control-roots-v320': (424, 744),
}
HASHES = {
    DYNAMIC: 'f402222318ef0cae966e1f59ae0ec79b66a903b24b8239af7038824f275cdb7e',
    COMBINED: 'b78a05c963096365f644a527717ee5b39eb309ff78b21e231291fde96704e468',
}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def read_json(path):
    return json.loads(path.read_text())


def atomic_json(path, data):
    tmp = path.with_suffix('.json.new')
    with tmp.open('w') as stream:
        json.dump(data, stream, indent=2, sort_keys=True)
        stream.write('\n')
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)


def check_report(stage, report):
    require(report['cc1_sha256'] == CC, 'report compiler identity')
    if stage == 'dynamic-rebind':
        require(report['counts'] == {'PASS': 48} and report['cases'] == 5104
                and report['rejects'] == 80, 'dynamic printer/recognition delta')
        require(report['guest_counts'] == {'RETAINED_IDENTITY': 68}, 'dynamic guest identity')
        return {'profiles': 48, 'cases': 5104, 'retained_model_runs': 136}
    if stage == 'copy-eight-natural-v330':
        rows = report['results']
        require(len(rows) == 6 and len({(r['bits'], r['opt']) for r in rows}) == 6
                and all(r['status'] == 'PASS' for r in rows), 'natural copy regression')
        return {'configurations': 6, 'model_runs': 12}
    count, cases = SPECS[stage]
    require(report['counts'] == {'PASS': count} and report['printer_cases'] == cases,
            'repair matrix extent or failure')
    require(len(report['profiles']) == 4 and len({r['profile'] for r in report['profiles']}) == 4
            and all(r['status'] == 'PASS' for r in report['profiles']), 'profile result')
    require(len(report['guests']) == count and all(r['status'] == 'PASS' for r in report['guests']),
            'guest result')
    length = report.get('default_length_deltas', report.get('conservative_length_cases'))
    require(length == 0 and report.get('underestimated_length_cases', 0) == 0, 'length delta')
    return {'printer_cases': cases, 'guest_groups': count, 'model_runs': count * 2,
            'intentional_negative_runs': report['negative_runs']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefix', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--dynamic-worker', action='store_true')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    prefix = args.prefix.resolve()
    work = args.work.resolve()
    require(sha(MANIFEST) == MANIFEST_SHA, 'v334 manifest identity')
    manifest = read_json(MANIFEST)
    for path, digest in HASHES.items():
        require(sha(path) == digest, 'historical driver identity ' + str(path))
    if args.dynamic_worker:
        # Reuse the exact historical oracle with only its installed
        # compiler identity rebound. Any output delta remains a failure.
        require(args.output is not None, 'dynamic report destination')
        module = runpy.run_path(str(DYNAMIC))
        entry = module['main']
        entry.__globals__['NEW'] = CC
        sys.argv = [str(DYNAMIC), '--prefix', str(prefix), '--work', str(work),
                    '--output', str(args.output)]
        entry()
        return
    work.mkdir(parents=True, exist_ok=True)
    require(not (work / 'status.json').exists(), 'work directory already used')
    tmp = Path(os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
    lock = (tmp / 'gcc-phase-g-background-v335.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    stages = ['dynamic-rebind', *SPECS, 'copy-eight-natural-v330']
    scripts = {str(p): sha(p) for p in (Path(__file__), *HASHES,
               *(ROOT / ('tools/test-gcc-pdp6-' + s + '.py') for s in stages[1:]))}
    env = dict(os.environ, PDP10_PREFIX=str(prefix), TMPDIR=str(tmp))
    for key in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH', 'CPATH',
                'C_INCLUDE_PATH', 'SIMH_PDP6', 'DAS_SCRATCH', 'P10_AAP_INTERLEAVE_V1'):
        env.pop(key, None)
    def bind():
        require(sha(MANIFEST) == MANIFEST_SHA, 'manifest drift')
        for path, digest in manifest['installed_sha256'].items():
            require(sha(prefix / path) == digest, 'installed drift ' + path)
        for path, digest in manifest['tool_sha256'].items():
            require(sha(prefix / 'bin' / path) == digest, 'tool drift ' + path)
        for path, digest in scripts.items():
            require(sha(path) == digest, 'script drift ' + path)
    bind()
    state = dict(schema='gcc-pdp6-phase-g-batch-v335', pid=os.getpid(),
                 started=now(), state='RUNNING', parent_sha256=MANIFEST_SHA,
                 prefix=str(prefix), work=str(work), scripts=scripts,
                 stages=[dict(name=s, state='PENDING') for s in stages])
    atomic_json(work / 'status.json', state)
    (work / 'pid').write_text(str(os.getpid()) + '\n')
    print('START', os.getpid(), work, flush=True)
    try:
        for row in state['stages']:
            bind()
            stage = row['name']; out = work / (stage + '.json'); log = work / (stage + '.log')
            if stage == 'dynamic-rebind':
                cmd = [sys.executable, __file__, '--dynamic-worker']
            else:
                cmd = [sys.executable, str(COMBINED), '--suite', stage]
            cmd += ['--prefix', str(prefix), '--work', str(work / stage), '--output', str(out)]
            row.update(state='RUNNING', started=now(), log=str(log), report=str(out))
            atomic_json(work / 'status.json', state)
            print('RUN', stage, flush=True)
            with log.open('xb') as stream:
                proc = subprocess.run(cmd, env=env, stdout=stream, stderr=subprocess.STDOUT)
            row.update(returncode=proc.returncode, log_sha256=sha(log), finished=now())
            try:
                require(out.is_file(), 'missing report')
                row['report_sha256'] = sha(out)
                require(proc.returncode == 0, 'stage exit %d' % proc.returncode)
                row['summary'] = check_report(stage, read_json(out))
                row['state'] = 'PASS'
            except Exception as exc:
                row.update(state='REVIEW_REQUIRED', error=str(exc))
            bind()
            atomic_json(work / 'status.json', state)
            print(row['state'], stage, flush=True)
        state['state'] = 'COMPLETE' if all(r['state'] == 'PASS' for r in state['stages']) else 'REVIEW_REQUIRED'
    except BaseException as exc:
        state.update(state='ABORTED', error=str(exc))
        raise
    finally:
        state['finished'] = now()
        atomic_json(work / 'status.json', state)
        print('END', state['state'], flush=True)
    if state['state'] != 'COMPLETE':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
