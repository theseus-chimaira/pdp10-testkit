#!/usr/bin/env python3
"""Bind v382 system GCC and rebuilt archives to v353 optional callers.

Recompile exact historical sources using the installed driver, link
using the installed archives and independently reconstruct the result.
Retain existing guest outcomes only for identical verified images and
maps; run both PDP-6 models for any changed image.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess
import traceback

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
V = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-runtime-callers-v330.py'))
O, C, L, sha, require, LIB = (V[k] for k in ('O', 'C', 'L', 'sha', 'require', 'LIB'))
BASE = 'PDP6-GCC-PHASE-G-POINTER-SIZE-20261208-V353.json'
HIST = 'PDP6-GCC-RUNTIME-OPTIONAL-20261205-V171A.json'
HIST_SHA = V['DOMAINS'][1][-1]
BASE_SHA = '8f4f0f01a912c1a85eb70ee0d18b2cf42e345f209ca0c76c5625d1d4063cd35d'
INSTALL_SHA = 'd8b7e48f6175420d66e3e3d43a07ebb7f9f5aba3ccef36fc83ad50ca3e5b431b'
CC = '493a3f0bdc3204467e1d594b302378c05093097e729749a7f9d3e57e5c95e468'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('prefix', 'work', 'output', 'installation'):
        p.add_argument('--' + key, type=Path, required=True)
    p.add_argument('--audit-existing', action='store_true')
    a = p.parse_args()
    prefix, w = a.prefix.resolve(), a.work.resolve()
    if not a.audit_existing:
        w.mkdir()
    def load(f, digest):
        require(sha(f) == digest, 'manifest ' + str(f))
        return json.loads(f.read_text())
    base = load(M / BASE, BASE_SHA)
    hist = load(M / HIST, HIST_SHA)
    old = Path(base['work'])
    prior = load(old / 'optional-callers.json', base['reports']['optional-callers.json'])
    rows = {r['cell']: r for r in prior['rows']}
    require(len(rows) == len(hist['rows']) == 102, 'caller extent')
    ins = load(a.installation, INSTALL_SHA)
    bin, lib = prefix / 'bin', prefix / LIB
    def bind():
        for k, h in ins['files'].items():
            require(sha(prefix / k) == h, 'installation drift ' + k)
        for k, h in ins['tool_sha256'].items():
            require(sha(bin / k) == h, 'tool drift ' + k)
        for k, h in hist['header_sha256'].items():
            require(sha(prefix / k) == h, 'header drift ' + k)
        for r in base['archive_rows']:
            require(sha(lib / r['archive']) == r['candidate_sha256'],
                    'qualified archive mismatch ' + r['archive'])
        require(sha(lib / 'cc1') == CC, 'compiler identity')
    bind()
    env = dict(os.environ, PDP10_PREFIX=str(prefix),
               TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
    for k in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH',
              'SIMH_PDP6', 'DAS_SCRATCH', 'P10_AAP_INTERLEAVE_V1',
              'CPATH', 'C_INCLUDE_PATH'):
        env.pop(k, None)
    gcc = bin / 'pdp10-dec-none-gcc'
    require(Path(subprocess.check_output([gcc, '-print-prog-name=cc1'],
                 text=True, env=env).strip()).resolve() == (lib / 'cc1').resolve(),
            'system compiler selection')
    source = Path.home() / 'tmp' / V['DOMAINS'][1][2]
    crt, abort = source / 'crt.dobj', source / 'abort.dobj'
    require(sha(crt) == hist['crt_sha256'] and
            sha(abort) == hist['abort_fixture_sha256'], 'startup identity')
    arcs = {k.removeprefix(str(LIB) + '/'): O['archive'](prefix / k)
            for k in ins['files'] if k.startswith(str(LIB) + '/') and k.endswith('.a')}
    def task(r):
        bits, arch, opt, tag = (r[k] for k in ('bits', 'arch', 'opt', 'tag'))
        cell = '%d-%s-%s-%s' % (bits, arch, opt, tag)
        d = w / cell
        if not a.audit_existing:
            d.mkdir()
        row = dict(cell=cell, status='FAIL')
        try:
            src = source / cell / 'oracle.c'
            b = rows[cell]
            require(b['status'] == 'PASS' and sha(src) == r['input_sha256'] ==
                    b['source_sha256'], 'source identity')
            ref = old / 'optional-callers' / cell / 'candidate'
            previous = b['candidate']
            for f, k in [('oracle.dobj', 'object_sha256'), ('guest.dxr', 'image_sha256'),
                         ('guest.map', 'map_sha256'), ('aap.log', 'aap_log_sha256'),
                         ('simh.log', 'simh_log_sha256')]:
                require(sha(ref / f) == previous[k], 'reference identity ' + f)
            addr0 = {s: int(v, 8) for s, v in
                     (l.split() for l in (ref / 'guest.map').read_text().splitlines())}
            C['verify_logs'](ref, addr0, 0)
            f = d / 'oracle.c'
            if not a.audit_existing:
                f.write_bytes(src.read_bytes())
            require(sha(f) == b['source_sha256'], 'replayed source identity')
            raw = 'raw72/' if bits == 72 else ''
            target = r['tested'][0]['archive']
            keys = list(dict.fromkeys([target] +
                    (['freestanding/libp10stdio-v2.a'] if tag == 'console' else []) +
                    [raw + 'freestanding/libp10c-v2.a',
                     ('pdp6/' if arch == 'pdp6' else '') + raw + 'libgcc.a']))
            names = [x['name'] for x in r['tested']]
            obj = d / 'oracle.dobj'
            args = ['-march=' + arch, '-mlong-long-%dbit' % bits, '-std=c99',
                    '-' + opt, '-fno-builtin', '-fno-common', '-ffreestanding',
                    '-I', prefix / 'pdp10-dec-none/include', '-I', ROOT / 'support/include']
            if not a.audit_existing:
                L['run']([gcc, *args, '-c', f, '-o', obj], d / 'compile.log', env)
            require((d / 'compile.log').is_file(), 'compile log')
            roots = [crt, obj, abort]
            if not a.audit_existing:
                L['run']([bin / 'dlink', '--integer-abi=%d' % bits, '-b', '1000',
                          '-o', d / 'guest.dxr', '-M', d / 'guest.map', *roots,
                          *[lib / k for k in keys]], d / 'link.log', env)
            require((d / 'link.log').is_file(), 'link log')
            addr, link = C['replay'](roots, {k: arcs[k] for k in keys}, d, names, False)
            for n in names:
                require([target, arcs[target]['index'][n]] in link['selected'],
                        'wrong provider ' + n)
            identical = all(link[k] == previous[k] for k in ('image_sha256', 'map_sha256'))
            if identical:
                logs = C['verify_logs'](ref, addr, 0)
            elif a.audit_existing:
                logs = C['verify_logs'](d, addr, 0)
            else:
                logs = C['execute'](bin, d, d / 'guest.dxr', addr, env, False)
            row.update(status='IDENTICAL' if identical else 'FRESH_PASS',
                       object_identical=sha(obj) == previous['object_sha256'],
                       source_sha256=sha(f), object_sha256=sha(obj), **link, **logs)
        except Exception as e:
            row.update(error=str(e), traceback=traceback.format_exc())
        print(cell, row['status'], row.get('error', ''), flush=True)
        return row
    with ThreadPoolExecutor(max_workers=4) as pool:
        result = list(pool.map(task, hist['rows']))
    bind()
    counts = dict(Counter(r['status'] for r in result))
    report = dict(schema='gcc-pdp6-system-optional-v387', installation_sha256=INSTALL_SHA,
                  parent_sha256=BASE_SHA, historical_sha256=HIST_SHA,
                  cc1_sha256=CC, script_sha256=sha(Path(__file__)), audited_existing=a.audit_existing, counts=counts, rows=result,
                  fresh_model_runs=2*counts.get('FRESH_PASS', 0),
                  retained_model_runs=2*counts.get('IDENTICAL', 0), full_g4_complete=False)
    with a.output.open('x') as out:
        json.dump(report, out, sort_keys=True, indent=2)
        out.write('\n')
    print(counts, flush=True)
    require(not counts.get('FAIL'), 'optional caller regression')


if __name__ == '__main__':
    main()
