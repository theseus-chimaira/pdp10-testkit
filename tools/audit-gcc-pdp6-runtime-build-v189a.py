#!/usr/bin/env python3
"""Replay canonical optional and recorded libgcc build recipes.

Exact member and archive bytes establish build-input provenance.
TEXT word decodes are conservative candidates, not proof of executable
reachability: inline constants and literal pools may occupy TEXT.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import runpy
import shlex
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-RELOCATION-INVENTORY-FINAL-20261205-V163.json'
O=runpy.run_path(str(ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py'))
require=O['require']
sha=runpy.run_path(str(ROOT/'tools/test-dlink-lh18-dxr-v149.py'))['sha']
H=0o777777
CORE=('kcc-libc-memcpy-v1','kcc-libc-memmove-v1','kcc-libc-memset-v1',
      'kcc-libc-memcmp-v2','kcc-libc-strlen-v1','kcc-libc-strcmp-v1',
      'kcc-libc-strncmp-v1','kcc-libc-strstr-v1','kcc-libc-strpbrk-v1',
      'kcc-libc-strspn-v1','kcc-libc-dimode-float-pdp6-v1','p10bytes-v2',
      'kcc-libc-string-v1')
OPTIONAL={
    'libp10c-v2.a':CORE,
    'libp10ctype-c-locale-v1.a':('kcc-libc-ctype-c-locale-v1',),
    'libp10fp36-pdp6-v1.a':('kcc-libc-fp36-pdp6-v1',),
    'libp10fp36-signed-df-pdp6-v1.a':('kcc-libc-fp36-signed-df-pdp6-v1',),
    'libp10heap-arena-v1.a':('p10heap-arena-v1',),
    'libp10math-v1.a':('p10math-floor-v1','p10math-pow-v1','p10math-errno-v1'),
    'libp10stdio-daimos-v1.a':('p10stdio-daimos-console-v1',),
    **{'libp10stdio-v%d.a'%i:('p10stdio-format-v%d'%i,) for i in (1,2,3)}
}
RAW=('libp10c-v2.a','libp10heap-arena-v1.a','libp10math-v1.a',
     'libp10stdio-v1.a','libp10stdio-v2.a','libp10stdio-v3.a')


def run(cmd,cwd,env,log):
    with log.open('wb') as f:
        subprocess.run(list(map(str,cmd)),cwd=cwd,env=env,stdout=f,
                       stderr=subprocess.STDOUT,check=True,timeout=120)


def shape(obj):
    """Report all TEXT bit fields without claiming every word is code."""
    op=Counter('%03o'%(w>>27) for w in obj['text'])
    addressing=Counter()
    for w in obj['text']:
        y=w&H
        addressing['%03o:%d:%s:%s'%(w>>27,(w>>22)&1,
                    'indexed' if (w>>18)&15 else 'direct',
                    'ac-range' if y<16 else 'core-range')]+=1
    return dict(text_candidate_opcodes=dict(sorted(op.items())),
                text_candidate_address_forms=dict(sorted(addressing.items())))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','build-origin','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=4)
    a=p.parse_args()
    root,prefix,origin,w=(x.resolve() for x in
                          (a.git_root,a.prefix,a.build_origin,a.work))
    w.mkdir()
    parent=json.loads(PARENT.read_text())
    for k,h in parent['source_sha256'].items():
        require(sha(root/k)==h,'G3 source drift '+k)
    tools=prefix/'bin';gcc=tools/'pdp10-dec-none-gcc'
    lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    env=dict(os.environ,PDP10_PREFIX=str(prefix),PATH=str(tools)+':'+os.environ['PATH'])
    env['TMPDIR']=os.environ.get('TMPDIR') or str(Path.home()/'tmp')
    env['P10_CORE_GCC']=str(gcc)
    env['P10_CORE_KCC']=str(tools/'kcc')
    env['PDP10_DAS']=str(tools/'das')
    env['PDP10_DARC']=str(tools/'darc')
    selected={k:sha(Path(subprocess.check_output([gcc,'-print-prog-name='+k],
             env=env,text=True).strip())) for k in ('cc1','as','dlink')}
    expected=dict(parent['driver_selection'])
    expected['cc1']='4f1c1eee3f8a55e10ff46426113aa8bd617fafe8a37a4e8bc49efddc6396711d'
    require(selected==expected,'driver identity drift')
    changed='pdp10-gcc/gcc/config/pdp10/pdp10.c'
    require(sha(root/changed)=='f4a8f3aa91c38121c865f97b8865de47f3c1680f26ae0e01ad392f0ff2858fc4',
            'changed source identity')
    sources=dict(parent['source_sha256']);sources[changed]=sha(root/changed)
    for k,h in {
        'pdp10-gcc/gcc/expr.c':'440b5158a2956f7c107aee9aab81c90a671b5029ebe2f844f0ec1e6256278c46',
        'pdp10-gcc/gcc/config/pdp10/pdp10.md':'8a22e0e29ac25e62738a6f5ba470b974fb1d18b0783024eb0f30eb0e00e8233b',
        'pdp10-gcc/gcc/config/pdp10/pdp10-protos.h':'a2544918bd066e5f59a5241d2bc04df34452a6806545b2ea90a79051a4092f0a',
    }.items():
        require(sha(root/k)==h,'changed source identity '+k)
        sources[k]=h
    config=root/'pdp10-gcc/gcc/config/pdp10'
    common=root/'kcc/runtime/libc';local=config/'freestanding'
    n=w/'native';r=w/'raw';n.mkdir();r.mkdir()
    recipes=[
        (common/'build-core-v3.sh',[n]),
        (local/'build-stdio-archive-v1.sh',[local,n/'libp10stdio-v1.a',n/'p10stdio-format-v1.s']),
        (local/'build-stdio-archive-v2.sh',[common,n/'libp10stdio-v2.a',n/'libp10stdio-daimos-v1.a',n]),
        (local/'build-stdio-archive-v3.sh',[common,n/'libp10stdio-v3.a',n/'p10stdio-format-v3.s']),
        (local/'build-math-archive-v1.sh',[common,n]),
        (local/'build-raw72-libc-v39.sh',[n,r]),
        (local/'build-raw72-optional-v46.sh',[common,r])]
    for i,(script,args) in enumerate(recipes):
        run(['sh',script,*args],root,env,w/('optional-%d.log'%i))
        sources[str(script.relative_to(root))]=sha(script)
    # Bind the relevant shared source/header directories, including
    # transitive includes and compiler-specific ABI headers.
    for d in (common,local,root/'kcc/self/include'):
        for f in sorted(d.rglob('*')):
            if f.is_file() and f.suffix in ('.s','.c','.h','.sh'):
                sources[str(f.relative_to(root))]=sha(f)
    for k in ('pdp10-gcc/build.sh','pdp10-gcc/gcc/mklibgcc.in',
              'pdp10-gcc/gcc/config/pdp10/t-none'):
        sources[k]=sha(root/k)
    archives={}
    def bind_archive(key,rebuild,member_rows):
        reference=parent['archive_inventory'][key]
        require(sha(lib/key)==reference['sha256']==sha(rebuild),'archive bytes '+key)
        require(len(member_rows)==len(reference['members']),'member count '+key)
        parsed=O['archive'](rebuild)
        for row,old,(off,obj) in zip(member_rows,reference['members'],
                                    sorted(parsed['members'].items())):
            require(row['object_sha256']==old['sha256'] and off==old['offset'],
                    'member identity '+key)
            row.update(offset=off,exports=old['exports'],imports=old['imports'],
                       abi=old['abi'],text=old['text'],data=old['data'],bss=old['bss'],
                       relocations=old['relocations'],**shape(obj))
        archives[key]=dict(sha256=sha(rebuild),members=member_rows)
    for raw,folder,keys in ((False,n,OPTIONAL),(True,r,RAW)):
        for name in keys:
            members=OPTIONAL[name]
            if raw and name=='libp10c-v2.a':
                members=tuple(x for x in members if 'dimode-float' not in x)
            key=('raw72/' if raw else '')+'freestanding/'+name
            rows=[]
            for member in members:
                assembly=(n if member in CORE or not raw else folder)/(member+'.s')
                d=w/'optional-members'/('raw72' if raw else 'native')/member
                d.mkdir(parents=True,exist_ok=False)
                output=d/'member.dobj'
                run([tools/'das','-F','-C','-O',output,assembly],root,env,d/'assemble.log')
                owner=local if member in ('p10stdio-format-v1','p10stdio-daimos-console-v1') else common
                direct=owner/(member+'.c')
                source=direct if direct.exists() else owner/(member+'.s')
                require(source.is_file(),'unknown optional source '+member)
                rows.append(dict(member=member,source=str(source.relative_to(root)),
                    source_sha256=sha(source),assembly_sha256=sha(assembly),
                    object_sha256=sha(output),assembler_flags=['-F','-C']))
            bind_archive(key,folder/name,rows)
    print('16 optional archives, 43 members rebuilt and bound',flush=True)

    # Reuse the actual v142d build commands, not inferred names or
    # contemporary optimization defaults. The selected cc1 is identical
    # to the original build; generated headers are retained and hashed.
    build=origin/'build-v142d/gcc'
    log=origin/'build-v142d.log'
    mk=build/'libgcc.mk'
    require(sha(build/'cc1')==parent['driver_selection']['cc1'],'original compiler mismatch')
    recipes={}
    for line in log.read_text().splitlines():
        if line.startswith(str(build/'xgcc')+' ') and re.search(r' -o libgcc/[^ ]+\.o$',line):
            cmd=shlex.split(line)
            if len(cmd)>2 and cmd[-2]=='-o' and cmd[-1].startswith('libgcc/') and cmd[-1].endswith('.o'):
                key=str(Path(cmd[-1]))
                require(key not in recipes,'duplicate build recipe '+key)
                recipes[key]=cmd
    order={}
    for line in mk.read_text().splitlines():
        if re.match(r'^\S*libgcc\.a:\s',line):
            key=str(Path(line.split(':',1)[0]))
            order[key]=[str(Path(x)) for x in line.split(':',1)[1].split()]
    require(len(order)==4 and sum(map(len,order.values()))==len(recipes)==220,
            'libgcc build domain')
    require(set(recipes)=={m for v in order.values() for m in v},'libgcc recipe domain')
    def compile_member(key):
        d=w/'libgcc-members'/Path(key).parent/Path(key).stem
        d.mkdir(parents=True)
        cmd=[str(gcc)]+[x for x in recipes[key][1:] if not x.startswith('-B')]
        cmd[cmd.index('-isystem')+1]=str(prefix/'pdp10-dec-none/include')
        src=Path(cmd[cmd.index('-c')+1])
        require(src.is_file() and src.is_relative_to(root),'libgcc source path')
        assembly=d/'member.s';output=d/'member.dobj'
        cmd[-1]=str(output)
        run(cmd,build,env,d/'compile.log')
        require(sha(output)==sha(build/key),'original object mismatch '+key)
        args=cmd[:]
        args[args.index('-c')]='-E' if '-xassembler-with-cpp' in args else '-S'
        args[-1]=str(assembly)
        run(args,build,env,d/'assembly.log')
        again=d/'reassembled.dobj'
        run([tools/'das','-C','-O',again,assembly],root,env,d/'reassemble.log')
        require(sha(again)==sha(output),'assembly identity '+key)
        dep=cmd[:]
        dep[dep.index('-c')]='-M';dep=dep[:-2]
        deps=subprocess.check_output(dep,cwd=build,env=env,text=True,timeout=60)
        files=deps.replace('\\\n',' ').split(':',1)[1].split()
        dependencies={}
        for f in files:
            path=(build/f).resolve()
            if path.is_relative_to(root):name='source:'+str(path.relative_to(root))
            elif path.is_relative_to(build):name='generated:'+str(path.relative_to(build))
            elif path.is_relative_to(prefix):name='prefix:'+str(path.relative_to(prefix))
            else:raise ValueError('unbound input '+str(path))
            dependencies[name]=sha(path)
        # Keep the canonical command, with the historical build root
        # and output paths replaced by named immutable roles.
        canonical=[x.replace(str(root),'$GIT').replace(str(prefix),'$PREFIX')
                   for x in cmd[1:-2]]
        return key,dict(member=key,source=str(src.relative_to(root)),
                        source_sha256=sha(src),dependencies=dependencies,
                        recipe=canonical,assembly_sha256=sha(assembly),
                        object_sha256=sha(output),assembler_flags=['-C'])
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        compiled=dict(pool.map(compile_member,sorted(recipes)))
    for key,members in sorted(order.items()):
        output=w/'rebuilt-libgcc'/key
        output.parent.mkdir(parents=True,exist_ok=True)
        objects=[w/'libgcc-members'/Path(m).parent/Path(m).stem/'member.dobj' for m in members]
        run([tools/'darc','-o',output,*objects],root,env,output.with_suffix('.log'))
        bind_archive(key,output,[compiled[m] for m in members])
    for row in compiled.values():
        for key,h in row['dependencies'].items():
            if key.startswith('source:'):
                name=key[len('source:'):]
                require(name not in sources or sources[name]==h,'dependency drift '+name)
                sources[name]=h
    rows=[m for a in archives.values() for m in a['members']]
    require(len(archives)==20 and len(rows)==263 and
            len({m['object_sha256'] for m in rows})==150,'archive domain drift')
    require(set(archives)==set(parent['archive_inventory']),'archive selection drift')
    for k,h in sources.items():
        require(sha(root/k)==h,'source drift at publication '+k)
    report=dict(schema='gcc-pdp6-runtime-build-rebase-v189a',parent_sha256=sha(PARENT),
        tool_sha256=sha(Path(__file__)),source_sha256=sources,driver_selection=selected,
        tools_sha256={k:sha(tools/k) for k in ('pdp10-dec-none-gcc','das','das2','dlink','darc','kcc')},
        original_build=dict(log_sha256=sha(log),makefile_sha256=sha(mk),cc1_sha256=sha(build/'cc1')),
        archives=archives,instances=len(rows),unique_objects=150,
        source_complete=False,deployment_ready=False,
        text_decode_status='all stored TEXT words are candidates, not reachability claims',
        outstanding=['Instruction versus embedded data classification and operand form review.',
                     'Join runtime semantic evidence by exact object and supported domain.'])
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('220 libgcc members recompiled, reassembled and rearchived; all 263 instances bound',flush=True)


if __name__=='__main__':main()
