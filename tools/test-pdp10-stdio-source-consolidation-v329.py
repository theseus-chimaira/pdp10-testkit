#!/usr/bin/env python3
"""Verify one shared formatter source without changing any existing ABI.

Compare the real new archive builders against historical source rebuilt
with the same compiler, not against an earlier compiler's installed code.
Run the current callers against actual new archive extraction on PDP-6.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
C = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-runtime-compat-v169.py'))
O, sha, require, L = C['O'], C['sha'], C['require'], C['L']
LIB = Path('lib/gcc-lib/pdp10-dec-none/3.2')
GCC_OLD = 'e18fc8277aeeb815fdf5ca4e74295b15cbb137d4'
KCC_OLD = 'e10e46fb05c4ab299a32d075fe622a9387bfe8ee'


def source(repo, commit, relative, dest):
    data = subprocess.check_output(['git', '-C', repo, 'show',
                                    commit + ':' + relative])
    dest.write_bytes(data)
    return sha(dest)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('prefix', 'gcc-root', 'kcc-root', 'work', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    a = p.parse_args()
    w = a.work
    w.mkdir()
    prefix = a.prefix
    bin = prefix / 'bin'
    lib = prefix / LIB
    cc = bin / 'pdp10-dec-none-gcc'
    kcc = bin / 'kcc'
    env = dict(os.environ, PDP10_PREFIX=str(prefix), P10_CORE_GCC=str(cc),
               TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
    for key in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH',
                'SIMH_PDP6', 'P10_AAP_INTERLEAVE_V1'):
        env.pop(key, None)
    old = w / 'old'
    old.mkdir()
    gccsrc = a.gcc_root / 'gcc/config/pdp10/freestanding'
    common = a.kcc_root / 'runtime/libc'
    require(not (gccsrc / 'p10stdio-format-v1.c').exists(),
            'obsolete duplicate source still exists')
    old_hashes = {}
    old_hashes['gcc/v1'] = source(a.gcc_root, GCC_OLD,
        'gcc/config/pdp10/freestanding/p10stdio-format-v1.c',
        old / 'p10stdio-format-v1.c')
    for name in ('p10stdio-format-v2.c', 'p10stdio-format-v3.c',
                 'p10stdio-float-v3.h'):
        old_hashes['kcc/' + name] = source(a.kcc_root, KCC_OLD,
            'runtime/libc/' + name, old / name)

    native, raw = w / 'native', w / 'raw'
    native.mkdir()
    raw.mkdir()
    for v in (1, 2, 3):
        cmd = ['sh', gccsrc / ('build-stdio-archive-v%d.sh' % v),
               common, native / ('libp10stdio-v%d.a' % v)]
        if v == 2:
            cmd += [native / 'libp10stdio-daimos-v1.a', native]
        else:
            cmd += [native / ('p10stdio-format-v%d.s' % v)]
        L['run'](cmd, w / ('builder-%d.log' % v), env)
    L['run'](['sh', gccsrc / 'build-raw72-optional-v46.sh', common, raw],
             w / 'builder-raw.log', env)

    archive_rows = []
    for bits, dest in ((71, native), (72, raw)):
        for v in (1, 2, 3):
            name = 'p10stdio-format-v%d' % v
            out = old / ('%d-%d.s' % (bits, v))
            obj = out.with_suffix('.dobj')
            arc = out.with_suffix('.a')
            L['run']([cc, '-std=' + ('c99' if v == 3 else 'c89'),
                      '-ffreestanding', '-fno-builtin', '-fno-common',
                      '-march=base', '-mtune=166', '-munextended',
                      '-mno-string', '-mlong-long-%dbit' % bits, '-Os',
                      '-S', old / (name + '.c'), '-o', out],
                     out.with_suffix('.log'), env)
            L['run']([bin / 'das', '-F', '-C', '-O', obj, out],
                     out.with_suffix('.as.log'), env)
            L['run']([bin / 'darc', '-o', arc, obj],
                     out.with_suffix('.ar.log'), env)
            new = dest / ('libp10stdio-v%d.a' % v)
            require(sha(new) == sha(arc), 'archive differs %d/%d' % (bits, v))
            inst = lib / ('raw72' if bits == 72 else '.') / 'freestanding' / new.name
            words = lambda path: sum(len(m['text']) for m in O['archive'](path)['members'].values())
            archive_rows.append(dict(bits=bits, version=v,
                archive_sha256=sha(new), installed_sha256=sha(inst),
                rebuilt_text_words=words(new), installed_text_words=words(inst)))
    kcc_rows = []
    for v in (2, 3):
        name = 'p10stdio-format-v%d.c' % v
        outputs = []
        for tag, src in (('old', old), ('new', common)):
            out = w / ('kcc-%s-v%d.s' % (tag, v))
            L['run']([kcc, '-S', '-v=nostats', '-x=pdp6', '-m=gas',
                      '-I' + str(a.kcc_root / 'self/include') + '/',
                      '-o', out, src / name], out.with_suffix('.log'), env)
            obj = out.with_suffix('.dobj')
            L['run']([bin / 'das', '-F', '-C', '-O', obj, out],
                     out.with_suffix('.as.log'), env)
            outputs.append(obj)
        require(sha(outputs[0]) == sha(outputs[1]), 'KCC v%d drift' % v)
        kcc_rows.append(dict(version=v, object_sha256=sha(outputs[0])))

    crt, abort = w / 'crt.dobj', w / 'abort.dobj'
    for obj, src in ((crt, C['CRT']), (abort, ROOT / 'support/abort-v1.s')):
        L['run']([bin / 'das', '-F', '-C', '-O', obj, src],
                 obj.with_suffix('.log'), env)
    names = ('sprintf', 'snprintf', 'vsprintf', 'vsnprintf')
    base = ROOT / 'misc/compat/gcc-p10stdio-memory-v1.c'

    def task(job):
        bits, arch, opt, v = job
        d = w / ('%d-%s-%s-v%d' % job)
        d.mkdir()
        src = base.read_text()
        if v == 3:
            before = 'check_v1(count == -1, 15);'
            require(src.count(before) == 1, 'float witness')
            src = src.replace(before, 'check_v1(count == 8 && same_v1(buffer, "1.500000"), 15);')
        f = d / 'oracle.c'
        f.write_text(src, encoding='ascii')
        obj = d / 'oracle.dobj'
        opts = ['-march=' + arch, '-mlong-long-%dbit' % bits]
        actual = Path(subprocess.check_output([cc, *opts, '-print-libgcc-file-name'],
                                              env=env, text=True).strip())
        rawdir = 'raw72/' if bits == 72 else ''
        expected = lib / (('pdp6/' if arch == 'pdp6' else '') + rawdir + 'libgcc.a')
        require(actual.resolve() == expected.resolve(), 'driver libgcc selection')
        formatter = (raw if bits == 72 else native) / ('libp10stdio-v%d.a' % v)
        libc = lib / (rawdir + 'freestanding/libp10c-v2.a')
        paths = (formatter, libc, actual)
        arcs = {str(path): O['archive'](path) for path in paths}
        L['run']([cc, *opts, '-std=c99', '-' + opt, '-ffreestanding',
                  '-fno-builtin', '-fno-common', '-c', f, '-o', obj],
                 d / 'compile.log', env)
        L['run']([bin / 'dlink', '--integer-abi=%d' % bits, '-b', '1000',
                  '-o', d / 'guest.dxr', '-M', d / 'guest.map',
                  crt, obj, abort, *paths], d / 'link.log', env)
        addr, link = C['replay']([crt, obj, abort], arcs, d, names, False)
        for name in names:
            require([str(formatter), arcs[str(formatter)]['index'][name]]
                    in link['selected'], 'wrong formatter provider')
        logs = C['execute'](bin, d, d / 'guest.dxr', addr, env, False)
        return dict(bits=bits, arch=arch, opt=opt, version=v,
                    source_sha256=sha(f), object_sha256=sha(obj), **link, **logs)

    jobs = [(b, ar, opt, v) for b in (71, 72) for ar in ('base', 'pdp6')
            for opt in ('O0', 'O2', 'Os') for v in (1, 2, 3)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(task, jobs))
    report = dict(schema='pdp10-stdio-source-consolidation-v329',
        historical_sources=old_hashes, old_gcc_commit=GCC_OLD,
        old_kcc_commit=KCC_OLD, script_sha256=sha(Path(__file__)),
        cc1_sha256=sha(lib / 'cc1'), kcc_sha256=sha(kcc),
        common_sha256=sha(common / 'p10stdio-format-v2.c'),
        archive_rows=archive_rows, kcc_rows=kcc_rows, rows=rows,
        gcc_archive_identity_count=len(archive_rows),
        kcc_object_identity_count=len(kcc_rows), guest_runs=2*len(rows),
        installed_archives_changed=False)
    with a.output.open('x') as out:
        json.dump(report, out, sort_keys=True, indent=2)
        out.write('\n')
    print('PASS: six GCC archives, two KCC objects, %d model runs' % (2*len(rows)))


if __name__ == '__main__':
    main()
