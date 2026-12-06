#!/usr/bin/env python3
"""Verify the genuine monitor veneer link separately from mocked execution."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
C=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
O,sha,require,L=C['O'],C['sha'],C['require'],C['L']
PARENT=ROOT/'manifests/PDP6-GCC-RUNTIME-CORE-20261205-V170A.json'
BUILD=C['BUILD']


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--audit',action='store_true')
    a=p.parse_args()
    root,prefix,w=(x.resolve() for x in (a.git_root,a.prefix,a.work))
    if not a.audit:w.mkdir()
    prior=json.loads(PARENT.read_text());build=json.loads(BUILD.read_text())
    for k,h in prior['source_sha256'].items():require(sha(root/k)==h,'source drift '+k)
    for k,h in prior['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    env['TMPDIR']=os.environ.get('TMPDIR') or str(Path.home()/'tmp')
    sources=(C['CRT'],ROOT/'support/abort-v1.s',root/'DAIMOS/userland/libc/syscall.s')
    roots=[w/(n+'.dobj') for n in ('crt','abort','syscall')]
    src=ROOT/'misc/compat/gcc-p10stdio-daimos-link-v1.c'
    if not a.audit:
        for s,o in zip(sources,roots):
            L['run']([bin/'das','-F','-C','-O',o,s],o.with_suffix('.log'),env)
    rows=[]
    for arch in ('base','pdp6'):
        names=['freestanding/libp10stdio-daimos-v1.a','freestanding/libp10stdio-v2.a',
               'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+'libgcc.a']
        arcs={}
        for k in names:
            require(sha(lib/k)==build['archives'][k]['sha256'],'archive drift '+k)
            arcs[k]=O['archive'](lib/k)
        d=w/arch;o=d/'client.dobj'
        req=('printf','puts','putchar','vprintf','__p10stdio_vformat_v2')
        if not a.audit:
            d.mkdir()
            L['run']([bin/'pdp10-dec-none-gcc','-march='+arch,'-mlong-long-71bit',
                      '-std=c89','-O2','-fno-builtin','-ffreestanding','-c',src,'-o',o],
                     d/'compile.log',env)
            L['run']([bin/'dlink','--integer-abi=71','-b','1000','-o',d/'guest.dxr',
                      '-M',d/'guest.map',*roots,o,*[lib/k for k in names]],d/'link.log',env)
            cmd=[bin/'dlink','--integer-abi=71','-b','1000','-o',d/'missing.dxr',
                 *roots[:2],o,*[lib/k for k in names]]
            r=subprocess.run(list(map(str,cmd)),env=env,capture_output=True,timeout=30)
            (d/'negative.log').write_bytes(r.stdout+r.stderr)
            require(r.returncode!=0,'missing veneer accepted')
        addr,link=C['replay']([*roots,o],arcs,d,req,False)
        require(not (d/'missing.dxr').exists() and
                b'dsys_writechar' in (d/'negative.log').read_bytes(),'negative evidence')
        words=O['words'](d/'guest.dxr')
        off=3+addr['dsys_writechar']-0o1000
        require(words[off]==((0o62<<27)|(1<<18)) and words[off+1]==0o263740000000,
                'wrong genuine WRITECHAR encoding')
        rows.append(dict(arch=arch,object_sha256=sha(o),veneer_address=addr['dsys_writechar'],
                         veneer_words=list(words[off:off+2]),negative_sha256=sha(d/'negative.log'),**link))
    hashes=dict(prior['source_sha256'])
    for f in (*sources,src,Path(__file__)):hashes[str(f.resolve().relative_to(root))]=sha(f)
    report=dict(schema='gcc-pdp6-console-genuine-link-v171a',parent_sha256=sha(PARENT),
                source_sha256=hashes,tools_sha256=prior['tools_sha256'],
                root_sha256=[sha(f) for f in roots],rows=rows,
                link_cases=2,negative_cases=2,guest_runs=0)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('2 genuine veneer links and 2 missing-veneer controls PASS (link only)')


if __name__=='__main__':main()
