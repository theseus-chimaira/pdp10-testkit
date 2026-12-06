#!/usr/bin/env python3
"""DOBJ halfword addend bounds and assignment relocation identity."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
L = runpy.run_path(str(ROOT / 'tools/test-dlink-lh18-dxr-v149.py'))
sha, require, run, obj = (L[k] for k in ('sha', 'require', 'run', 'obj'))
H = (1 << 18) - 1
HALT = 0o254200000000
MOVE = 0o200040000000
PARENT = ROOT / 'manifests/PDP6-GCC-DAS-DOT-REBASE-20261205-V150A.json'
HEAD = '.text\n.entry start\n.global start\nstart: HALT\n'


def expr(name, add):
    return name + ('+' if add >= 0 else '-') + '0%o' % abs(add)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix', 'prefix', 'source', 'work'):
        p.add_argument('--' + n, type=Path, required=True)
    a = p.parse_args()
    w = a.work.resolve()
    w.mkdir(parents=True, exist_ok=False)
    old, new = (v.resolve() / 'bin/das' for v in (a.old_prefix, a.prefix))
    link = new.parent / 'dlink'
    parent = json.loads(PARENT.read_text())
    require(sha(old) == parent['driver_selection']['as'], 'old assembler drift')
    require(sha(link) == parent['driver_selection']['dlink'], 'linker drift')
    cells = []
    # Exact DOBJ addends are [-0400000, 0777777]. Section placement
    # must be removed before checking a local addend.
    for target, form, add in itertools.product(
            ('text', 'data', 'bss', 'external'),
            ('move', 'indexed', 'point', 'lh', 'rh', 'literal'),
            (-0o400001, -0o400000, -1, 0, 1, H, H+1)):
        prefix = HEAD
        if target == 'external':
            prefix += '.extern anchor\n'
            sec, index = 0, 2
        else:
            sec, index = {'text':1, 'data':2, 'bss':3}[target], 0
            prefix += '.' + target + '\nanchor:\n'
            if target == 'bss':
                prefix += '.block 1\n'
            else:
                prefix += '.word 0\n'
            prefix += '.text\n'
        # anchor in TEXT is at offset one, others at offset zero.
        e = expr('anchor', add - (1 if target == 'text' else 0))
        form_text, word, kind = {
            'move': ('MOVE 1,' + e, MOVE, 1),
            'indexed': ('MOVE 1,@' + e + '(2)', MOVE | (1 << 22) | (2 << 18), 1),
            'point': ('POINT 9,' + e + ',35', 9 << 24, 1),
            'lh': ('.word ' + e + ',,0123', 0o123, 3),
            'rh': ('.word 0456,,' + e, 0o456 << 18, 1),
            'literal': ('MOVE 1,[POINT 9,' + e + ',35]', 9 << 24, 1)
        }[form]
        off = 2 if target == 'text' else 1
        if form == 'literal':
            off += 1
        expected = (1, kind + (target == 'external'), sec, off, index, add)
        valid = -0o400000 <= add <= H
        cells.append((f'{target}-{form}-{add:+d}', prefix + form_text + '\n',
                      valid, expected, word, off, form == 'literal'))
    # Legacy packed metadata is distinct from explicit address fields.
    for target in ('local', 'external'):
        prefix = HEAD + ('.extern anchor\n' if target == 'external'
                         else 'anchor: .word 0\n')
        sec, index, kind = (0, 2, 2) if target == 'external' else (1, 0, 1)
        off = 1 if target == 'external' else 2
        cells.append((f'packed-{target}', prefix + '.word 0111100000000+anchor+2\n',
                      True, (1, kind, sec, off, index, 2 if index else 3),
                      0o111100000000, off, False))
    # An omitted half denotes zero, not the preceding half's relocation.
    for target, half in itertools.product(('local','external'), ('lh','rh')):
        prefix = HEAD + ('.extern anchor\n' if target == 'external'
                         else 'anchor: .word 0\n')
        sec, index = (0, 2) if target == 'external' else (1, 0)
        off = 1 if index else 2
        e = 'anchor+2'
        form = e+',,' if half == 'lh' else ',,'+e
        kind = (3 if half == 'lh' else 1) + bool(index)
        cells.append((f'empty-{target}-{half}', prefix+'.word '+form+'\n',
                      True, (1,kind,sec,off,index,2 if index else 3),0,off,False))
    def cell(task):
        c, mode = task
        name, source, valid, expected, word, off, literal = c
        d = w / (name + '-' + mode)
        d.mkdir()
        src = d / 'probe.s'
        src.write_text(source, encoding='ascii')
        row = dict(name=name, mode=mode, valid=valid, expected=expected)
        for tag, das in (('old', old), ('new', new)):
            out = d / (tag + '.dobj')
            ok = run([das, '-C', *(['-F'] if mode == 'fold' else []),
                      '-O', out, src], d / (tag + '.log'))
            correct = not valid and not ok and not out.exists()
            if valid and ok:
                o = obj(out)
                correct = (expected in o['relocs'] and o['text'][off] == word
                           and len(o['relocs']) == (2 if literal else 1))
            require(tag != 'new' or correct, str((name, mode, tag, expected,
                                                  obj(out) if ok else 'reject')))
            row[tag] = dict(accepted=ok, correct=correct,
                            sha256=sha(out) if ok else None)
        return row
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(cell, itertools.product(cells, ('plain', 'fold'))))

    # External identity must survive EQU chains, SET snapshots in literals,
    # cancellation, and both explicit halfwords. Independent linked image
    # checks use an absolute provider so different addends are distinguishable.
    provider = w / 'provider.s'
    provider.write_text('.text\n.global external,other\n'
                        '.equ external,04000\n.equ other,05000\n', encoding='ascii')
    provider_obj = w / 'provider.dobj'
    require(run([new, '-C', '-O', provider_obj, provider], w/'provider.log'),
            'provider')
    aliases = [
        ('equ', '.equ X,external+1\n.word X\n', (0o4001,), True),
        ('chain', '.equ X,external+2\n.equ Y,X-1\n.word Y\n', (0o4001,), True),
        ('set-chain', '.set X,external+2\n.equ Y,X-1\n.set X,other\n.word Y\n',
         (0o4001,), True),
        ('set-reassign', '.set X,external+2\n.word X\n.set X,other-1\n.word X\n',
         (0o4002,0o4777), True),
        ('set-literal', '.set X,external+2\nMOVE 1,[X]\n.set X,other-1\nMOVE 2,[X]\n',
         (MOVE | 0o1003, 0o200100001004, 0o4002, 0o4777), True),
        ('cancel', '.equ X,external+2\n.equ Y,external+1\n.word X-Y\n',
         (1,), True),
        ('half-pair', '.equ X,external+2\n.equ Y,other-1\n.word X,,Y\n',
         ((0o4002<<18)|0o4777,), True),
        ('packed', '.equ X,external+2\n.word 0111100000000+X\n',
         (0o111100004002,), True),
        ('negative', '.equ X,external-1\nMOVE 1,X\n', (MOVE|0o3777,), True),
        ('different-base', '.equ X,external+1\n.equ Y,other+1\n.word X-Y\n',
         (), False),
        ('export', '.global X\n.equ X,external+1\n.word X\n', (), False),
        ('alias-overflow', '.equ X,external+01000000\nMOVE 1,X\n', (), False),
        ('local-set', '.data\nanchor: .word 0\n.set X,anchor\n.text\n.word X\n'
         '.word 0\n', (0o1003,0,0), True),
    ]
    alias_rows = []
    for (name, body, words, valid), mode in itertools.product(aliases, ('plain','fold')):
        d = w / ('alias-' + name + '-' + mode)
        d.mkdir()
        src = d / 'probe.s'
        src.write_text(HEAD + ('.extern external,other\n' if name != 'local-set' else '')
                       + body, encoding='ascii')
        row = dict(name=name, mode=mode, valid=valid, expected=words)
        for tag, das in (('old', old), ('new', new)):
            out = d / (tag + '.dobj')
            ok = run([das, '-C', *(['-F'] if mode == 'fold' else []),
                      '-O', out, src], d / (tag + '.log'))
            correct = not valid and not ok and not out.exists()
            if valid and ok:
                image = d / (tag + '.dxr')
                linked = run([link, '-b', '01000', '-o', image, out,
                              provider_obj], d/(tag+'-link.log'))
                if linked:
                    actual = L['O']['words'](image)
                    correct = tuple(actual[3:4+len(words)]) == (HALT,) + words
            require(tag != 'new' or correct, str((name, mode, tag, words,
                    obj(out) if ok else 'reject')))
            row[tag] = dict(accepted=ok, correct=correct,
                            sha256=sha(out) if ok else None)
        alias_rows.append(row)
    report = dict(schema='das-reloc-addend-v151', parent_sha256=sha(PARENT),
                  source_sha256=sha(a.source), tool_sha256=sha(Path(__file__)),
                  old_das_sha256=sha(old), das_sha256=sha(new),
                  link_sha256=sha(link), rows=rows, alias_rows=alias_rows,
                  source_complete=False, deployment_ready=False)
    (w/'results-v151.json').write_text(json.dumps(report, sort_keys=True, indent=2)+'\n',
                                      encoding='ascii')
    print(len(rows), 'halfword cells;', len(alias_rows), 'assignment/link cells;',
          sum(not r['old']['correct'] for r in rows+alias_rows), 'old failures; PASS')


if __name__ == '__main__':
    main()
