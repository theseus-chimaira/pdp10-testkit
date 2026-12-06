#!/usr/bin/env python3
"""Bind actual ordinary word EA shapes to the independent v1 timing model.

Test exact opcode/AC/I/X shapes, including index/operand/destination aliases.
This is a finite fixture, not a claim about arbitrary runtime addresses or
whole-program timing. Relocation affects Y, not the isolated opcode model.
"""
import argparse
from collections import Counter
import csv
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
PARENT = M / 'PDP6-GCC-EMITTED-PRICE-FINAL-20261206-V208.json'
LEDGER = M / 'PDP6-GCC-EMITTED-PRICE-20261206-V208.json.gz'
SOURCE = ROOT / 'misc/compat/test-aap-price-address-v209.c'
MODEL = ROOT / 'tools/derive-pdp6-word-price-v1.py'
WORD, HALF = (1 << 36) - 1, (1 << 18) - 1


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def cases(shapes):
    # Full-width index patterns and contrasting data/carry endpoints.
    indices = (0, 1, WORD, 1 << 35, 0o777777000001,
               0o123456543210, 0o525252525252, HALF,
               0o777777400000, 0o377777777777)
    key = 0
    for code, ac, ind, x, loc, alias in shapes:
        op = int(code, 8)
        imm = loc == 'immediate'
        require(x != 0 and ind in (0, 1) and imm == (op & 3 == 1), 'shape')
        require((alias == 'index-ac') == (ac == x), 'index alias')
        free = [r for r in range(16) if r not in (ac, x)]
        for k, index in enumerate(indices):
            a = index if ac == x else indices[(k + 3) % len(indices)]
            for ea in ([indices[(k + 5) % len(indices)] & HALF] if imm else
                       sorted({0o1200, free[0], ac, x})):
                b = ea if imm else a if ea == ac else index if ea == x else indices[(k + 5) % len(indices)]
                pointers = (0o2000, next(r for r in free if imm or r != ea)) if ind else (0,)
                for ptr in pointers:
                    y = ((ptr if ind else ea) - index) & HALF
                    steps = [(y, index, bool(ind))]
                    if ind:
                        steps.append((ea, None, False))
                    vector = (key, op, ac, x, ind, y, ea, ptr, a, b, index)
                    yield vector, steps
                    key += 1


def check(rows, expected):
    remaining = dict(expected)
    for r in rows:
        key = int(r['parameter'])
        want = remaining.pop(key, None)
        got = (int(r['opcode_octal'], 8), int(r['ticks']))
        require(r['form'] == 'word-address-v209' and r['control_transfer'] == '0'
                and want == got, 'case %d: expected %r got %r' % (key, want, got))
    require(not remaining, 'missing samples: %d' % len(remaining))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('prefix', 'work', 'output'):
        p.add_argument('--' + n, type=Path, required=True)
    args = p.parse_args()
    root = ROOT.parent
    prior = json.loads(PARENT.read_text())
    require(sha(LEDGER) == prior['manifests'][LEDGER.name], 'parent ledger hash')
    raw = gzip.decompress(LEDGER.read_bytes())
    require(hashlib.sha256(raw).hexdigest() == prior['emitted_uncompressed_sha256'], 'ledger contents')
    emitted = json.loads(raw)
    del raw
    for name, digest in prior['source_sha256'].items():
        require(sha(root / name) == digest, 'source drift ' + name)
    for name, digest in prior['tools_sha256'].items():
        require(sha(args.prefix / 'bin' / name) == digest, 'tool drift ' + name)
    lib = args.prefix / 'lib/gcc-lib/pdp10-dec-none/3.2'
    require(sha(lib / 'cc1') == emitted['cc1_sha256'], 'cc1 drift')
    for name, digest in prior['archive_sha256'].items():
        require(sha(lib / name) == digest, 'archive drift ' + name)
    for name, digest in prior['timing_manifest_sha256'].items():
        require(sha(M / name) == digest, 'timing drift ' + name)
    forms = [r['form'] for r in emitted['forms'] if r['status'] == 'context-address']
    require(len(forms) == 745 and len({tuple(f) for f in forms}) == len(forms), 'address form domain')
    shapes = sorted({tuple(f[:6]) for f in forms})
    require(len(shapes) == 649, 'decoded shapes')
    cpu = root / 'pdp6'
    inputs = [SOURCE, Path(__file__), ROOT / 'misc/compat/test-aap-price-operands-v1.c',
              ROOT / 'misc/compat/test-aap-price-control-v1.c', MODEL,
              ROOT / 'tools/derive-pdp6-ea-price-v1.py', ROOT / 'tools/derive-pdp6-transfer-price-v1.py',
              cpu / 'emu/apr.c', cpu / 'emu/mem.c', cpu / 'emu/threading.c', cpu / 'tools/pdp6common.c']
    inputs += sorted((cpu / 'emu').glob('*.h')) + sorted((cpu / 'tools').glob('*.h'))
    sources = {str(n.resolve().relative_to(root)): sha(n) for n in inputs}
    model = runpy.run_path(str(MODEL))
    args.work.mkdir()
    exe, vectors, data, log = [args.work / n for n in ('probe-v209', 'vectors-v209.txt', 'samples-v209.tsv', 'probe-v209.log')]
    expected = {}
    with vectors.open('x', encoding='ascii') as out:
        for vector, steps in cases(shapes):
            key, op, ac, x, ind, y, ea, ptr, a, b, index = vector
            expected[key] = (op, model['word_ticks'](op, ac, a, b, steps))
            out.write('%d %03o %d %d %d %06o %06o %06o %012o %012o %012o\n' % vector)
    cc = Path(shutil.which('cc')).resolve()
    subprocess.run([cc, '-std=c99', '-D_DEFAULT_SOURCE', '-O2', '-ffunction-sections', '-fdata-sections',
                    '-I' + str(cpu / 'emu'), SOURCE, cpu / 'emu/mem.c', cpu / 'emu/threading.c',
                    cpu / 'tools/pdp6common.c', '-Wl,--gc-sections', '-lpthread', '-lm', '-o', exe], check=True)
    with vectors.open('rb') as src, data.open('xb') as out, log.open('xb') as err:
        subprocess.run([exe], stdin=src, stdout=out, stderr=err, check=True, timeout=180)
    with data.open() as f:
        rows = list(csv.DictReader(f, delimiter='\t'))
    check(rows, expected)
    bad = dict(rows[0]); bad['ticks'] = str(int(bad['ticks']) + 1)
    controls = [('missing', rows[:-1]), ('duplicate', rows + [rows[0]]), ('wrong-tick', [bad] + rows[1:])]
    for name, corrupted in controls:
        try:
            check(corrupted, expected)
        except ValueError:
            pass
        else:
            raise ValueError('negative control accepted: ' + name)
    for name, digest in sources.items():
        require(sha(root / name) == digest, 'probe source drift ' + name)
    for name, digest in prior['source_sha256'].items():
        require(sha(root / name) == digest, 'publication source drift ' + name)
    report = dict(schema='gcc-pdp6-address-price-v209', parent_sha256=sha(PARENT),
                  ledger_sha256=sha(LEDGER), cc1_sha256=emitted['cc1_sha256'],
                  source_sha256=sources, host_cc_sha256=sha(cc), probe_sha256=sha(exe),
                  vectors_sha256=sha(vectors), samples_sha256=sha(data), log_sha256=sha(log),
                  forms=forms, decoded_shapes=len(shapes), samples=len(rows),
                  opcodes=sorted({f[0] for f in forms}), index_ac_forms=sum(f[5]=='index-ac' for f in forms),
                  negative_controls=[n for n, _ in controls],
                  model='derive-pdp6-word-price-v1.py:word_ticks + address_ticks',
                  scope='executive, core code, one 16K core bank, fast ACs; direct indexed or one indirect hop with nonaliasing pointer, final operand core or AC including aliases; supplied full-word values; no interrupts',
                  source_complete=False, deployment_ready=False)
    with args.output.open('x', encoding='ascii') as f:
        json.dump(report, f, sort_keys=True, indent=2); f.write('\n')
    print('PASS', len(rows), 'intervals;', len(forms), 'forms;', len(shapes), 'decoded shapes')


if __name__ == '__main__':
    main()
