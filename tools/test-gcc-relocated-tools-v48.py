#!/usr/bin/env python3
"""Verify a bare GCC installation selects tools from its relocated tree.

Copy the driver, assembler, linker and compiler libraries while the original
bootstrap remains present. Host PATH decoys must never be invoked. Explicit
-B selections must still take precedence over the installed tool links.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def main():
    prefix = Path(os.environ['PDP10_PREFIX']).resolve()
    tmp = Path(os.environ.get('TMPDIR') or Path.home() / 'tmp')
    tmp.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='gcc-relocated-tools-v48.', dir=tmp))
    print('Evidence:', work, flush=True)
    tree = work / 'relocated-v48'
    bindir = tree / 'bin'
    bindir.mkdir(parents=True)
    target = 'pdp10-dec-none'
    librel = Path('lib/gcc-lib') / target / '3.2'
    lib = tree / librel
    shutil.copytree(prefix / librel, lib, symlinks=True)
    for name in (target+'-gcc', 'das', 'das2', 'dlink'):
        shutil.copy2(prefix/'bin'/name, bindir/name)
    # Model the official same-prefix installation, without inheriting any
    # absolute bootstrap links from the source installation.
    (bindir/(target+'-as')).symlink_to('das')
    for name, target_name in (('as',target+'-as'), ('dlink','dlink')):
        p = lib/name
        if p.is_symlink() or p.exists(): p.unlink()
        p.symlink_to('../../../../bin/'+target_name)
    gcc = bindir/(target+'-gcc')
    env = dict(os.environ, PDP10_PREFIX=str(tree))
    for name in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH'):
        env.pop(name,None)
    poison = work/'poison'; poison.mkdir()
    marker = work/'unexpected-tool'
    for name in ('as','dlink'):
        p = poison/name
        p.write_text('#!/bin/sh\necho unexpected >> "%s"\nexit 91\n'%marker,encoding='ascii')
        p.chmod(0o755)
    env['PATH']=str(poison)+os.pathsep+os.defpath
    def run(*args):
        p=subprocess.run([gcc,*args],env=env,cwd=work,capture_output=True,text=True,timeout=60)
        assert p.returncode==0,(args,p.stdout,p.stderr)
        assert not marker.exists(),'host PATH tool executed'
        return p.stdout.strip()
    for name,want in (('as',bindir/'das'),('dlink',bindir/'dlink'),('cc1',lib/'cc1')):
        actual=Path(run('-print-prog-name='+name))
        assert actual.is_file() and actual.samefile(want),(name,actual,want)
    override=work/'explicit-b';override.mkdir()
    for name,want in (('as',bindir/'das'),('dlink',bindir/'dlink')):
        shutil.copy2(want,override/name)
        actual=Path(run('-B'+str(override)+'/', '-print-prog-name='+name))
        assert actual.samefile(override/name),(name,actual)
    src=work/'probe-v48.c'
    src.write_text('long long divide(long long a, long long b) { return a/b; }\nint main(void) { return 0; }\n',encoding='ascii')
    for arch in ('base','166'):
        for bits in (71,72):
            directory=lib/('pdp6' if arch=='166' else '.')/('raw72' if bits==72 else '.')
            flags=('-march='+arch,'-mlong-long-%dbit'%bits)
            assert Path(run(*flags,'-print-libgcc-file-name')).samefile(directory/'libgcc.a')
            obj=work/('probe-%s-%d.dobj'%(arch,bits));image=work/('probe-%s-%d.dxr'%(arch,bits))
            run(*flags,'-O2','-c',src,'-o',obj)
            run(*flags,obj,'-o',image)
            assert obj.stat().st_size>0 and image.stat().st_size>0
    print('PASS relocated assembler, linker, cc1, explicit -B, and all four architecture/ABI links')


if __name__=='__main__':
    main()
