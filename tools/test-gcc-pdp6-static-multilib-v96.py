#!/usr/bin/env python3
"""Verify static architecture x integer-ABI libgcc selection.

The driver, direct DLINK and p10run must select the same real archive.
Check independent extraction and link replay, including mixed objects,
old object readers, missing selected archives and integer ABI rejection.
No alternate runtime dispatch or target metadata is needed.
"""
import argparse
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
audit = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-abi-v30.py'))['audit']
LIBREL = Path('lib/gcc-lib/pdp10-dec-none/3.2')
OPS = {'__adddf3', '__subdf3', '__muldf3', '__divdf3', '__negdf2'}


def run(cmd, env, log=None, error=None):
    p = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=60)
    if log is not None:
        log.write_text(p.stdout+p.stderr)
    if error is None:
        assert p.returncode == 0, (cmd,p.stdout,p.stderr)
    else:
        assert p.returncode != 0 and error in p.stderr, (cmd,p.stdout,p.stderr)
    return p.stdout.strip()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--legacy-prefix',type=Path,help='optional pre-multilib compiler for old object input')
    args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX']).resolve();bin=prefix/'bin';gcc=bin/'pdp10-dec-none-gcc'
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp');tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-static-multilib-v96.',dir=tmp));print('Evidence:',work,flush=True)
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    for key in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH'):env.pop(key,None)
    want_dirs={('base',71):'.',('base',72):'raw72',('pdp6',71):'pdp6',('pdp6',72):'pdp6/raw72'}
    assert set(run([gcc,'-print-multi-lib'],env).splitlines())=={'.;','raw72;@mlong-long-72bit','pdp6;@march=166','pdp6/raw72;@march=166@mlong-long-72bit'}
    paths={};archives={}
    for (arch,bits),directory in want_dirs.items():
        flags=['-march='+arch,'-mlong-long-%dbit'%bits]
        lib=Path(run([gcc,*flags,'-print-libgcc-file-name'],env)).resolve()
        assert lib.samefile(prefix/LIBREL/directory/'libgcc.a')
        assert run([gcc,*flags,'-print-multi-directory'],env)==directory
        ar=audit.archive(lib);paths[arch,bits]=lib;archives[arch,bits]=ar
        assert all(m['integer_abi']==bits or (m['integer_abi']==0 and any(s[0]=='abort' for s in m['symbols'])) for m in ar['members'].values())
        assert ar['index']['__adddf3']==ar['index']['__subdf3']
        assert ar['index']['__fixdfsi']==ar['index']['__fixunsdfsi']
        conv=ar['members'][ar['index']['__fixdfsi']]
        assert len(conv['text'])==40 and not conv['data'] and not conv['bss']
        assert not any(k==2 for _,k,_,_ in conv['symbols'])
        offsets={ar['index'][sym] for sym in OPS};assert len(offsets)==4
        sizes=[len(ar['members'][ar['index'][sym]]['text']) for sym in ('__adddf3','__negdf2','__muldf3','__divdf3')]
        assert sum(sizes)==(395 if arch=='pdp6' else 903),sizes
        assert all(not ar['members'][off]['data'] and not ar['members'][off]['bss'] for off in offsets)
        print(arch,bits,'members',len(ar['members']),'arithmetic words',sum(sizes),flush=True)
    assert all(ar['index'].keys()==archives['base',71]['index'].keys() for ar in archives.values())
    # Distinct output units and volatile storage prevent constant folding.
    src=work/'caller-v96.c';src.write_text('''typedef union { double d; unsigned int w[2]; } D;
extern double operation(double,double);
static volatile D a,b;
volatile unsigned fail_id;
int main(void) { D r; a.w[0]=0201400000000U; a.w[1]=0;
 b.w[0]=0202400000000U; b.w[1]=0; r.d=operation(a.d,b.d);
 if (r.w[0]!=0202400000000U || r.w[1]) { fail_id=1; return 1; }
 fail_id=0; return 0; }
''',encoding='ascii')
    op=work/'callee-v96.c';op.write_text('double operation(double a,double b) { return a*b; }\n',encoding='ascii')
    crt=work/'crt-v96.dobj';run([bin/'pdp10-dec-none-as','-c','-o',crt,ROOT/'support/crt0-upstream-v1.s'],env)
    objs={};asms={}
    for arch,bits in paths:
        flags=['-march='+arch,'-mlong-long-%dbit'%bits,'-O2'];d=work/('%s-%d'%(arch,bits));d.mkdir()
        for name,c in (('caller',src),('callee',op)):
            asm=d/(name+'-v96.s');obj=d/(name+'-v96.dobj');separate=d/(name+'-separate-v96.dobj')
            run([gcc,*flags,'-S',c,'-o',asm],env);run([gcc,*flags,'-c',c,'-o',obj],env);run([bin/'pdp10-dec-none-as','-c','-o',separate,asm],env)
            assert obj.read_bytes()==separate.read_bytes()
            objs[arch,bits,name]=obj;asms[arch,bits,name]=asm
    links=guests=packages=0
    for arch,bits in paths:
        flags=['-march='+arch,'-mlong-long-%dbit'%bits];other='pdp6' if arch=='base' else 'base';lib=paths[arch,bits];ar=archives[arch,bits]
        for callee in (arch,other):
            d=work/('link-%s-%d-%s'%(arch,bits,callee));d.mkdir()
            inputs=[crt,objs[arch,bits,'caller'],objs[callee,bits,'callee']]
            driver=d/'driver-v96.dxr';direct=d/'direct-v96.dxr'
            run([gcc,*flags,'-o',driver,*inputs],env,d/'driver.log');run([bin/'dlink','-o',direct,'--integer-abi=%d'%bits,*inputs,lib],env,d/'direct.log')
            assert driver.read_bytes()==direct.read_bytes();links+=1
            roots=[audit.object_data(audit.words(f)) for f in inputs];resolved,selected,defs=audit.resolve(roots,{'libgcc':ar});assert set(selected)=={('libgcc',ar['index'][sym]) for sym in ('__main','__muldf3')},selected
            tw,dw,bw,addr,image=audit.replay_image(resolved,defs,0);w=audit.words(driver)
            assert w[2]>>18==tw and w[1]>>18==tw+dw and w[1]&audit.HALF==bw and list(w[3:3+tw+dw])==image
            for backend in ('aap','simh'):
                out=d/backend;extra=['--gcc-extra',flags[0],'--gcc-extra',flags[1]]
                run([bin/'p10run','--machine','pdp6','--emulator',backend,'--mode','deposit','--exec-mode','step','--step-limit','100000','--timeout','40',*extra,'--workdir',out,'--name','guest','--expect','__test_exit=0','--expect','fail_id=0',ROOT/'support/crt0-upstream-v1.s',asms[arch,bits,'caller'],asms[callee,bits,'callee']],env,d/(backend+'.log'))
                report=(out/'guest.report.txt').read_text();assert 'result=PASS\n' in report
                fields=dict(l.split('=',1) for l in report.splitlines() if l.startswith(('libgcc=','libc=','integer_abi=')))
                assert Path(fields['libgcc']).resolve()==lib and fields['integer_abi']==str(bits)
                if bits==72:assert Path(fields['libc']).resolve()==(paths['base',72].parent/'freestanding/libp10c-v2.a').resolve()
                guests+=1
            assert (d/'aap/guest.dxr').read_bytes()==(d/'simh/guest.dxr').read_bytes()
        # Compile C through p10run, including explicit architecture
        # overriding its machine-derived default.
        for backend in ('aap','simh'):
            out=work/('c-%s-%d-%s'%(arch,bits,backend));extra=['--gcc-extra',flags[0],'--gcc-extra',flags[1]]
            run([bin/'p10run','--machine','pdp6','--emulator',backend,'--mode','deposit','--exec-mode','step','--step-limit','100000','--timeout','40',*extra,'--workdir',out,'--name','guest','--expect','__test_exit=0','--expect','fail_id=0',ROOT/'support/crt0-upstream-v1.s',src,op],env,work/(out.name+'.log'))
            report=(out/'guest.report.txt').read_text();assert 'result=PASS\n' in report and Path(next(l.split('=',1)[1] for l in report.splitlines() if l.startswith('libgcc='))).resolve()==lib;guests+=1
        # DLINK supports closed relocatable MRES packages, not generic
        # GNU ld -r. The GCC driver forwards the existing package options
        # and selects the same static arithmetic member as a final link.
        package_dir=work/('package-%s-%d'%(arch,bits));package_dir.mkdir()
        obj=objs[arch,bits,'callee'];pkg=package_dir/'driver-v97.dobj';dxr=package_dir/'driver-v97.dxr'
        direct_pkg=package_dir/'direct-v97.dobj';direct_dxr=package_dir/'direct-v97.dxr'
        run([gcc,*flags,'-Wl,-R,'+str(pkg)+',-N,package,-X,operation','-o',dxr,obj],env)
        run([bin/'dlink','--integer-abi=%d'%bits,'-R',direct_pkg,'-N','package','-X','operation','-o',direct_dxr,obj,lib],env)
        assert pkg.read_bytes()==direct_pkg.read_bytes() and dxr.read_bytes()==direct_dxr.read_bytes()
        roots=[audit.object_data(audit.words(obj))];resolved,selected,defs=audit.resolve(roots,{'libgcc':ar})
        assert selected==[('libgcc',ar['index']['__muldf3'])]
        tw,dw,bw,addr,image=audit.replay_image(resolved,defs,0)
        mres=audit.object_data(audit.words(pkg));data=mres['data']
        assert mres['integer_abi']==bits and not mres['text'] and not mres['bss'] and not mres['relocs']
        assert mres['symbols']==[('package',1,2,0)]
        assert data[0]==audit.sixbit('MRES1 ') and data[1]>>18==tw+dw and data[1]&audit.HALF==bw
        assert data[2]&audit.HALF==1 and data[3]>>18==addr['operation']
        assert list(data[4:4+tw+dw])==image
        assert len(data)==4+tw+dw+(data[2]>>18)
        partial=package_dir/'unsupported-r-v97.dobj'
        run([gcc,*flags,'-r','-o',partial,obj],env,error='usage: dlink')
        assert not partial.exists()
        packages+=1
        wrong=72 if bits==71 else 71
        run([bin/'dlink','--integer-abi=%d'%wrong,'-o',package_dir/'wrong-v97.dxr',pkg],env,error='integer ABI mismatch')
        run([gcc,*flags,'-o',work/'wrong-v96.dxr',crt,objs[arch,bits,'caller'],objs[other,wrong,'callee']],env,error='integer ABI mismatch')
        run([bin/'dlink','-o',work/'wrong-v96.dxr','--integer-abi=%d'%bits,crt,objs[arch,bits,'caller'],objs[arch,bits,'callee'],paths[arch,wrong]],env,error='integer ABI mismatch')
        if args.legacy_prefix:
            old=work/('old-%s-%d-v96.dobj'%(arch,bits));run([args.legacy_prefix/'bin/pdp10-dec-none-gcc',*flags,'-O2','-c',op,'-o',old],env)
            run([gcc,*flags,'-o',work/('old-%s-%d-v96.dxr'%(arch,bits)),crt,objs[arch,bits,'caller'],old],env);links+=1
    # A relocated compiler must not silently use the original configured
    # installation, even when the missing variant exists there. Preserve
    # an explicit compiler -B or GCC_EXEC_PREFIX override, not LIBRARY_PATH
    # (which is for application libraries, not compiler-owned libgcc).
    tree=work/'missing-v96';(tree/'bin').mkdir(parents=True);shutil.copy2(gcc,tree/'bin'/gcc.name)
    d=tree/LIBREL; d.mkdir(parents=True)
    if (prefix/LIBREL/'specs').is_file():shutil.copy2(prefix/LIBREL/'specs',d/'specs')
    overrides=work/'explicit-runtime-v119';overrides.mkdir()
    for key,directory in want_dirs.items():
        target=d/directory/'libgcc.a';target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(paths[key],target)
        target=overrides/directory/'libgcc.a';target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(paths[key],target)
    for (arch,bits),directory in want_dirs.items():
        target=d/directory/'libgcc.a';target.unlink()
        flags=['-march='+arch,'-mlong-long-%dbit'%bits];driver=tree/'bin'/gcc.name
        run([driver,*flags,'-print-libgcc-file-name'],env,error='required libgcc archive')
        run([driver,*flags,'-print-libgcc-file-name'],dict(env,LIBRARY_PATH=str(prefix/LIBREL)),error='required libgcc archive')
        got=Path(run([driver,'-B'+str(overrides)+'/',*flags,'-print-libgcc-file-name'],env))
        assert got.samefile(overrides/directory/'libgcc.a')
        got=Path(run([driver,*flags,'-print-libgcc-file-name'],dict(env,GCC_EXEC_PREFIX=str(prefix/'lib/gcc-lib')+'/')))
        assert got.samefile(paths[arch,bits])
        shutil.copy2(paths[arch,bits],target)
    print('PASS',links,'driver links,',guests,'guest runs,',packages,'MRES packages, 12 incompatible ABI rejections, 4 unsupported -r rejections, 8 missing selected archive rejections, 8 explicit runtime overrides',flush=True)
    return 0


if __name__=='__main__':raise SystemExit(main())
