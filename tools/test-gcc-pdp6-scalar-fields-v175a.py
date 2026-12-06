#!/usr/bin/env python3
"""Replay scalar and standalone store domains with exact links and RTL."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
C=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
O,sha,require,L=C['O'],C['sha'],C['require'],C['L']
PARENT=ROOT/'manifests/PDP6-GCC-SCALAR-PRICE-FINAL-20261205-V174A.json'
REG=ROOT/'tests/semantic/regression'
CASES=('gcc-pdp6-scalar-domain-v172.c','gcc-pdp6-scalar-store-v138.c',
       'gcc-addressed-stack-parm-v60m.c','gcc-narrow-register-truncation-v1.c',
       'gcc-scalar-extract-v60l.c','gcc-dynamic-scalar-member-v1.c',
       'gcc-pdp6-halfword-member-array-v172a.c','gcc-stack-narrow-array-v1.c',
       'gcc-stack-narrow-reloc-v1.c','pdp10-packed-union-identifier-v1.c',
       'gcc-pdp6-scalar-fields-v175a.c')
CRT=C['CRT']

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','old-prefix','old-source','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=8)
    p.add_argument('--audit',action='store_true')
    a=p.parse_args()
    root,prefix,w=(x.resolve() for x in (a.git_root,a.prefix,a.work))
    if not a.audit:w.mkdir()
    prior=json.loads(PARENT.read_text())
    prior['tools_sha256']=json.loads((ROOT/'manifests/PDP6-GCC-SCALAR-PRICE-REGRESSION-20261205-V174A.json').read_text())['tools_sha256']
    changed='pdp10-gcc/gcc/config/pdp10/pdp10.c'
    require(sha(a.old_source)==prior['source_sha256'][changed],'old source identity')
    require(sha(root/changed)=='018643359604c2ba649bd4ca5bdedd496ed417c6d012d796a4acf346bc18cb90','candidate source identity')
    changed_files={changed,
                   'pdp10-gcc/gcc/config/pdp10/pdp10.md',
                   'pdp10-gcc/gcc/config/pdp10/pdp10-protos.h'}
    for k,h in prior['source_sha256'].items():
        if k not in changed_files:require(sha(root/k)==h,'source drift '+k)
        else:
            require(sha(a.old_source.parent/('before-v175-'+Path(k).name))==h,
                    'old source drift '+k)
    for k,h in {
        changed:'018643359604c2ba649bd4ca5bdedd496ed417c6d012d796a4acf346bc18cb90',
        'pdp10-gcc/gcc/config/pdp10/pdp10.md':'8a22e0e29ac25e62738a6f5ba470b974fb1d18b0783024eb0f30eb0e00e8233b',
        'pdp10-gcc/gcc/config/pdp10/pdp10-protos.h':'a2544918bd066e5f59a5241d2bc04df34452a6806545b2ea90a79051a4092f0a',
    }.items():require(sha(root/k)==h,'candidate source drift '+k)
    for k,h in prior['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(k,None)
    env['TMPDIR']=os.environ.get('TMPDIR') or str(Path.home()/'tmp')
    arcs={}
    for k,h in prior['archive_sha256'].items():
        require(sha(lib/k)==h,'archive drift '+k)
        arcs[k]=O['archive'](lib/k)
    cc1=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    oldcc1=a.old_prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc1)=='e2f8095f038839588b08c8b91045209952f2004452e95e1add2db09cbccd2128','candidate compiler identity')
    build=json.loads((ROOT/'manifests/PDP6-GCC-RUNTIME-BUILD-20261205-V164.json').read_text())
    require(sha(oldcc1)==prior['driver_selection']['cc1'],'old compiler identity')
    require(Path(subprocess.check_output([bin/'pdp10-dec-none-gcc','-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==cc1.resolve(),'driver selected compiler')
    crt=w/'crt.dobj';abort=w/'abort.dobj';support=ROOT/'support/abort-v1.s'
    if not a.audit:
        for f,src in ((crt,CRT),(abort,support)):
            L['run']([bin/'das','-F','-C','-O',f,src],w/(f.stem+'.log'),env)
    jobs=[(bits,arch,opt,name) for bits in (71,72) for arch in ('base','pdp6')
          for name in CASES for opt in (
          ('O0','O1','O2','Os') if name in (*CASES[:2],CASES[6],CASES[-1]) else ('O2','Os'))]
    def task(job):
        bits,arch,opt,name=job
        raw='raw72/' if bits==72 else ''
        libc=raw+'freestanding/libp10c-v2.a'
        key=('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'
        d=w/('%d-%s-%s-%s'%(bits,arch,opt,Path(name).stem))
        src=REG/name
        f=d/'oracle.c';o=d/'oracle.dobj';asm=d/'oracle.s'
        source=src.read_text()
        if 'fail_id' not in source:source+='\nint fail_id;\n'
        if not a.audit:
            d.mkdir();f.write_text(source,encoding='ascii')
            with (d/'compile.log').open('wb') as log:
                subprocess.run(list(map(str,[bin/'pdp10-dec-none-gcc','-march='+arch,
                    '-mlong-long-%dbit'%bits,'-std=c99','-'+opt,'-fno-builtin',
                    '-fno-common','-ffreestanding','-I',ROOT/'support/gcc',
                    '-I',ROOT/'support/common','-da','-S',f.name,'-o',asm])),
                    cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
            L['run']([bin/'das','-F','-C','-O',o,asm],d/'assemble.log',env)
            L['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr',
                      '-M',d/'guest.map',crt,o,abort,lib/libc,lib/key],d/'link.log',env)
        require(f.read_text()==source,'oracle drift')
        addr,link=C['replay']([crt,o,abort],{k:arcs[k] for k in (libc,key)},d,(),False)
        logs=C['verify_logs'](d,addr,0) if a.audit else C['execute'](bin,d,d/'guest.dxr',addr,env,False)
        # Bind final RTL and emitted instructions, retaining the actual
        # storage metadata instead of inferring it from a C declaration.
        dumps=list(d.glob('*.mach'))
        require(len(dumps)==1,'missing final RTL')
        rtl=dumps[0].read_text()
        modes={m:len(re.findall(r'\(mem(?:/[a-z]+)?:'+m+r'\b',rtl)) for m in ('QI','HI','SI')}
        opcodes={}
        for op in ('movem','hrrm','hrlm','hrrzm','dpb','idpb','ldb','ildb','hrrz','hrre','move','andi'):
            opcodes[op]=len(re.findall(r'^\s*'+op+r'\s',asm.read_text(),re.M|re.I))
        print('PASS',d.name,flush=True)
        return dict(bits=bits,arch=arch,opt=opt,fixture=name,input_sha256=sha(f),
            object_sha256=sha(o),assembly_sha256=sha(asm),rtl_sha256=sha(dumps[0]),
            memory_modes=modes,opcodes=opcodes,**link,**logs)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:rows=list(pool.map(task,jobs))
    sources=dict(prior['source_sha256'])
    for k in changed_files:sources[k]=sha(root/k)
    for f in (Path(__file__),support,*[REG/n for n in CASES]):
        sources[str(f.resolve().relative_to(root))]=sha(f)
    for k,h in sources.items():require(sha(root/k)==h,'source drift '+k)
    report=dict(schema='gcc-pdp6-scalar-fields-regression-v175a',parent_sha256=sha(PARENT),
        cc1_sha256=sha(cc1),old_cc1_sha256=sha(oldcc1),old_source_sha256=sha(a.old_source),
        source_sha256=sources,tools_sha256=prior['tools_sha256'],rows=rows,
        links=len(rows),guest_runs=2*len(rows),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'links;',2*len(rows),'guest runs')

if __name__=='__main__':main()
