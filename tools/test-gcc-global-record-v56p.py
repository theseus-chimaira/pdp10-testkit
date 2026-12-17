#!/usr/bin/env python3
"""Run native record/pointer regressions through the dedicated KL10B loader."""
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('extended',ROOT/'tools/test-kl10b-extended-link-v56m.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


def main():
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='pdp10-global-record-v56p-',dir=tmp))
    prefix=Path(os.environ['PDP10_PREFIX'])/'bin'
    tools=Path(os.environ.get('DOBJ2_TOOLS') or prefix)
    linker=Path(os.environ.get('P10X_LINKER') or prefix/'dlink')
    gcc=Path(os.environ.get('PDP10_GCC_OVERRIDE') or prefix/'pdp10-dec-none-gcc')
    def run(cmd):
        p=subprocess.run(list(map(str,cmd)),capture_output=True,text=True,timeout=30)
        if p.returncode:raise AssertionError((cmd,p.stderr,work))
        return p.stdout
    crt=work/'crt.s';crt.write_text('.text\n.entry start\n.globl start,done\n.extern main\nstart:\n move 17,[GIW 4001000]\n pushj 17,@[GIW main]\n movei 6,765\ndone: halt 0\n')
    startup=work/'crt.dobj';run([tools/'das','-C','-O',startup,crt])
    libgcc=run([gcc,'-print-libgcc-file-name']).strip()
    cases=[('record',ROOT/'tests/codegen/kl10/gcc-global-record-pointer-v56p.c',{'fail_id':0,'result':765}),
           ('switch',ROOT/'tests/semantic/base/base_switch_byteptr_live.c',{'fail_id':0,'got':29,'got1':60,'got2':42,'got3':49})]
    for name,src,oracle in cases:
        for opt in ('O0','O1','O2','Os'):
            case=work/(name+'-'+opt);case.mkdir()
            asm=case/'test.s';obj=case/'test.dobj';image=case/'test.p10x';mp=case/'test.map'
            print('RUN',case,flush=True)
            run([gcc,'-march=kl10','-mextended','-'+opt,'-S',src,'-o',asm])
            run([tools/'das','-C','-O',obj,asm])
            run([linker,'--extended','1001000','2001000','3001000','-o',image,'-M',mp,startup,obj,libgcc])
            syms={n:int(v,8) for n,v in (l.split() for l in mp.read_text().splitlines())}
            m.execute(image,case,{syms[n]:v for n,v in oracle.items()},syms['done'],steps=100000)
    # Packed full-word fields crossing physical words, including a real
    # section carry. Keep the existing 71/72 integer ABI selection.
    extra = {}
    final = {}
    mask = (1 << 36) - 1
    initial = 0o321076543210
    for pos, address, value in ((9, 0o5777777, 0o112233445566),
                                (18, 0o6777777, 0o223344556677),
                                (27, 0o7777777, 0o334455667700)):
        left = (mask << (36 - pos)) & mask
        right = (1 << (36 - pos)) - 1
        def pair(v):
            return ((0o654321076543 & left) | (v >> pos),
                    ((v << (36 - pos)) & mask) | (0o765432107654 & right))
        extra[address], extra[address + 1] = pair(initial)
        final[address], final[address + 1] = pair(value)
        for guard in (address - 1, address + 2):
            extra[guard] = final[guard] = 0o525252525252
    # Copy oracles expressed in C storage-unit coordinates (9 bits),
    # independent of the target selector or emitted copy instructions.
    block_seed = {}
    block_final = {}
    for src, dst, start_src, start_dst, count in (
            (0o5777777, 0o6777777, 0, 0, 6),
            (0o11777777, 0o7777777, 2, 3, 5),
            (0o15777777, 0o13777777, 0, 2, 6)):
        for addr, words in ((src, (0o123456701234, 0o765432107654)),
                            (dst, (0o654321076543, 0o234567012345))):
            block_seed.update({addr-1:0o525252525252, addr:words[0],
                               addr+1:words[1], addr+2:0o252525252525})
            block_final.update({a:block_seed[a] for a in range(addr-1, addr+3)})
        for i in range(count):
            a, j = divmod(start_src+i, 4)
            b, k = divmod(start_dst+i, 4)
            value = (block_seed[src+a] >> (27-9*j)) & 0o777
            shift = 27-9*k
            block_final[dst+b] = ((block_final[dst+b] & ~(0o777 << shift))
                                  | (value << shift))
    packed = (
        ('packed-union', ROOT/'tests/semantic/regression/gcc-pdp6-packed-union-width-v192.c', {}, {}),
        ('packed-crossing', ROOT/'tests/codegen/kl10/gcc-global-packed-crossing.c', extra, final),
        ('packed-named', ROOT/'tests/semantic/regression/gcc-pdp6-packed-named-v187.c', {}, {}),
        ('packed-param-array', ROOT/'tests/semantic/regression/gcc-pdp6-packed-param-array-v189.c', {}, {}),
        ('packed-double-words', ROOT/'tests/semantic/regression/gcc-packed-double-words-v60d.c', {}, {}),
        ('packed-pair-access', ROOT/'tests/semantic/regression/gcc-pdp6-packed-pair-access-v198.c', {}, {}),
        ('packed-param-pair', ROOT/'tests/semantic/regression/gcc-pdp6-packed-param-pair-v196.c', {}, {}),
        ('packed-wide-grid', ROOT/'tests/semantic/regression/gcc-pdp6-packed-wide-grid-v203.c', {}, {}),
        ('wide-bitfield-words', ROOT/'tests/semantic/regression/gcc-wide-bitfield-words-v60b.c', {}, {}),
        ('wide-bitfield-watch', ROOT/'tests/semantic/regression/gcc-wide-bitfield-watch-v1467.c', {}, {}),
        ('wide-bitfield-static', ROOT/'tests/semantic/regression/gcc-wide-bitfield-static-v60b.c', {}, {}),
        ('packed-memory-home', ROOT/'tests/semantic/regression/gcc-pdp6-packed-memory-home-v867.c', {}, {}),
        ('packed-double-continuous', ROOT/'tests/semantic/regression/gcc-packed-double-continuous-v60d.c', {}, {}),
        ('packed-pointer-continuous', ROOT/'tests/semantic/regression/gcc-packed-pointer-continuous-v60c.c', {}, {}),
        ('continuous-record', ROOT/'tests/codegen/kl10/gcc-global-continuous-record.c', {}, {}),
        ('packed-convert', ROOT/'tests/semantic/regression/gcc-pdp6-packed-convert-v27.c', {}, {}),
        ('packed-block-copy', ROOT/'tests/codegen/kl10/gcc-global-packed-block-copy.c', block_seed, block_final),
    )
    for name, src, seed, expected in packed:
        for abi in (71, 72):
            for opt in ('O0','O1','O2','Os'):
                case=work/('%s-%d-%s' % (name,abi,opt));case.mkdir()
                asm=case/'test.s';obj=case/'test.dobj';image=case/'test.p10x';mp=case/'test.map'
                flags=['-march=kl10','-mextended','-mlong-long-%dbit'%abi,'-'+opt,
                       '-std=c99','-fno-builtin','-fno-common','-ffreestanding']
                archive=run([gcc,*flags,'-print-libgcc-file-name']).strip()
                print('RUN',case,flush=True)
                run([gcc,*flags,'-S',src,'-o',asm])
                run([tools/'das','-C','-O',obj,asm])
                libraries=[archive]
                if name == 'packed-wide-grid':
                    # The normal freestanding C archive supplies memcpy for
                    # the large by-value aggregate, with the selected ABI.
                    libraries.append(run([gcc,*flags,'-print-file-name=freestanding/libp10c.a']).strip())
                run([linker,'--extended','1001000','2001000','3001000',
                     '--integer-abi=%d'%abi,'-o',image,'-M',mp,startup,obj,*libraries])
                syms={n:int(v,8) for n,v in (l.split() for l in mp.read_text().splitlines())}
                probes=dict(expected);probes[syms['fail_id']]=0
                # The independent bitwise pair-layout oracle is intentionally slow.
                steps=10000000 if name in ('packed-pair-access', 'packed-memory-home', 'packed-wide-grid', 'wide-bitfield-words', 'wide-bitfield-watch', 'wide-bitfield-static') else 100000
                m.execute(image,case,probes,syms['done'],steps=steps,extra_words=seed)
    print('PASS native global record and pointer regressions',work,flush=True)


if __name__=='__main__':main()
