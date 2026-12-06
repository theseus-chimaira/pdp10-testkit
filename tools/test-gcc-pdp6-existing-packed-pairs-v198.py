#!/usr/bin/env python3
"""Replay existing SCmode tests after changing the shared pair lowering."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
REG = ROOT / 'tests/semantic/regression'
BASE = ROOT / 'manifests/PDP6-GCC-PACKED-SF-FINAL-20261206-V197B.json'
V = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C, O, sha, require, L, guest = (V[k] for k in ('C', 'O', 'sha', 'require', 'L', 'guest'))
FIXTURES = ('gcc-packed-complex-words-v1.c', 'pdp10-packed-unaligned-complex-v1.c')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('prefix', 'work', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    p.add_argument('--jobs', type=int, default=4)
    a = p.parse_args()
    prior = json.loads(BASE.read_text())
    prefix, w = a.prefix.resolve(), a.work.resolve()
    bin = prefix / 'bin'
    lib = prefix / 'lib/gcc-lib/pdp10-dec-none/3.2'
    gcc = bin / 'pdp10-dec-none-gcc'
    cc1 = lib / 'cc1'
    compiler = sha(cc1)
    env = dict(os.environ, PDP10_PREFIX=str(prefix),
               TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
    for k in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH', 'SIMH_PDP6'):
        env.pop(k, None)
    require(Path(subprocess.check_output([gcc, '-print-prog-name=cc1'],
                 env=env, text=True).strip()).resolve() == cc1.resolve(),
            'selected compiler')
    for k, h in prior['tools_sha256'].items():
        require(sha(bin / k) == h, 'tool drift ' + k)
    arcs = {}
    for k, h in prior['archive_sha256'].items():
        require(sha(lib / k) == h, 'archive drift ' + k)
        arcs[k] = O['archive'](lib / k)
    sources = {n: sha(REG / n) for n in FIXTURES}
    w.mkdir()
    crt, abort = w / 'crt.dobj', w / 'abort.dobj'
    for obj, src in ((crt, C['CRT']), (abort, ROOT / 'support/abort-v1.s')):
        L['run']([bin / 'das', '-F', '-C', '-O', obj, src],
                 w / (obj.stem + '.log'), env)

    def test(job):
        bits, arch, opt, name = job
        d = w / ('%d-%s-%s-%s' % (bits, arch, opt, Path(name).stem))
        d.mkdir()
        src, asm, obj = d / 'oracle.c', d / 'oracle.s', d / 'oracle.dobj'
        src.write_bytes((REG / name).read_bytes())
        cmd = [gcc, '-march=' + arch, '-mlong-long-%dbit' % bits, '-std=c99',
               '-' + opt, '-fno-builtin', '-fno-common', '-ffreestanding',
               '-S', src.name, '-o', asm.name]
        with (d / 'compile.log').open('wb') as log:
            subprocess.run(list(map(str, cmd)), cwd=d, env=env, stdout=log,
                           stderr=subprocess.STDOUT, check=True, timeout=60)
        L['run']([bin / 'das', '-F', '-C', '-O', obj, asm], d / 'assemble.log', env)
        raw = 'raw72/' if bits == 72 else ''
        libc = raw + 'freestanding/libp10c-v2.a'
        libgcc = ('pdp6/' if arch == 'pdp6' else '') + raw + 'libgcc.a'
        L['run']([bin / 'dlink', '--integer-abi=%d' % bits, '-b', '1000',
                  '-o', d / 'guest.dxr', '-M', d / 'guest.map',
                  crt, obj, abort, lib / libc, lib / libgcc], d / 'link.log', env)
        addr, link = C['replay']([crt, obj, abort],
                                {k: arcs[k] for k in (libc, libgcc)}, d, (), False)
        logs = guest(bin, d, addr, env, (0, 0), False)
        print('PASS', d.name, flush=True)
        return dict(bits=bits, arch=arch, opt=opt, fixture=name,
                    input_sha256=sha(src), assembly_sha256=sha(asm),
                    object_sha256=sha(obj), **link, **logs)

    jobs = [(b, arch, opt, name) for b in (71, 72)
            for arch in ('base', 'pdp6') for opt in ('O0', 'O1', 'O2', 'Os')
            for name in FIXTURES]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        rows = list(pool.map(test, jobs))
    for n, h in sources.items():
        require(sha(REG / n) == h, 'fixture drift')
    require(sha(cc1) == compiler, 'compiler drift')
    result = dict(schema='gcc-pdp6-existing-packed-pairs-v198',
                  parent_sha256=sha(BASE), cc1_sha256=compiler,
                  script_sha256=sha(Path(__file__)), fixture_sha256=sources,
                  tools_sha256=prior['tools_sha256'], archive_sha256=prior['archive_sha256'],
                  rows=rows, guest_runs=2*len(rows))
    with a.output.open('x', encoding='ascii') as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write('\n')
    print('PASS', len(rows), 'links;', 2*len(rows), 'guest runs')


if __name__ == '__main__':
    main()
