#!/usr/bin/env python3
"""Rebuild the genuine monitor veneer with installed GCC, DAS and DLINK.

The genuine system call remains a link-only test. The negative control
must reject a missing veneer; no bare-emulator UUO success is inferred.
"""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
R=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
H=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-runtime-headers-v331.py'))
O,C,L,sha,require=(R[k] for k in ('O','C','L','sha','require'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','work','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir()
    require(sha(M/R['INSTALL'])==R['INSTALL_SHA'],'installed manifest')
    install=json.loads((M/R['INSTALL']).read_text())
    for k,h in install['files'].items():require(sha(prefix/k)==h,'installed file '+k)
    require(sha(M/H['CONSOLE'])==H['CONSOLE_SHA'],'historical console manifest')
    hist=json.loads((M/H['CONSOLE']).read_text())
    bin,lib=prefix/'bin',prefix/R['LIB']
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    sources=(C['CRT'],ROOT/'support/abort-v1.s',ROOT.parent/'DAIMOS/userland/libc/syscall.s')
    roots=[w/(n+'.dobj') for n in ('crt','abort','syscall')]
    src=ROOT/'misc/compat/gcc-p10stdio-daimos-link-v1.c'
    hashes={str(s.relative_to(ROOT.parent)):sha(s) for s in (*sources,src)}
    for k,h in hashes.items():require(hist['source_sha256'][k]==h,'historical source '+k)
    for s,o in zip(sources,roots):L['run']([bin/'das','-F','-C','-O',o,s],o.with_suffix('.log'),env)
    rows=[];archives={};tools={k:sha(bin/k) for k in ('das','dlink','pdp10-dec-none-gcc')}
    for arch in ('base','pdp6'):
        names=['freestanding/libp10stdio-daimos-v1.a','freestanding/libp10stdio-v2.a',
               'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+'libgcc.a']
        arcs={k:O['archive'](lib/k) for k in names}
        archives.update({k:sha(lib/k) for k in names})
        d=w/arch;d.mkdir();o=d/'client.dobj'
        req=('printf','puts','putchar','vprintf','__p10stdio_vformat_v2')
        L['run']([bin/'pdp10-dec-none-gcc','-march='+arch,'-mlong-long-71bit',
                  '-std=c89','-O2','-fno-builtin','-ffreestanding','-c',src,'-o',o],d/'compile.log',env)
        L['run']([bin/'dlink','--integer-abi=71','-b','1000','-o',d/'guest.dxr',
                  '-M',d/'guest.map',*roots,o,*[lib/k for k in names]],d/'link.log',env)
        cmd=[bin/'dlink','--integer-abi=71','-b','1000','-o',d/'missing.dxr',*roots[:2],o,*[lib/k for k in names]]
        r=subprocess.run(list(map(str,cmd)),env=env,capture_output=True,timeout=30)
        (d/'negative.log').write_bytes(r.stdout+r.stderr)
        require(r.returncode!=0 and not (d/'missing.dxr').exists() and b'dsys_writechar' in (d/'negative.log').read_bytes(),'missing veneer negative control')
        addr,link=C['replay']([*roots,o],arcs,d,req,False)
        words=O['words'](d/'guest.dxr');off=3+addr['dsys_writechar']-0o1000
        require(words[off]==((0o62<<27)|(1<<18)) and words[off+1]==0o263740000000,'wrong genuine WRITECHAR encoding')
        before=next(x for x in hist['rows'] if x['arch']==arch)
        rows.append(dict(arch=arch,status='LINK_PASS',object_sha256=sha(o),object_identical=sha(o)==before['object_sha256'],image_identical=link['image_sha256']==before['image_sha256'],veneer_address=addr['dsys_writechar'],veneer_words=list(words[off:off+2]),negative_sha256=sha(d/'negative.log'),**link))
    for k,h in archives.items():require(sha(lib/k)==h,'archive changed '+k)
    for k,h in tools.items():require(sha(bin/k)==h,'tool changed '+k)
    report=dict(schema='gcc-pdp6-runtime-console-v331',historical_manifest=H['CONSOLE_SHA'],script_sha256=sha(__file__),source_sha256=hashes,archive_sha256=archives,tool_sha256=tools,root_sha256=[sha(f) for f in roots],rows=rows,link_cases=2,negative_cases=2,guest_runs=0)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('2 genuine links and 2 missing-veneer controls PASS')

if __name__=='__main__':main()
