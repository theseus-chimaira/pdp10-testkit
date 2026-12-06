#!/usr/bin/env python3
"""Direct DXR explicit RH18 range and load-map oracle (G3c2c1)."""
import argparse
import concurrent.futures
import itertools
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
L = runpy.run_path(str(ROOT / 'tools/test-dlink-lh18-dxr-v149.py'))
sha, require, run = (L[k] for k in ('sha', 'require', 'run'))
words = L['O']['words']
H = (1 << 18) - 1
HALT = 0o254200000000
MOVE = 0o200040000000
PARENT = ROOT / 'manifests/PDP6-GCC-DAS-RELOC-REBASE-20261205-V151.json'
HEAD = '.text\n.entry start\nstart: HALT\n'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('old-prefix', 'prefix', 'source', 'work'):
        p.add_argument('--' + name, type=Path, required=True)
    a = p.parse_args()
    w = a.work.resolve()
    w.mkdir(parents=True, exist_ok=False)
    old, new = (v.resolve() / 'bin/das' for v in (a.old_prefix, a.prefix))
    require(sha(old) == json.loads(PARENT.read_text())['driver_selection']['as'], 'parent DAS drift')
    cases = []
    for target, form, addr in itertools.product(
            ('text', 'data', 'bss'),
            ('move', 'indexed', 'point', 'half', 'literal'),
            (-0o400001, -0o400000, -1, 0, 1, H, H+1)):
        # Fixed source layout: one initial HALT, one test word, and
        # one extra TEXT word for the literal case. DATA and BSS
        # anchors follow the whole TEXT, including its literal pool.
        t = 3 if form == 'literal' else 2
        anchor = {'text': 0, 'data': t, 'bss': t+1}[target]
        e = ('start' if target == 'text' else 'anchor')
        delta = addr - anchor
        e += ('+' if delta >= 0 else '-') + '0%o' % abs(delta)
        stmt, upper = {
            'move': ('MOVE 1,' + e, MOVE),
            'indexed': ('MOVE 1,@' + e + '(2)', MOVE | (1 << 22) | (2 << 18)),
            'point': ('POINT 9,' + e + ',35', 9 << 24),
            'half': ('.word 0456,,' + e, 0o456 << 18),
            'literal': ('MOVE 1,[POINT 9,' + e + ',35]', 9 << 24)
        }[form]
        source = HEAD + stmt + '\n.data\n' + ('anchor: ' if target == 'data' else '') + '.word 0\n.bss\n' + ('anchor: ' if target == 'bss' else '') + '.block 1\n'
        want = (HALT, MOVE | 2, upper | (addr & H), 0) if form == 'literal' else (HALT, upper | (addr & H), 0)
        bitmap = (1 << 34) | ((1 << 33) if form == 'literal' else 0)
        cases.append((f'{target}-{form}-{addr:+d}', source,
                      -0o400000 <= addr <= H, want, bitmap))
    def cell(task):
        (name, source, valid, want, bitmap), (mode, flags) = task
        d = w / (name + '-' + mode)
        d.mkdir()
        src = d / 'probe.s'
        src.write_text(source, encoding='ascii')
        row = dict(name=name, mode=mode, valid=valid, expected=want, bitmap=bitmap)
        for tag, tool in (('old', old), ('new', new)):
            out = d / (tag + '.dxr')
            ok = run([tool, *flags, '-O', out, src], d / (tag + '.log'))
            correct = not valid and not ok and not out.exists()
            if valid and ok:
                image = words(out)
                n = image[1] >> 18
                header = len(image) - n - (n+35)//36
                correct = (header in (2,3) and n == len(want)
                           and tuple(image[header:header+n]) == want
                           and tuple(image[header+n:]) == (bitmap,))
            require(tag != 'new' or correct, str((name, mode, tag, want, words(out) if ok else 'reject')))
            row[tag] = dict(accepted=ok, correct=correct, sha256=sha(out) if ok else None)
        return row
    modes = (('file', ()), ('fold', ('-F',)), ('pipe', ('-F', '-P')))
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(cell, itertools.product(cases, modes)))
    # Deliberately retain legacy absolute and packed data conventions.
    controls = []
    for name, stmt in (('absolute', 'MOVEI 1,01000000'),
                       ('packed', '.word 0111100000000+start+1'),
                       ('data', '.word 01000000')):
        for mode, flags in modes:
            d = w / ('control-' + name + '-' + mode)
            d.mkdir()
            src = d / 'probe.s'
            src.write_text(HEAD + stmt + '\n', encoding='ascii')
            for tag, tool in (('old', old), ('new', new)):
                require(run([tool, *flags, '-O', d/(tag+'.dxr'), src], d/(tag+'.log')), str(d))
            require(sha(d/'old.dxr') == sha(d/'new.dxr'), 'control changed ' + str(d))
            controls.append(dict(name=name, mode=mode, sha256=sha(d/'new.dxr')))
    report = dict(schema='das-direct-rh18-v152', source_sha256=sha(a.source),
                  parent_sha256=sha(PARENT), tool_sha256=sha(Path(__file__)),
                  old_das_sha256=sha(old), das_sha256=sha(new), rows=rows,
                  controls=controls, source_complete=False, deployment_ready=False)
    (w/'results-v152.json').write_text(json.dumps(report, sort_keys=True, indent=2)+'\n', encoding='ascii')
    print(len(rows), 'direct cases;', len(controls), 'unchanged controls;',
          sum(not r['old']['correct'] for r in rows), 'old failures; PASS')


if __name__ == '__main__':
    main()
