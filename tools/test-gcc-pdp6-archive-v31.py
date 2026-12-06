#!/usr/bin/env python3
"""Exercise production checked arithmetic and the compiler libc archive.

Use the real archive providers, not testkit runtime substitutes. Every
checked-arithmetic program must start in the CRT and reach evaluation.
Overflow must halt before main returns; unexpected return gives status 2.
The only HALT instructions in these small checked-arithmetic programs are
in CRT and abort. Verify the archive selection and exact link image.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import os
from pathlib import Path
import runpy
import subprocess
import tempfile

from compiler_stdlib_prefix_v1 import prepare_script_prefix

ROOT = Path(__file__).resolve().parents[1]
ref = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-trapv-v20.py'))
spec = importlib.util.spec_from_file_location('audit_v7', Path(__file__).with_name('audit-pdp6-gcc-price-forms-v7.py'))
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)
LIBC = ('tests/semantic/kcc-libc-freestanding-v1.c',
        'tests/semantic/kcc-libc-blt-v3.c',
        'tests/semantic/kcc-libc-memcmp-words-v2.c',
        'tests/semantic/freestanding-search-v1.c',
        'tests/semantic/p10bytes-api-c-v2.c',
        'misc/compat/installed-freestanding-archive-v1.c',
        'misc/compat/gcc-pdp6-archive-string-v31.c')


def verify_link(run, archives, checked):
    roots = [audit.object_data(audit.words(p))
             for p in sorted(run.glob('p10run-*.dobj'))]
    audit.require(len(roots)==2,'unexpected explicit runtime object')
    objects,selected,defs = audit.resolve(roots,archives)
    tw,dw,bw,addresses,image = audit.replay_image(objects,defs,0o1000)
    actual = dict((s,int(a,8)) for s,a in (line.split() for line in
                  (run/'archive-v31.map').read_text().splitlines()))
    w = audit.words(run/'archive-v31.dxr')
    audit.require(actual==addresses and w[0]&audit.HALF==0
                  and audit.replay_entry(objects,addresses,0o1000,tw+dw)==0o1000
                  and w[2]>>18==tw and w[1]>>18==tw+dw
                  and w[1]&audit.HALF==bw and list(w[3:3+tw+dw])==image,
                  'link map, entry or image mismatch')
    if checked:
        audit.require(('libgcc',archives['libgcc']['index']['abort']) in selected,
                      'abort was not linked from libgcc')
        halt_addresses = {0o1000+i for i,x in enumerate(image[:tw])
                          if x>>23==0o254*16+4}
        audit.require(len(halt_addresses)==2 and addresses['abort'] in halt_addresses,
                      'unexpected checked-arithmetic HALT sites')
    else:
        audit.require(any(key=='libc' for key,off in selected),
                      'libc not extracted')
    return selected


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--jobs',type=int,default=8)
    ap.add_argument('--kind',choices=('all','checked','libc'),default='all')
    args=ap.parse_args()
    prefix=Path(os.environ['PDP10_PREFIX'])
    tmp=Path(os.environ.get('TMPDIR') or Path.home()/'tmp')
    tmp.mkdir(parents=True,exist_ok=True)
    work=Path(tempfile.mkdtemp(prefix='gcc-pdp6-archive-v31.',dir=tmp))
    active=prepare_script_prefix(work,prefix,'gcc')
    env=dict(os.environ,PDP10_PREFIX=str(active),P10PERF_AAP_V2='1')
    gcc=prefix/'bin/pdp10-dec-none-gcc'
    variants={}
    for arch in ('base','pdp6'):
        libgcc=Path(subprocess.check_output([gcc,'-march='+arch,'-print-libgcc-file-name'],env=env,text=True).strip())
        variants[arch]={'libc':audit.archive(active/'lib/libc.a'),'libgcc':audit.archive(libgcc)}
    print('Evidence:',work,flush=True)
    for arch,archives in variants.items():
        for key,a in archives.items():
            print(arch,key,a['sha256'],flush=True)
    tasks=[]
    if args.kind!='libc':
        for bits in (36,71):
            for i,case in enumerate(ref['cases'](bits)):
                src=work/('%d-%02d-%s-v31.c'%(bits,i,case[0]))
                text=ref['source'](bits,case)
                # Record entry into the evaluated function independently
                # of the expected overflow or normal return status.
                text=text.replace('{ return ', '{ trap_seen=1; return ',1) if not case[0].startswith('discard-') else text.replace('{ (void)', '{ trap_seen=1; (void)',1)
                if case[4]:
                    text=text.replace('return 1; }','return 2; }')
                assert 'trap_seen=1;' in text
                src.write_text(text,encoding='ascii')
                for cpu in ('base','pdp6'):
                    for opt in ('O0','O1','O2','Os'):
                        tasks.append((src,cpu,opt,True,case[4]))
    if args.kind!='checked':
        tasks.extend((ROOT/s,'pdp6',opt,False,False) for s in LIBC
                     for opt in ('O0','O2','Os'))

    def run(task):
        src,cpu,opt,checked,trap=task
        path=work/(src.stem+'-'+cpu+'-'+opt)
        path.mkdir()
        asm=path/'test-v31.s'
        flags=['-mlong-long-71bit','-ftrapv'] if checked else ['-std=gnu99','-fno-builtin']
        with (path/'run.log').open('w') as log:
            proc=subprocess.run([gcc,'-march='+cpu,'-'+opt,*flags,'-S',src,'-o',asm],env=env,stdout=log,stderr=subprocess.STDOUT)
            if not proc.returncode:
                expect=['--expect','trap_seen=1'] if checked else []
                proc=subprocess.run([prefix/'bin/p10run','--machine','pdp6','--emulator','aap','--mode','deposit','--exec-mode','step','--step-limit','10000000','--timeout','120','--workdir',path/'run','--name','archive-v31','--gcc-extra','-march='+cpu,'--expect','__test_exit='+str(int(trap)),*expect,ROOT/'support'/('crt0.s' if checked else 'crt0-upstream-v1.s'),asm],env=env,stdout=log,stderr=subprocess.STDOUT)
        if proc.returncode:
            print('FAIL',path,flush=True)
            return False,checked,cpu,[]
        selected=verify_link(path/'run',variants[cpu],checked)
        report=(path/'run/archive-v31.report.txt').read_text()
        audit.require('\nentry=1000\n' in report,'wrong executed entry')
        return True,checked,cpu,selected

    with ThreadPoolExecutor(max_workers=args.jobs) as ex:
        results=list(ex.map(run,tasks))
    for checked in (True,False):
        group=[r for r in results if r[1]==checked]
        if group:
            print('%s: %d/%d PASS'%('checked' if checked else 'libc',sum(r[0] for r in group),len(group)))
    for arch,archives in variants.items():
        for key,a in archives.items():
            selected={off for ok,_,cpu,members in results if ok and cpu==arch for k,off in members if k==key}
            print('%s %s: %d/%d extracted members'%(arch,key,len(selected),len(a['members'])))
    return int(not all(r[0] for r in results))


if __name__=='__main__':
    raise SystemExit(main())
