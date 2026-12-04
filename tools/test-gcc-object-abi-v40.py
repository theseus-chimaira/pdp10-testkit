#!/usr/bin/env python3
"""Validate ABI tags in DOBJ, DARC and host links without guest overhead.

Use the actual compiler, assembler and both host linker implementations.
Legacy untagged inputs are permitted but cannot prove ABI compatibility.
"""
import argparse
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ref = runpy.run_path(str(ROOT/'tools/test-gcc-raw72-div-v36.py'))
audit = ref['audit']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host-tools', type=Path,
                        help='also validate DAIMOS host DOBJ2A/DOBJ3A tools')
    parser.add_argument('--legacy-tools', type=Path,
                        help='verify that older readers reject tagged input')
    args = parser.parse_args()
    prefix = Path(os.environ['PDP10_PREFIX'])
    tools = prefix/'bin'
    gcc = tools/'pdp10-dec-none-gcc'
    tmp = Path(os.environ.get('TMPDIR') or Path.home()/'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='gcc-object-abi-v40.', dir=tmp))
    env = dict(os.environ, PATH=str(tools)+os.pathsep+os.environ.get('PATH',''))
    print('Evidence:',work,flush=True)
    total = 0

    def run(tag, cmd, error=None):
        nonlocal total
        proc = subprocess.run(list(map(str,cmd)), cwd=work, env=env,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, timeout=60)
        (work/(tag+'.log')).write_text(proc.stdout,encoding='utf-8')
        assert (proc.returncode != 0) == (error is not None), (tag,proc.stdout)
        if error:
            assert error in proc.stdout,(tag,proc.stdout)
        total += 1
        return proc.stdout

    def asm(tag, source, flags=(), error=None):
        src = work/(tag+'.s')
        obj = work/(tag+'.dobj')
        src.write_text(source,encoding='ascii')
        run(tag,[tools/'das',*flags,'-C','-O',obj,src],error)
        return obj

    def link(bin_dir, tag, objects, flags=(), error=None):
        out = work/(tag+'.dxr')
        run(tag,[bin_dir/'dlink',*flags,'-o',out,*objects],error)
        if error is not None:
            assert not out.exists()
        return out

    def read(obj):
        return audit.object_data(audit.words(obj))

    neutral = asm('neutral-v40','.text\n.globl extra\nextra: popj 17,\n')
    caller = '.text\n.globl start\n.entry start\nstart: pushj 17,callee\n popj 17,\n'
    callee = '.text\n.globl callee\ncallee: movei 1,7\n popj 17,\n'
    callers = {bits:asm('caller-%d-v40'%bits,'.abi '+name+'\n'+caller)
               for bits,name in ((71,'native71'),(72,'raw72'))}
    callees = {bits:asm('callee-%d-v40'%bits,'.abi '+name+'\n'+callee,('-F',))
               for bits,name in ((71,'native71'),(72,'raw72'))}
    old_caller = asm('legacy-caller-v40',caller)
    old_callee = asm('legacy-callee-v40',callee,('-F',))
    for bits in (71,72):
        assert read(callers[bits])['integer_abi']==bits
        assert read(callees[bits])['integer_abi']==bits
        for obj,old in ((callers[bits],old_caller),(callees[bits],old_callee)):
            w=list(audit.words(obj))
            w[0]=audit.sixbit('DOBJ1 '); w[3]&=~audit.HALF
            assert tuple(w)==audit.words(old),'tag added target or object words'
    asm('bad-tag-v40','.abi other\n'+callee,error='integer ABI')
    asm('conflict-tag-v40','.abi raw72\n.abi native71\n'+callee,error='integer ABI')
    dup=asm('repeat-tag-v40','.abi raw72\n.abi RAW72\n'+callee)
    assert read(dup)['integer_abi']==72

    # Malformed tags fail instead of being treated as an untagged object.
    bad=[]
    for i,(magic,abi) in enumerate((('DOBJ1A',0),('DOBJ1A',73),('DOBJ1 ',72))):
        w=list(audit.words(callers[72])); w[0]=audit.sixbit(magic)
        w[3]=(w[3]&~audit.HALF)|abi
        obj=work/('malformed-%d-v40.dobj'%i)
        obj.write_bytes(b''.join(x.to_bytes(8,'little') for x in w)); bad.append(obj)

    variants=[('tools',tools)]
    if args.host_tools is not None:
        variants.append(('daimos',args.host_tools))
    for label,bin_dir in variants:
        def tag(s): return label+'-'+s+'-v40'
        baseline=link(bin_dir,tag('legacy'),[old_caller,old_callee,neutral])
        extract_baseline=link(bin_dir,tag('legacy-extract-order'),[old_caller,neutral,old_callee])
        for bits in (71,72):
            good=link(bin_dir,tag('good-%d'%bits),[callers[bits],callees[bits],neutral])
            assert good.read_bytes()==baseline.read_bytes()
            wrong=72 if bits==71 else 71
            link(bin_dir,tag('mixed-%d'%bits),[callers[bits],callees[wrong]],error='integer ABI mismatch')
            link(bin_dir,tag('explicit-wrong-%d'%bits),[callees[bits]],
                 ('--integer-abi=%d'%wrong,),error='integer ABI mismatch')
            arc=work/(tag('arc-%d'%bits)+'.a')
            run(tag('archive-%d'%bits),[bin_dir/'darc','-o',arc,callees[bits]])
            a=audit.archive(arc)
            assert a['members'][a['index']['callee']]==read(callees[bits])
            selected=link(bin_dir,tag('extract-%d'%bits),[callers[bits],arc,neutral])
            assert selected.read_bytes()==extract_baseline.read_bytes()
            link(bin_dir,tag('extract-wrong-%d'%bits),[callers[wrong],arc],error='integer ABI mismatch')
            # An unused incompatible archive member must not reject a link.
            unused=link(bin_dir,tag('unused-%d'%bits),[callers[wrong],callees[wrong],arc,neutral])
            assert unused.read_bytes()==baseline.read_bytes()
            package=work/(tag('package-%d'%bits)+'.dobj')
            link(bin_dir,tag('package-link-%d'%bits),[callers[bits],callees[bits]],
                 ('-R',package,'-N','module','-X','start'))
            assert read(package)['integer_abi']==bits
            link(bin_dir,tag('package-wrong-%d'%bits),[package],
                 ('--integer-abi=%d'%wrong,),error='integer ABI mismatch')
            assert 'integer ABI: %d'%bits in run(tag('dump-%d'%bits),[bin_dir/'pdp10-objdump',callees[bits]])
            run(tag('fold-%d'%bits),[bin_dir/'p10fold',callers[bits],callees[bits]])
            run(tag('super-%d'%bits),[bin_dir/'p10super',callers[bits],callees[bits]])
        for i,obj in enumerate(bad):
            run(tag('malformed-%d'%i),[bin_dir/'darc','-o',work/(tag('bad-%d'%i)+'.a'),obj],error='invalid DOBJ')
    if args.host_tools is not None:
        # Exercise real extended relocations; unmodified relocation kind,
        # symbols, data and header lengths must survive tagged archiving.
        for version,source,flags in ((2,'.text\n.globl start\n.entry start\nstart: popj 17,\n.data\n.globl x\nx: GIW x+1000000\n',('--extended','1001000','2001000','3001000')),
                                    (3,'.text\n.globl start\n.entry start\nstart: popj 17,\n.data\n.globl x\nx: .word %WORD36(x,1)\n',('-b','1000'))):
            old=asm('extended-%d-legacy-v40'%version,source)
            new=asm('extended-%d-tagged-v40'%version,'.abi raw72\n'+source)
            w=list(audit.words(new))
            assert w[0]==audit.sixbit('DOBJ%dA'%version) and w[3]&audit.HALF==72
            w[0]=audit.sixbit('DOBJ%d '%version);w[3]&=~audit.HALF
            assert tuple(w)==audit.words(old)
            archive=work/('extended-%d-v40.a'%version)
            run('extended-%d-archive-v40'%version,[args.host_tools/'darc','-o',archive,new])
            aw=audit.words(archive)
            off=aw[2]>>18
            assert aw[off]==len(w) and aw[off+1:off+1+len(w)]==audit.words(new)
            x=link(args.host_tools,'extended-%d-legacy-link-v40'%version,[old],flags)
            y=link(args.host_tools,'extended-%d-tagged-link-v40'%version,[new],flags)
            assert x.read_bytes()==y.read_bytes()
            link(args.host_tools,'extended-%d-wrong-v40'%version,[new],(*flags,'--integer-abi=71'),error='integer ABI mismatch')
    if args.legacy_tools is not None:
        run('legacy-reader-v40',[args.legacy_tools/'darc','-o',work/'legacy-reject-v40.a',callers[72]],error='invalid DOBJ')
        link(args.legacy_tools,'legacy-linker-v40',[callers[72],callees[72]],error='unknown input format')

    # Test the actual driver, compiler -S path, and both ABI flag orders.
    src=work/'main-v40.c'; src.write_text('int main(void) { return 0; }\n',encoding='ascii')
    objects={}
    for i,(bits,flags) in enumerate(((71,()),(71,('-mlong-long-71bit',)),
                  (72,('-mlong-long-72bit',)),(72,('-mlong-long-72bit','-mlong-long-71bit')),
                  (72,('-mlong-long-71bit','-mlong-long-72bit')))):
        obj=work/('gcc-%d-v40.dobj'%i); assembly=work/('gcc-%d-v40.s'%i)
        run('gcc-c-%d-v40'%i,[gcc,*flags,'-c',src,'-o',obj])
        run('gcc-s-%d-v40'%i,[gcc,*flags,'-S',src,'-o',assembly])
        assert read(obj)['integer_abi']==bits
        assert '.abi '+('raw72' if bits==72 else 'native71') in assembly.read_text()
        objects[bits]=obj
        run('driver-good-%d-v40'%i,[gcc,*flags,'-o',work/('gcc-%d-v40.dxr'%i),obj])
    for bits,obj in objects.items():
        wrong=72 if bits==71 else 71
        run('driver-wrong-%d-v40'%bits,[gcc,'-mlong-long-%dbit'%wrong,'-o',work/('gcc-wrong-%d-v40.dxr'%bits),obj],error='integer ABI mismatch')
        lib=Path(subprocess.check_output([gcc,'-mlong-long-%dbit'%bits,'-print-libgcc-file-name'],env=env,text=True).strip())
        a=audit.archive(lib)
        assert all(m['integer_abi']==bits or (m['integer_abi']==0 and any(s[0]=='abort' for s in m['symbols'])) for m in a['members'].values())
    for bits,opposite in ((71,72),(72,71)):
        src=work/('gcc-asm-%d-v40.s'%bits)
        run('runner-asm-%d-v40'%bits,[gcc,'-mlong-long-%dbit'%bits,'-S',
            work/'main-v40.c','-o',src])
        run('runner-wrong-%d-v40'%bits,[tools/'p10run','--machine','pdp6',
            '--emulator','aap','--mode','deposit','--exec-mode','step',
            '--gcc-extra','-mlong-long-%dbit'%opposite,'--workdir',
            work/('runner-wrong-%d-v40'%bits),ROOT/'support/crt0-upstream-v1.s',src],
            error='integer ABI mismatch')
    print('%d command checks PASS; tagged and untagged linked images identical'%total,flush=True)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
