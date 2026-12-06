#!/usr/bin/env python3
"""Check local byte-pointer adjustment tables and remaining callable helpers.

The local pointer difference is affine between product high-word boundaries.
Check every such interval, and run its endpoints through the real hardware
instruction sequence with the actual archive tables. Extended pointers are
not part of the PDP-6 address model.
"""
import argparse
import importlib.util
import itertools
import os
from pathlib import Path
import subprocess
import tempfile

from compiler_stdlib_prefix_v1 import prepare_script_prefix

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    'audit_v7', Path(__file__).with_name('audit-pdp6-gcc-price-forms-v7.py'))
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
B = 1 << 35
MASK = (1 << 36) - 1
MAXADDR = (1 << 18) - 1


def signed(w):
    return w - (1 << 36) if w & B else w


def table_cases(archive):
    """Prove each interval using its fixed high limb and unit slope."""
    intervals = total = 0
    cases = []
    for width in (6, 7, 8, 9, 18):
        slots = 36 // width
        symbol = '%BADL' + ('H' if width == 18 else str(width))
        obj = archive['members'][archive['index'][symbol]]
        assert not obj['text'] and not obj['relocs'] and not obj['entry']
        name, kind, section, offset = obj['symbols'][0]
        assert (name, kind, section) == (symbol, 1, 2)
        reached = set()
        for i,j in itertools.product(range(slots), repeat=2):
            # For canonical local pointers with I=X=0, size cancels.
            # Product = 2*slots * ((P_i-P_j)*2^30 + word_delta).
            constant = (j-i) * width * (1 << 30)
            factor = 2 * slots
            lo = -MAXADDR
            while lo <= MAXADDR:
                prod = factor * (constant + lo)
                hi = prod // B
                # Last integer delta before the next high-limb boundary.
                end = min(MAXADDR, ((hi+1)*B-1)//factor-constant)
                assert lo <= end
                idx = offset + hi
                assert 0 <= idx < len(obj['data'])
                reached.add(hi)
                fix = signed(obj['data'][idx])
                # Within the interval the product sign is fixed. ASH
                # of the low limb by -1 has slope slots, exactly the
                # slope of the independent byte-coordinate difference.
                for d in sorted({lo,end}):
                    x = factor * (constant+d)
                    assert x//B == hi
                    low = x % B - (B if x < 0 else 0)
                    expected = slots*d+i-j
                    assert low//2+fix == expected, (symbol,i,j,d,hi)
                    p = ((36-width*(i+1))<<30)|(width<<24)|max(d,0)
                    q = ((36-width*(j+1))<<30)|(width<<24)|max(-d,0)
                    cases.append((symbol,p,q,factor,expected))
                intervals += 1
                total += end-lo+1
                lo = end+1
        print(symbol, 'reachable indices', sorted(reached), flush=True)
    print('Local domains:',intervals,'affine intervals,',total,
          'slot/difference combinations,',len(cases),'endpoint witnesses',flush=True)
    return cases


def table_asm(cases):
    lines = ['.text','.globl main','main:']
    for i,(symbol,p,q,factor,expected) in enumerate(cases,1):
        lines += [' movei 1,%o'%i,' movem 1,fail_id',
                  ' move 1,[0%o]'%p,' sub 1,[0%o]'%q,
                  ' muli 1,%o'%factor,' ash 2,-1',
                  ' add 2,%s(1)'%symbol,
                  ' came 2,[0%o]'%(expected&MASK),' jrst failed']
    lines += [' setzm fail_id',' setz 1,',' popj 17,','failed:',
              ' movei 1,1',' popj 17,','.bss','.globl fail_id',
              'fail_id: .block 1']
    return '\n'.join(lines)+'\n'


def classify_compatibility(archive):
    """Check the retained data and non-required compatibility members.

    These checks describe the current bare-target archive, not support
    for extended addressing, C++ startup, or a new division ABI.
    """
    def member(name):
        return archive['members'][archive['index'][name]]

    extended = ('%BADX6','%BADX7','%BADX8','%BADX9','%BADXH')
    for name in extended:
        obj = member(name)
        assert not obj['text'] and obj['data'] and not obj['bss']
        assert not obj['relocs'] and not obj['entry']
    assert archive['index']['%BADX8']==archive['index']['%BADX9']
    assert len({archive['index'][n] for n in extended})==4

    obj = member('__clz_tab')
    # Generic CLZ uses bit lengths, not a table of leading-zero counts.
    assert not obj['data'] and not obj['bss'] and not obj['relocs']
    assert not obj['entry']
    assert [((w>>s)&511) for w in obj['text'] for s in (27,18,9,0)] == [n.bit_length() for n in range(256)]

    obj = member('__CTOR_LIST__')
    assert archive['index']['__CTOR_LIST__']==archive['index']['__DTOR_LIST__']
    assert not obj['text'] and not obj['data'] and obj['bss']==4
    assert not obj['relocs'] and not obj['entry']
    assert sorted(obj['symbols'])==[('__CTOR_LIST__',1,3,0),('__DTOR_LIST__',1,3,2)]

    obj = member('__udiv_w_sdiv')
    # MOVEI 1,0; POPJ 17, -- the generic no-sdiv_qrnnd dummy.
    # It does NOT implement unsigned division or write a remainder.
    assert obj['text']==(0o201040000000,0o263740000000)
    assert not obj['data'] and not obj['bss'] and not obj['relocs']
    assert not obj['entry']
    names = set(extended)|{'__clz_tab','__CTOR_LIST__','__DTOR_LIST__','__udiv_w_sdiv'}
    assert not any(n in names and k==2 for o in archive['members'].values()
                   for n,k,_,_ in o['symbols'])
    print('Seven compatibility/data members classified; no archive references',flush=True)


def verify(run, archives, names):
    roots = [audit.object_data(audit.words(p))
             for p in sorted(run.glob('p10run-*.dobj'))]
    assert len(roots) == 2
    objects,selected,defs = audit.resolve(roots,archives)
    tw,dw,bw,addresses,image = audit.replay_image(objects,defs,0o1000)
    actual = dict((s,int(a,8)) for s,a in (line.split() for line in
                  (run/'runtime-v32.map').read_text().splitlines()))
    w = audit.words(run/'runtime-v32.dxr')
    assert actual==addresses and w[0]&audit.HALF==0
    assert audit.replay_entry(objects,addresses,0o1000,tw+dw)==0o1000
    assert w[2]>>18==tw and w[1]>>18==tw+dw and w[1]&audit.HALF==bw
    assert list(w[3:3+tw+dw])==image
    for name in names:
        assert ('libgcc',archives['libgcc']['index'][name]) in selected


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--emulator',choices=('aap','simh'),default='aap')
    args = ap.parse_args()
    prefix = Path(os.environ['PDP10_PREFIX'])
    tmp = Path(os.environ.get('TMPDIR') or Path.home()/'tmp')
    tmp.mkdir(parents=True,exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='gcc-pdp6-runtime-tables-v32.',dir=tmp))
    active = prepare_script_prefix(work,prefix,'gcc')
    env = dict(os.environ,PDP10_PREFIX=str(active),P10PERF_AAP_V2='1')
    gcc = prefix/'bin/pdp10-dec-none-gcc'
    libgcc = Path(subprocess.check_output([gcc,'-march=pdp6','-print-libgcc-file-name'],
                                         env=env,text=True).strip())
    archives = {'libc':audit.archive(active/'lib/libc.a'),
                'libgcc':audit.archive(libgcc)}
    print('Evidence:',work,flush=True)
    print('libgcc',archives['libgcc']['sha256'],flush=True)
    classify_compatibility(archives['libgcc'])
    cases = table_cases(archives['libgcc'])
    src = work/'tables-v32.s'
    src.write_text(table_asm(cases),encoding='ascii')
    helper = work/'helpers-v32.s'
    subprocess.run([gcc,'-march=pdp6','-O2','-fno-builtin','-S',
                    ROOT/'misc/compat/gcc-pdp6-runtime-helpers-v32.c',
                    '-o',helper],env=env,check=True)
    for asm,names,extra in ((src,{row[0] for row in cases},
                             ['--expect','fail_id=0']),
                            (helper,{'__gcc_bcmp','__clear_cache'},[])):
        out = work/asm.stem
        with (work/(asm.stem+'.log')).open('w') as log:
            subprocess.run([prefix/'bin/p10run','--machine','pdp6',
                '--emulator',args.emulator,'--mode','deposit','--exec-mode','step',
                '--step-limit','3000000','--timeout','30','--workdir',out,
                '--name','runtime-v32','--expect','__test_exit=0',*extra,
                ROOT/'support/crt0-upstream-v1.s',asm],
                env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
        verify(out,archives,names)
        print('PASS',asm.stem,args.emulator,flush=True)


if __name__=='__main__':
    main()
