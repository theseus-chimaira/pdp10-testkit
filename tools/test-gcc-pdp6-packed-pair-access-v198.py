#!/usr/bin/env python3
"""Qualify shared-word packed pair accesses and retain identical images.

New or changed assemblies are independently linked/replayed and run on
both PDP-6 models. Unchanged assemblies retain v197b execution evidence
only after source, compiler, tool, archive and historical artifact checks.
This is a focused semantic rebase, not the final Phase G ledger.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
REG = ROOT / 'tests/semantic/regression'
PARENT = M / 'PDP6-GCC-PACKED-SF-FINAL-20261206-V197B.json'
BASE = M / 'PDP6-GCC-PACKED-VOLATILE-PAIR-FINAL-20261206-V196A.json'
BASE_HISTORY = M / 'PDP6-GCC-PACKED-VOLATILE-PAIR-REGRESSION-20261206-V196A.json'
HISTORY = M / 'PDP6-GCC-PACKED-SF-REGRESSION-20261206-V197B.json'
V = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C, O, sha, require, L, guest = (V[k] for k in ('C', 'O', 'sha', 'require', 'L', 'guest'))
NEW = ('gcc-pdp6-packed-pair-access-v198.c',)
CHANGED = {'expr.c': 'before-v198-expr.c'}
# The four cells occupy 99 bits apiece.  Their D-format fields start
# at physical offsets 9, 0, 27 and 18, respectively.
FIXED = ((1, 2, 3), (4, 5), (6, 7, 8), (9, 10, 11))


def fixed_accesses(asm, rtl, version):
    """Check exact fixed addresses and volatile RTL references.

    This proves generated fixed-word accesses, not device bus cycles.
    The old compiler is a negative control for the access count,
    even though its ordinary RAM contents are correct.
    """
    checks = {}
    for i, words in enumerate(FIXED):
        want = list(words)
        if version == 'old' and len(words) == 3:
            want.insert(1, words[1])
        for prefix in ('put', 'get'):
            name = prefix + str(i)
            body = re.search(r'^' + name + r':\n(.*?)(?=^\w+:|\Z)', asm, re.M | re.S)
            require(body is not None, 'missing assembly function ' + name)
            refs = [int(x or '0', 8) for x in
                    re.findall(r'\bstore(?:\+([0-7]+))?\b', body[1])]
            function = re.search(r'^;; Function ' + name + r'(?:\s|$).*?(?=^;; Function |\Z)',
                                 rtl, re.M | re.S)
            require(function is not None, 'missing RTL function ' + name)
            count = len(re.findall(r'\(mem/v:SI ', function[0]))
            require(refs == want and count == len(want),
                    'volatile access sequence ' + str((version, name, refs, count, want)))
            checks[name] = dict(word_offsets=refs, volatile_rtl=count)
    return checks


def key(r):
    return tuple(r[k] for k in ('bits', 'arch', 'opt', 'fixture'))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('prefix', 'old-prefix', 'old-source-dir', 'history-work', 'base-work', 'work', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--jobs', type=int, default=8)
    a = p.parse_args()
    root = ROOT.parent
    prior = json.loads(PARENT.read_text())
    historical = json.loads(HISTORY.read_text())
    require(sha(HISTORY) == prior['manifests'][HISTORY.name], 'parent regression identity')
    sources = dict(prior['source_sha256'])
    base = json.loads(BASE.read_text())
    base_history = json.loads(BASE_HISTORY.read_text())
    require(prior['parent_sha256'] == sha(BASE), 'v196a parent identity')
    require(sha(BASE_HISTORY) == base['manifests'][BASE_HISTORY.name], 'v196a regression identity')
    require(historical['historical_regression_sha256'] == sha(BASE_HISTORY),
            'retained regression parent identity')
    base_rows = {key(r): r for r in base_history['rows'] if r['version'] == 'candidate'}
    old_hashes = dict(sources)
    for name, backup in CHANGED.items():
        path = 'pdp10-gcc/gcc/' + name
        require(sha(a.old_source_dir / backup) == old_hashes[path], 'old source identity ' + path)
        sources[path] = sha(root / path)
    for f in (Path(__file__), *[REG / n for n in NEW]):
        sources[str(f.resolve().relative_to(root))] = sha(f)
    for name, h in sources.items():
        require(sha(root / name) == h, 'source drift ' + name)
    prefixes = {'candidate': a.prefix.resolve(), 'old': a.old_prefix.resolve()}
    envs, libraries, cc1s, archives = {}, {}, {}, {}
    for version, prefix in prefixes.items():
        env = dict(os.environ, PDP10_PREFIX=str(prefix),
                   TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
        for name in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH', 'SIMH_PDP6'):
            env.pop(name, None)
        envs[version] = env
        lib = prefix / 'lib/gcc-lib/pdp10-dec-none/3.2'
        libraries[version] = lib
        cc1s[version] = sha(lib / 'cc1')
        require(Path(subprocess.check_output([prefix / 'bin/pdp10-dec-none-gcc',
                    '-print-prog-name=cc1'], env=env, text=True).strip()).resolve()
                == (lib / 'cc1').resolve(), 'driver compiler identity')
        for name, h in prior['tools_sha256'].items():
            require(sha(prefix / 'bin' / name) == h, 'tool drift ' + name)
        for name, h in prior['archive_sha256'].items():
            require(sha(lib / name) == h, 'archive drift ' + name)
            if version == 'candidate':
                archives[name] = O['archive'](lib / name)
    require(cc1s['old'] == prior['driver_selection']['cc1'], 'old cc1 identity')
    require(cc1s['candidate'] != cc1s['old'], 'candidate unchanged')
    include = set()
    for name in ('PDP6-GCC-AC0-PACKED-20261205-V186.json',
                 'PDP6-GCC-PACKED-UNION-REGRESSION-20261205-V192.json',
                 'PDP6-GCC-PACKED-MIXED-GRID-REGRESSION-20261205-V194.json'):
        include.update(key(r) for r in json.loads((M / name).read_text())['rows'])
    require(len(include) == 148, 'historical include domain')
    w = a.work.resolve()
    w.mkdir()
    crt, abort = w / 'crt.dobj', w / 'abort.dobj'
    for obj, src in ((crt, C['CRT']), (abort, ROOT / 'support/abort-v1.s')):
        L['run']([prefixes['candidate'] / 'bin/das', '-F', '-C', '-O', obj, src],
                 w / (obj.stem + '.log'), envs['candidate'])
        require(sha(obj) == sha(a.history_work / obj.name), 'startup object drift')
    jobs = [('candidate', key(r), r, (0, 0)) for r in historical['rows']
            if r['version'] == 'candidate']
    require(len(jobs) == 620, 'historical domain')
    jobs += [('candidate', (bits, arch, opt, name), None, (0, 0))
             for bits in (71, 72) for arch in ('base', 'pdp6')
             for opt in ('O0', 'O1', 'O2', 'Os') for name in NEW]
    jobs += [('old', (bits, arch, 'O2', NEW[0]), None, (0, 0))
             for bits in (71, 72) for arch in ('base', 'pdp6')]
    # Fail fast on newly added semantic cases before the historical rebase.
    jobs.sort(key=lambda job: job[2] is not None)

    def task(job):
        version, k, previous, expected = job
        bits, arch, opt, name = k
        prefix, env, lib = prefixes[version], envs[version], libraries[version]
        bin = prefix / 'bin'
        d = w / ('%s-%d-%s-%s-%s' % (version, bits, arch, opt, Path(name).stem))
        d.mkdir()
        f, asm, obj = d / 'oracle.c', d / 'oracle.s', d / 'oracle.dobj'
        src = (REG / name).read_text()
        if 'fail_id' not in src:
            src += '\nint fail_id;\n'
        f.write_text(src, encoding='ascii')
        args = [bin / 'pdp10-dec-none-gcc', '-march=' + arch, '-mlong-long-%dbit' % bits,
                '-std=c99', '-' + opt, '-fno-builtin', '-fno-common', '-ffreestanding',
                '-I', ROOT / 'support/gcc', '-I', ROOT / 'support/common']
        if k in include:
            args += ['-I', ROOT / 'support/include']
        # RTL dumps are needed for new cases, not for identity-only recompilation.
        if previous is None:
            args += ['-da']
        args += ['-S', f.name, '-o', asm.name]
        with (d / 'compile.log').open('wb') as log:
            subprocess.run(list(map(str, args)), cwd=d, env=env, stdout=log,
                           stderr=subprocess.STDOUT, check=True, timeout=60)
        row = dict(version=version, bits=bits, arch=arch, opt=opt, fixture=name,
                   expected=list(expected), input_sha256=sha(f), assembly_sha256=sha(asm))
        if previous is not None:
            require(row['input_sha256'] == previous['input_sha256'], 'historical input drift')
            old = a.history_work / d.name
            require(sha(old / 'oracle.c') == previous['input_sha256']
                    and sha(old / 'oracle.s') == previous['assembly_sha256'],
                    'v197b historical source/assembly identity')
            artifact_origin = 'v197b'
            if previous['evidence'] == 'retained-identical-assembly':
                ancestor = base_rows[k]
                for field in ('input_sha256', 'assembly_sha256', 'object_sha256',
                              'image_sha256', 'map_sha256', 'aap_log_sha256', 'simh_log_sha256', 'selected'):
                    require(previous[field] == ancestor[field], 'retained ancestor mismatch ' + field)
                require(previous['parent_row_sha256'] == sha(BASE_HISTORY), 'retained ancestor manifest')
                old = a.base_work / d.name
                artifact_origin = 'v196a'
            for filename, field in (('oracle.c', 'input_sha256'), ('oracle.s', 'assembly_sha256'),
                                    ('oracle.dobj', 'object_sha256'), ('guest.dxr', 'image_sha256'),
                                    ('guest.map', 'map_sha256'), ('aap.log', 'aap_log_sha256'),
                                    ('simh.log', 'simh_log_sha256')):
                require(sha(old / filename) == previous[field], 'historical artifact drift ' + str(old / filename))
            if row['assembly_sha256'] == previous['assembly_sha256']:
                row.update({field: previous[field] for field in ('object_sha256', 'image_sha256',
                           'map_sha256', 'aap_log_sha256', 'simh_log_sha256', 'selected')})
                row.update(evidence='retained-identical-assembly', parent_row_sha256=sha(HISTORY),
                           artifact_origin=artifact_origin)
                return row
        if name == NEW[0] and opt == 'O2':
            dump = list(d.glob('*.mach'))
            require(len(dump) == 1, 'missing final RTL')
            row['fixed_accesses'] = fixed_accesses(asm.read_text(), dump[0].read_text(), version)
            row['rtl_sha256'] = sha(dump[0])
        raw = 'raw72/' if bits == 72 else ''
        libc = raw + 'freestanding/libp10c-v2.a'
        libgcc = ('pdp6/' if arch == 'pdp6' else '') + raw + 'libgcc.a'
        L['run']([bin / 'das', '-F', '-C', '-O', obj, asm], d / 'assemble.log', env)
        L['run']([bin / 'dlink', '--integer-abi=%d' % bits, '-b', '1000', '-o', d / 'guest.dxr',
                  '-M', d / 'guest.map', crt, obj, abort, lib / libc, lib / libgcc],
                 d / 'link.log', env)
        addr, link = C['replay']([crt, obj, abort], {n: archives[n] for n in (libc, libgcc)}, d, (), False)
        logs = guest(bin, d, addr, env, expected, False)
        row.update(object_sha256=sha(obj), **link, **logs,
                   artifact_origin='v198b',
                   aap_instructions=int((d/'aap.log').read_text().splitlines()[0].split()[-1]),
                   evidence='new-execution' if previous is None else 'changed-execution')
        print('PASS', d.name, expected, flush=True)
        return row

    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        # Complete new cases before scheduling historical recompilation.
        rows = list(pool.map(task, [j for j in jobs if j[2] is None]))
        rows += list(pool.map(task, [j for j in jobs if j[2] is not None]))
    for name, h in sources.items():
        require(sha(root / name) == h, 'publication drift ' + name)
    for version, lib in libraries.items():
        require(sha(lib / 'cc1') == cc1s[version], 'compiler drift')
    retained = sum(r['evidence'] == 'retained-identical-assembly' for r in rows)
    report = dict(schema='gcc-pdp6-packed-pair-access-v198b', parent_sha256=sha(PARENT),
                  historical_regression_sha256=sha(HISTORY), source_sha256=sources,
                  runtime_baseline_sha256=sha(BASE),
                  retained_ancestor_sha256=sha(BASE_HISTORY),
                  changed_source_baseline={k: old_hashes[k] for k in ('pdp10-gcc/gcc/' + n for n in CHANGED)},
                  cc1_sha256=cc1s, tools_sha256=prior['tools_sha256'],
                  archive_sha256=prior['archive_sha256'], rows=rows,
                  retained_configurations=retained, new_guest_runs=2*(len(rows)-retained),
                  source_complete=False, deployment_ready=False)
    with a.output.open('x', encoding='ascii') as f:
        json.dump(report, f, indent=2, sort_keys=True)
        f.write('\n')
    print('PASS', retained, 'retained configurations;', report['new_guest_runs'], 'fresh guest runs')


if __name__ == '__main__':
    main()
