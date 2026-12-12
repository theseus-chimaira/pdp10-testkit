#!/usr/bin/env python3
"""Rebuild the historical G4 core and optional callers using installed GCC.

Bind the exact recorded fixture and public header bytes. Reconstruct each
image and map independently, verify provider selection, then run both CPUs.
This covers two G4 domains, not all historical caller dependencies.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy

ROOT = Path.home()/"git/pdp10-testkit"
M = ROOT / 'manifests'
LIB = Path('lib/gcc-lib/pdp10-dec-none/3.2')
C = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-runtime-compat-v169.py'))
O, L, sha, require = (C[k] for k in ('O', 'L', 'sha', 'require'))
DOMAINS = (
    ('core', 'CORE-20261205-V170A', 'gcc-task-g4-core-v170.bkryrf6v/check-v170a', 74,
     'a59614196234308a1e0698e6cc9565c0888f7e3b9f4bc9eb8cdf0ea19f0f7cad'),
    ('optional', 'OPTIONAL-20261205-V171A', 'gcc-task-g4-optional-v171.aEGLRAAl/check-v171a', 102,
     '280af60be2ffe810e8c3b6ed743094a5174c0c7828edb3351388a4d1479aa099'),
)
# The immutable parent binds the installation, not merely the gcc filename.
INSTALL = 'PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json'
INSTALL_SHA = 'e14c16ca7660a7f74e2dce038b1317cec7ff52f73849eaf5bd61d15586a096d4'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('prefix', 'work', 'output'):
        p.add_argument('--' + key, type=Path, required=True)
    p.add_argument('--jobs', type=int, default=6)
    p.add_argument('--audit', action='store_true',
                   help='verify complete existing artifacts and guest logs')
    a = p.parse_args()
    prefix, w = a.prefix.resolve(), a.work.resolve()
    if not a.audit:
        w.mkdir()
    require(sha(M / INSTALL) == INSTALL_SHA, 'installation manifest')
    install = json.loads((M / INSTALL).read_text())
    candidate_files = {key: sha(prefix/key) for key in install['installed_files']}
    for key, digest in install['installed_files'].items():
        if 'p10stdio' not in key and not key.endswith(('/cc1','/collect2','/tradcpp0','/pdp10-dec-none-gcc')):
            require(candidate_files[key] == digest, 'installed file drift ' + key)
    require(candidate_files['lib/gcc-lib/pdp10-dec-none/3.2/cc1']=='59c5c2e4ffe30c43a4fc443a824d2e84c60e5cdcf58d287f2ce31b27029a58dc','production cc1 identity')
    env = dict(os.environ, PDP10_PREFIX=str(prefix),
               TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
    for key in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH', 'SIMH_PDP6',
                'DAS_SCRATCH', 'P10_AAP_INTERLEAVE_V1'):
        env.pop(key, None)
    bin, lib = prefix / 'bin', prefix / LIB
    tools = {n: sha(bin / n) for n in ('pdp10-dec-none-gcc', 'das', 'dlink',
                                      'pdp6-aap-batch-v1', 'pdp6', 'dxrconvert')}
    jobs, headers, parents, archives = [], {}, {}, {}
    for domain, manifest, old, count, digest in DOMAINS:
        if domain != 'optional': continue
        m = M / ('PDP6-GCC-RUNTIME-' + manifest + '.json')
        require(sha(m) == digest, 'historical manifest ' + domain)
        parents[m.name] = digest
        hist = json.loads(m.read_text())
        require(len(hist['rows']) == count, 'historical domain extent')
        for name, h in hist['header_sha256'].items():
            require(sha(prefix / name) == h, 'historical header drift ' + name)
            headers[name] = h
        folder = Path.home() / 'tmp' / old
        startup = folder / 'crt.dobj'
        require(sha(startup) == hist['crt_sha256'], 'historical startup')
        abort = folder / 'abort.dobj'
        require(sha(abort) == hist['abort_fixture_sha256'], 'historical abort')
        for r in hist['rows']:
            if not r['tag'].startswith(('stdio','sink','console')):continue
            jobs.append((domain, folder, startup, abort, r))
            for k, off in r['selected']:
                archives[k] = sha(lib / k)
    # Include archives that were not extracted by a particular old caller.
    for _, _, _, _, r in jobs:
        raw = 'raw72/' if r['bits'] == 72 else ''
        for k in (raw+'freestanding/libp10c-v2.a',
                  ('pdp6/' if r['arch'] == 'pdp6' else '')+raw+'libgcc.a',
                  r['tested'][0]['archive']):
            archives[k] = sha(lib / k)
        if r['tag'] == 'console':
            k = 'freestanding/libp10stdio-v2.a'
            archives[k] = sha(lib / k)
    arcs = {k: O['archive'](lib / k) for k in archives}

    def task(job):
        domain, old, crt, abort, r = job
        bits, arch, opt, tag = (r[k] for k in ('bits', 'arch', 'opt', 'tag'))
        name = '%d-%s-%s-%s' % (bits, arch, opt, tag)
        d = w / domain / name
        if not a.audit:
            d.mkdir(parents=True)
        row = dict(domain=domain, cell=name, status='FAIL')
        try:
            src = old / name / ('oracle.s' if opt == 'asm' else 'oracle.c')
            require(sha(src) == r['input_sha256'], 'historical source')
            f, obj = d / src.name, d / 'oracle.dobj'
            if not a.audit:
                f.write_bytes(src.read_bytes())
            require(sha(f) == r['input_sha256'], 'replayed source identity')
            raw = 'raw72/' if bits == 72 else ''
            libc = raw + 'freestanding/libp10c-v2.a'
            key = ('pdp6/' if arch == 'pdp6' else '') + raw + 'libgcc.a'
            target = r['tested'][0]['archive']
            paths = list(dict.fromkeys([target] + (['freestanding/libp10stdio-v2.a']
                         if tag == 'console' else []) + [libc, key]))
            if not a.audit and opt == 'asm':
                L['run']([bin/'das', '-F', '-C', '-O', obj, f], d/'compile.log', env)
            elif not a.audit:
                inc = prefix/'lib/kcc/include' if domain == 'core' else ROOT/'support/include'
                flags = ['-march='+arch, '-mlong-long-%dbit'%bits, '-std=c99', '-'+opt,
                         '-fno-builtin', '-fno-common', '-ffreestanding',
                         '-I', prefix/'pdp10-dec-none/include', '-I', inc]
                L['run']([bin/'pdp10-dec-none-gcc', *flags, '-c', f, '-o', obj], d/'compile.log', env)
            names = [x['name'] for x in r['tested']]
            parsed = O['object_data'](O['words'](obj))
            refs = {parsed['symbols'][rel[4]-1][0] for rel in parsed['relocs'] if rel[1] in (2,4)}
            require(set(names) <= refs, 'missing caller relocations')
            roots = [crt, obj, abort]
            if not a.audit:
                L['run']([bin/'dlink', '--integer-abi=%d'%bits, '-b', '1000', '-o', d/'guest.dxr',
                          '-M', d/'guest.map', *roots, *[lib/k for k in paths]], d/'link.log', env)
            addr, link = C['replay'](roots, {k: arcs[k] for k in paths}, d, names, False)
            for n in names:
                require([target, arcs[target]['index'][n]] in link['selected'], 'wrong provider '+n)
            logs = (C['verify_logs'](d, addr, 0) if a.audit else
                    C['execute'](bin, d, d/'guest.dxr', addr, env, False))
            row.update(status='PASS', source_sha256=sha(f), object_sha256=sha(obj),
                       object_identical=sha(obj)==r['object_sha256'],
                       compile_log_sha256=sha(d/'compile.log'),
                       link_log_sha256=sha(d/'link.log'), **link, **logs)
        except Exception as e:
            row['error'] = str(e)
        print(domain, name, row['status'], row.get('error', ''), flush=True)
        return row

    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        rows = list(pool.map(task, jobs))
    require(len(rows) == 78 and len({(r['domain'],r['cell']) for r in rows}) == 78,
            'caller coverage extent')
    for k,h in archives.items():
        require(sha(lib/k)==h, 'archive changed during execution '+k)
    for k,h in tools.items():
        require(sha(bin/k)==h, 'tool changed during execution '+k)
    result = dict(schema='gcc-pdp6-phase-h-stdio-requalification-v605', candidate_files=candidate_files, script_sha256=sha(Path(__file__)), audited_existing_artifacts=a.audit,
                  installation_sha256=INSTALL_SHA, historical_manifests=parents,
                  header_sha256=headers, archive_sha256=archives, tools_sha256=tools,
                  rows=rows, full_g4_complete=False)
    with a.output.open('x') as out:
        json.dump(result,out,sort_keys=True,indent=2)
        out.write('\n')
    require(all(r['status']=='PASS' for r in rows), 'caller regression')
    print('PASS',len(rows),'links;',len(rows)*2,'guest executions',flush=True)


if __name__ == '__main__':
    main()
