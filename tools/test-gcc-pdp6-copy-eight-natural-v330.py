#!/usr/bin/env python3
"""Strict regression for the repaired natural eight-bit field copy.

Reuse the immutable v319 fixtures, not its historical failure gate.
"""
import argparse
import json
import os
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
OLD = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-copy-eight-natural-v319.py'))
R = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-combined-repair-v322.py'))
sha, require, C, L, guest = (OLD[k] for k in ('sha', 'require', 'C', 'L', 'guest'))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('prefix', 'work', 'output'):
        p.add_argument('--' + name, type=Path, required=True)
    a = p.parse_args()
    a.work.mkdir()
    cc = a.prefix / OLD['V']['T']['LIB']
    require(sha(cc) == R['CC'], 'compiler identity')
    env = dict(os.environ, PDP10_PREFIX=str(a.prefix),
               TMPDIR=os.environ.get('TMPDIR') or str(Path.home() / 'tmp'))
    for key in ('GCC_EXEC_PREFIX', 'COMPILER_PATH', 'LIBRARY_PATH',
                'SIMH_PDP6', 'DAS_SCRATCH', 'P10_AAP_INTERLEAVE_V1'):
        env.pop(key, None)
    src, driver = a.work / 'copy.c', a.work / 'driver.s'
    src.write_text(OLD['SOURCE'], encoding='ascii')
    driver.write_text(OLD['DRIVER'], encoding='ascii')
    rows = []
    for bits in (71, 72):
        for opt in ('O0', 'O2', 'Os'):
            d = a.work / ('%d-%s' % (bits, opt))
            d.mkdir()
            asm = d / 'annotated.s'
            L['run']([cc, '-quiet', '-march=pdp6', '-mlong-long-%dbit' % bits,
                      '-' + opt, '-dp', src, '-o', asm], d / 'compile.log', env)
            objs = []
            for i, s in enumerate((ROOT / 'support/crt0-upstream-v1.s', driver, asm)):
                obj = d / ('%d.dobj' % i)
                L['run']([a.prefix / 'bin/das', '-c', '-o', obj, s], d / ('%d-as.log' % i), env)
                objs.append(obj)
            L['run']([a.prefix / 'bin/dlink', '--integer-abi=%d' % bits,
                      '-b', '1000', '-o', d / 'guest.dxr', '-M', d / 'guest.map',
                      *objs], d / 'link.log', env)
            addr, link = C['replay'](objs, {}, d, (), False)
            logs = guest(a.prefix / 'bin', d, addr, env, (0, 0), False)
            rows.append(dict(bits=bits, opt=opt, status='PASS',
                             assembly_sha256=sha(asm), objects=[sha(o) for o in objs],
                             **link, **logs))
            print(bits, opt, 'PASS', flush=True)
    require(len(rows) == 6, 'natural coverage extent')
    report = dict(schema='gcc-pdp6-copy-eight-natural-v330', cc1_sha256=sha(cc),
                  script_sha256=sha(__file__), fixture_sha256=sha(OLD['__file__']),
                  source_sha256=sha(src), driver_sha256=sha(driver), results=rows)
    with a.output.open('x') as out:
        json.dump(report, out, sort_keys=True, indent=2)
        out.write('\n')


if __name__ == '__main__':
    main()
