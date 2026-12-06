#!/usr/bin/env python3
"""Independent symbol, relocation, image and load-map oracle for forward assignments."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
from pathlib import Path
import runpy

ROOT = Path(__file__).resolve().parents[1]
L = runpy.run_path(str(ROOT / 'tools/test-dlink-lh18-dxr-v149.py'))
sha, require, run, obj = (L[k] for k in ('sha', 'require', 'run', 'obj'))
words = L['O']['words']
PARENT = ROOT / 'manifests/PDP6-GCC-DAS-DIRECT-RH18-REBASE-20261205-V152.json'
H = (1 << 18) - 1
HALT = 0o254200000000
MOVE1 = 0o200040000000
MOVE2 = 0o200100000000
HEAD = '.text\n.entry start\nstart: HALT\n'
START = ('start', 1, 1, 0)
EXT = ('external', 2, 0, 0)
MODES = (('file', ()), ('fold', ('-F',)), ('pipe', ('-F', '-P')),
         ('object', ('-C',)), ('object-fold', ('-C', '-F')))


def expected(text, data=(), bss=0, symbols=(START,), relocs=(), entry=1):
    return dict(text=tuple(text), data=tuple(data), bss=bss, symbols=list(symbols),
                relocs=list(relocs), entry=entry, integer_abi=0)


def rh(off, target, add, symbol=0):
    return (1, 2 if symbol else 1, target, off, symbol, add)


def direct_image(o):
    bases = (0, 0, len(o['text']), len(o['text']) + len(o['data']))
    image = list(o['text'] + o['data'])
    bitmap = [0] * ((len(image) + 35) // 36)
    for sec, typ, target, off, sym, add in o['relocs']:
        require(typ == 1 and sym == 0, 'direct oracle requires local RH18')
        i = bases[sec] + off
        image[i] = (image[i] & ~H) | ((bases[target] + add) & H)
        bitmap[i // 36] |= 1 << (35 - i % 36)
    _, kind, sec, value = o['symbols'][o['entry'] - 1]
    require(kind == 1, 'direct entry not defined')
    return tuple(image), tuple(bitmap), bases[sec] + value


def check_direct(path, o):
    w = words(path)
    n = w[1] >> 18
    hdr = len(w) - n - (n+35)//36
    image, bitmap, entry = direct_image(o)
    return (hdr in (2, 3) and n == len(image) and w[0] & H == entry
            and w[1] & H == o['bss'] and tuple(w[hdr:hdr+n]) == image
            and tuple(w[hdr+n:]) == bitmap)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('old-prefix', 'prefix', 'source', 'work'):
        p.add_argument('--' + name, type=Path, required=True)
    a = p.parse_args()
    w = a.work.resolve()
    w.mkdir(parents=True, exist_ok=False)
    old, new = (v.resolve() / 'bin/das' for v in (a.old_prefix, a.prefix))
    parent = json.loads(PARENT.read_text())
    require(sha(old) == parent['driver_selection']['as'], 'parent assembler drift')
    link = new.parent / 'dlink'
    require(sha(link) == parent['driver_selection']['dlink'], 'linker drift')
    cases = []
    # Forward targets in every section, with positive/negative addends,
    # use before and after the assignment, and optional declared globals.
    for target, delta, before, declared in itertools.product(
            (1, 2, 3), (-1, 0, 3), (False, True), (False, True)):
        e = 'later' + ('+%d' % delta if delta >= 0 else str(delta))
        equ = '.equ X,' + e + '\n'
        src = HEAD + ('.global later\n' if declared else '')
        src += '.word X\n' + equ if before else equ + '.word X\n'
        src += {1:'later: .word 0\n', 2:'.data\nlater: .word 0\n',
                3:'.bss\nlater: .block 1\n'}[target]
        off = 2 if target == 1 else 0
        symbols = (START, ('later', 1, target, off)) if declared else (START,)
        o = expected((HALT, 0, 0) if target == 1 else (HALT, 0),
                     (0,) if target == 2 else (), int(target == 3),
                     symbols, (rh(1, target, off + delta),))
        cases.append(('local-%d-%d-%d-%d' % (target,delta,before,declared), src, o, True))
    # Additional source-order, literal, chain and entry cases.
    cases.extend([
        ('reverse-chain', HEAD + '.word X\n.equ X,Y+1\n.equ Y,later+2\nlater: .word 0\n',
         expected((HALT,0,0),relocs=(rh(1,1,5),)), True),
        ('absolute-chain', HEAD + '.word X\n.equ X,Y+1\n.equ Y,Z+2\n.equ Z,7\n',
         expected((HALT,10)), True),
        ('export', HEAD+'.global X\n.equ X,later+1\n.word X\nlater: .word 0\n',
         expected((HALT,0,0),symbols=(START,('X',1,1,3)),relocs=(rh(1,1,3),)), True),
        ('forward-entry', '.text\n.entry X\n.equ X,start\n.word 0\nstart: HALT\n',
         expected((0,HALT),symbols=(('X',1,1,1),)), True),
        ('set-literals', HEAD+'.set X,later+1\nMOVE 1,[X]\n.set X,later+2\nMOVE 2,[X]\nlater: .word 0\n',
         expected((HALT,MOVE1,MOVE2,0,0,0),relocs=(rh(1,1,4),rh(2,1,5),rh(4,1,4),rh(5,1,5))), True),
        ('set-absolute-literals', HEAD+'.set X,Y+1\nMOVE 1,[X]\n.set X,Y+2\nMOVE 2,[X]\n.equ Y,7\n',
         expected((HALT,MOVE1,MOVE2,8,9),relocs=(rh(1,1,3),rh(2,1,4))), True),
        ('set-deferred-difference', HEAD+'.set X,later2-later1\nMOVE 1,[X]\nlater1: .word 0\nlater2: .word 0\n',
         expected((HALT,MOVE1,0,0,1),relocs=(rh(1,1,4),)), True),
        ('set-captured-equ', HEAD+'.set N,3\n.equ X,later+N\n.set N,7\n.word X\nlater: .word 0\n',
         expected((HALT,0,0),relocs=(rh(1,1,5),)), True),
        ('forward-difference', HEAD+'.equ X,later2-later1\n.word X\nlater1: .word 0\nlater2: .word 0\n',
         expected((HALT,1,0,0)), True),
        ('visibility', HEAD+'.ifndef X\n.equ X,later+1\n.else\n.error wrong\n.endif\n.ifdef X\n.word X\n.endif\nlater: .word 0\n',
         expected((HALT,0,0),relocs=(rh(1,1,3),)), True),
        ('same-base-layout', HEAD+'.equ X,later+1\n.if X-later-1\n.error wrong\n.endif\n.word X\nlater: .word 0\n',
         expected((HALT,0,0),relocs=(rh(1,1,3),)), True),
        ('known-data-layout', HEAD+'.data\nlater: .word 0\n.equ X,later\n.text\n.word X\n.word 0\n',
         expected((HALT,0,0),(0,),relocs=(rh(1,2,0),)), True),
        ('numeric-local', HEAD+'.equ X,.1+1\n.word X\n%L1: .word 0\n',
         expected((HALT,0,0),relocs=(rh(1,1,3),)), True),
        ('explicit-import', HEAD+'.extern external\n.equ X,external+2\n.word X\n',
         expected((HALT,0),symbols=(START,EXT),relocs=(rh(1,0,2,2),)), False),
        ('implicit-import', HEAD+'.equ X,external+2\n.word X\n',
         expected((HALT,0),symbols=(START,EXT),relocs=(rh(1,0,2,2),)), False),
        ('import-layout', HEAD+'.extern external\n.equ X,external+2\n.if X-external-2\n.error wrong\n.endif\n.word X\n',
         expected((HALT,0),symbols=(START,EXT),relocs=(rh(1,0,2,2),)), False),
        ('external-chain', HEAD+'.equ X,Y+1\n.equ Y,external+1\n.word X\n',
         expected((HALT,0),symbols=(START,EXT),relocs=(rh(1,0,2,2),)), False),
    ])
    negatives = [
        ('cycle', HEAD+'.equ X,Y+1\n.equ Y,X+1\n.word X\n'),
        ('self', HEAD+'.equ X,X+1\n.word X\n'),
        ('duplicate', HEAD+'.equ X,later\n.equ X,later\nlater: HALT\n'),
        ('duplicate-label', HEAD+'.equ X,later\nX: HALT\nlater: HALT\n'),
        ('future-set', HEAD+'.equ X,N+1\n.set N,7\n.word X\n'),
        ('layout', HEAD+'.equ X,later\n.if X\n.word 1\n.endif\nlater: HALT\n'),
        ('missing-numeric', HEAD+'.equ X,.91+1\n.word X\n'),
    ]
    cases.extend((name, src, None, True) for name,src in negatives)
    # The independent fixed provider gives true imports a known absolute base.
    provider_src = w/'provider.s'
    provider_src.write_text('.text\n.global external\n.equ external,04000\n', encoding='ascii')
    provider = w/'provider.dobj'
    provider_o = expected((),symbols=(('external',1,0,0o4000),),entry=0)
    require(run([new,'-C','-O',provider,provider_src],w/'provider.log'), 'provider assembly')
    require(obj(provider)==provider_o, 'provider oracle')
    jobs = [(case, mode) for case,mode in itertools.product(cases,MODES)
            if case[3] or '-C' in mode[1]]
    def cell(task):
        (name,src,o,_),(mode,flags) = task
        d = w/(name+'-'+mode)
        d.mkdir()
        source = d/'probe.s'
        source.write_text(src,encoding='ascii')
        row = dict(name=name,mode=mode,valid=o is not None,expected=o)
        for tag,das in (('old',old),('new',new)):
            isobj = '-C' in flags
            output = d/(tag+('.dobj' if isobj else '.dxr'))
            ok = run([das,*flags,'-O',output,source],d/(tag+'.log'))
            correct = o is None and not ok and not output.exists()
            actual = None
            if ok and o is not None:
                if isobj:
                    actual = obj(output)
                    correct = actual==o
                else:
                    actual = words(output)
                    correct = check_direct(output,o)
            require(tag!='new' or correct,str((name,mode,tag,o,actual)))
            row[tag]=dict(accepted=ok,correct=correct,sha256=sha(output) if ok else None)
        if o is not None and '-C' in flags:
            external = any(s[1]==2 for s in o['symbols'])
            objects = [o]+([provider_o] if external else [])
            paths = [d/'new.dobj']+([provider] if external else [])
            defs = {s:(i,sec,v) for i,x in enumerate(objects)
                    for s,k,sec,v in x['symbols'] if k==1}
            row['links']=[]
            for base in (0,0o1000):
                image=d/('link-%o.dxr'%base)
                want,_,_=L['expected'](objects,defs,base)
                require(run([link,'-b','0%o'%base,'-o',image,*paths],
                            image.with_suffix('.log')), 'link '+str(d))
                require(words(image)==want,'linked image '+str(d))
                row['links'].append(dict(base=base,sha256=sha(image)))
        return row
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows=list(pool.map(cell,jobs))
    # Run the actual relocated instructions on both PDP-6 models.
    fixture=ROOT/'misc/das/dxr-forward-assignment-v153.s'
    G=L['G']
    guest=G['guests']
    base=0o1000
    exp=[base+8,base+9,9]
    guest.__globals__['EXPECTED']=exp
    executions=[]
    for mode,flags in MODES:
        direct='-C' not in flags
        d=w/('guest-'+mode)
        d.mkdir()
        image=d/'guest.dxr'
        mapping=d/'guest.map'
        output=image if direct else d/'guest.dobj'
        cmd=[new,'-B',*flags]
        if direct:
            cmd+=['-L',mapping]
        require(run(cmd+['-O',output,fixture],d/'assemble.log'),'guest assembly')
        if not direct:
            require(run([link,'-b','01000','-o',image,'-M',mapping,output],
                        d/'link.log'),'guest link')
        address=G['labels'](mapping)['results_v153']+(base if direct else 0)
        n,actual=guest(new.parent,d,image,direct,address)
        require(actual==exp,'guest mismatch '+str((mode,actual,exp)))
        executions.append(dict(mode=mode,actual=actual,words=n,sha256=sha(image)))
    report=dict(schema='das-forward-assignment-v153',parent_sha256=sha(PARENT),
                source_sha256=sha(a.source),tool_sha256=sha(Path(__file__)),
                old_das_sha256=sha(old),das_sha256=sha(new),
                das2_sha256=sha(new.with_name('das2')),link_sha256=sha(link),
                rows=rows,fixture_sha256=sha(fixture),executions=executions,
                expected_guest=exp,oracle_sha256={k:sha(ROOT/'tools'/k) for k in (
                    'test-dlink-lh18-dxr-v149.py','audit-pdp6-gcc-price-forms-v7.py',
                    'test-das-signed-immediate-opaque-skip-v143.py')},
                tools_sha256={k:sha(new.parent/k) for k in
                    ('dlink','dxrconvert','pdp6-aap-batch-v1','pdp6')},
                source_complete=False,deployment_ready=False)
    (w/'results-v153.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n',
                                      encoding='ascii')
    print(len(rows),'assignment cells;',sum(len(r.get('links',[])) for r in rows),
          'linked images;',sum(not r['old']['correct'] for r in rows),'old failures;',len(executions)*2*len(exp),'guest comparisons; PASS')


if __name__ == '__main__':
    main()
