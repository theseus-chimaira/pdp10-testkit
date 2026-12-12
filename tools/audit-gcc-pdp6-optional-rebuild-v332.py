#!/usr/bin/env python3
"""Rebuild all optional archives, and reproduce intentionally older installs.

Use the canonical current builders first. Reconstruct the exact pre-D/E
memory sources from Git and use the preserved pre-v325 compiler for the
older C archive bodies. Do not copy installed archive bytes as evidence.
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
O,sha,require=R['O'],R['sha'],R['require']
OLD_KCC='a4d8d2b29e1b434aad79fd960d6cb2b57329bd02'
OLD_CC='58d7d66b6c749b31f87ebd2453e8f2d4f1c0f4735a30b360d3817fb8d21dd8e0'
OLD_DRIVER='ce93dc2daf983b2d4bdc0d54240bb02c76d263dc13cdbc97acd4a74ee9239a9c'
OLD_MEMORY=('kcc-libc-memcpy-v1','kcc-libc-memmove-v1','kcc-libc-memset-v1','kcc-libc-memcmp-v2','p10bytes-v2')
CORE=('kcc-libc-memcpy-v1','kcc-libc-memmove-v1','kcc-libc-memset-v1','kcc-libc-memcmp-v2','kcc-libc-strlen-v1','kcc-libc-strcmp-v1','kcc-libc-strncmp-v1','kcc-libc-strstr-v1','kcc-libc-strpbrk-v1','kcc-libc-strspn-v1','kcc-libc-dimode-float-pdp6-v1','p10bytes-v2','kcc-libc-string-v1')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','backup','work','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();prefix,backup,w=(x.resolve() for x in (a.prefix,a.backup,a.work));w.mkdir()
    require(sha(M/R['INSTALL'])==R['INSTALL_SHA'],'installed manifest');ins=json.loads((M/R['INSTALL']).read_text())
    for k,h in ins['files'].items():require(sha(prefix/k)==h,'installed file '+k)
    prev=backup/R['LIB'];cc=backup/'bin/pdp10-dec-none-gcc';require(sha(prev/'cc1')==OLD_CC and sha(cc)==OLD_DRIVER,'old compiler identity')
    bin=prefix/'bin';lib=prefix/R['LIB'];gccroot=ROOT.parent/'pdp10-gcc';kccroot=ROOT.parent/'kcc';g=gccroot/'gcc/config/pdp10/freestanding';common=kccroot/'runtime/libc'
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'),P10_CORE_GCC=str(bin/'pdp10-dec-none-gcc'),P10_CORE_KCC=str(bin/'kcc'),PDP10_DAS=str(bin/'das'),PDP10_DARC=str(bin/'darc'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    def run(cmd,log):
        with log.open('wb') as out:subprocess.run(list(map(str,cmd)),env=env,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=120)
    def git_source(repo,commit,name,dest):
        dest.write_bytes(subprocess.check_output(['git','-C',str(repo),'show',commit+':'+name]));return dict(commit=commit,path=name,sha256=sha(dest))
    selected=Path(subprocess.check_output([str(cc),'-B'+str(prev)+'/' ,'-print-prog-name=cc1'],env=env,text=True).strip()).resolve();require(selected==(prev/'cc1').resolve(),'old driver selection')
    native,raw=w/'native',w/'raw';native.mkdir();raw.mkdir()
    builders=[(common/'build-core-v3.sh',[native]),(g/'build-stdio-archive-v1.sh',[common,native/'libp10stdio-v1.a',native/'p10stdio-format-v1.s']),(g/'build-stdio-archive-v2.sh',[common,native/'libp10stdio-v2.a',native/'libp10stdio-daimos-v1.a',native]),(g/'build-stdio-archive-v3.sh',[common,native/'libp10stdio-v3.a',native/'p10stdio-format-v3.s']),(g/'build-math-archive-v1.sh',[common,native]),(g/'build-raw72-libc-v39.sh',[native,raw]),(g/'build-raw72-optional-v46.sh',[common,raw])]
    tools={k:sha(bin/k) for k in ('pdp10-dec-none-gcc','kcc','das','darc')}
    source_hashes={str(f.relative_to(ROOT.parent)):sha(f) for d in (common,g,kccroot/'self/include',prefix/'pdp10-dec-none/include',prefix/R['LIB']/'include') for f in d.rglob('*') if f.is_file() and f.suffix in ('.s','.c','.h','.sh') and f.is_relative_to(ROOT.parent)}
    # Installed headers are a separate role, not repository sources.
    header_hashes={str(f.relative_to(prefix)):sha(f) for d in (prefix/'pdp10-dec-none/include',prefix/R['LIB']/'include') for f in d.rglob('*.h') if f.is_file()}
    for i,(script,args) in enumerate(builders):run(['sh',script,*args],w/('builder-%d.log'%i))
    oldsrc=w/'old-source';oldsrc.mkdir();oldcore=w/'old-core';oldcore.mkdir();(oldcore/'raw').mkdir();provenance={}
    for name in CORE:
        f=oldcore/(name+'.s')
        if name in OLD_MEMORY:provenance[name]=git_source(kccroot,OLD_KCC,'runtime/libc/'+name+'.s',f)
        else:f.write_bytes((native/f.name).read_bytes());provenance[name]=dict(current_assembly_sha256=sha(f))
        run([bin/'das','-F','-C','-O',f.with_suffix('.dobj'),f],f.with_suffix('.log'))
    run([bin/'darc','-o',oldcore/'libp10c-v2.a',*[oldcore/(n+'.dobj') for n in CORE]],oldcore/'archive.log')
    run(['sh',g/'build-raw72-libc-v39.sh',oldcore,oldcore/'raw'],oldcore/'raw.log')
    provenance['stdio-v1']=git_source(gccroot,'e18fc8277aeeb815fdf5ca4e74295b15cbb137d4','gcc/config/pdp10/freestanding/p10stdio-format-v1.c',oldsrc/'p10stdio-format-v1.c')
    for name in ('p10stdio-format-v2.c','p10stdio-format-v3.c','p10stdio-float-v3.h'):
        provenance[name]=git_source(kccroot,'e10e46fb05c4ab299a32d075fe622a9387bfe8ee','runtime/libc/'+name,oldsrc/name)
    old_archives={}
    for bits,folder in ((71,oldcore),(72,oldcore/'raw')):
        old_archives[bits,'libp10c-v2.a']=folder/'libp10c-v2.a'
        for name,src,std in [('libp10heap-arena-v1.a',common/'p10heap-arena-v1.c','c99')]+[('libp10stdio-v%d.a'%v,oldsrc/('p10stdio-format-v%d.c'%v),'c99' if v==3 else 'c89') for v in (1,2,3)]:
            d=w/('old-%d'%bits)/name;d.mkdir(parents=True);asm=d/'member.s';obj=d/'member.dobj';arc=d/name
            args=[cc,'-B'+str(prev)+'/', '-std='+std,'-ffreestanding','-fno-builtin','-fno-common','-march=base','-mtune=166','-munextended','-mno-string','-mlong-long-%dbit'%bits,'-Os']
            run([*args,'-S',src,'-o',asm],d/'compile.log');run([bin/'das','-F','-C','-O',obj,asm],d/'assemble.log');run([bin/'darc','-o',arc,obj],d/'archive.log')
            old_archives[bits,name]=arc
    rows=[]
    for bits,folder in ((71,native),(72,raw)):
        for f in sorted(folder.glob('*.a')):
            key=('raw72/' if bits==72 else '')+'freestanding/'+f.name;inst=lib/key
            old,new=O['archive'](inst),O['archive'](f);require(set(old['index'])==set(new['index']),'export domain '+key)
            current=sha(f)==sha(inst);replay=f if current else old_archives[bits,f.name]
            require(sha(replay)==sha(inst),'installed provenance mismatch '+key)
            members=[]
            for off,obj in old['members'].items():
                names=sorted(n for n,where in old['index'].items() if where==off);offsets={new['index'][n] for n in names};require(len(offsets)==1,'member split')
                other=new['members'][offsets.pop()];require(obj['integer_abi']==other['integer_abi'],'ABI change')
                members.append(dict(exports=names,identical=obj==other,installed_text=len(obj['text']),rebuilt_text=len(other['text']),installed_data=len(obj['data']),rebuilt_data=len(other['data']),installed_bss=obj['bss'],rebuilt_bss=other['bss']))
            rows.append(dict(archive=key,current_source_identical=current,installed_sha256=sha(inst),current_sha256=sha(f),installed_replay_sha256=sha(replay),current_path=str(f),replay_path=str(replay),members=members));print(key,'CURRENT' if current else 'HISTORICAL EXACT',flush=True)
    require(len(rows)==16 and sum(r['current_source_identical'] for r in rows)==6,'optional domain')
    for k,h in source_hashes.items():require(sha(ROOT.parent/k)==h,'source drift '+k)
    for k,h in header_hashes.items():require(sha(prefix/k)==h,'header drift '+k)
    for k,h in tools.items():require(sha(bin/k)==h,'tool drift '+k)
    report=dict(schema='gcc-pdp6-optional-rebuild-v332',script_sha256=sha(__file__),source_sha256=source_hashes,header_sha256=header_hashes,tool_sha256=tools,old_cc1_sha256=OLD_CC,old_driver_sha256=OLD_DRIVER,historical_sources=provenance,rows=rows)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('16 installed archives reproduced, six from current builds and ten from historical inputs')

if __name__=='__main__':main()
