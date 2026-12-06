#!/usr/bin/env python3
"""Execute the current core libc archive and native C-locale members."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import shutil

ROOT=Path(__file__).resolve().parents[1]
C=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
O,sha,require,L=C['O'],C['sha'],C['require'],C['L']
BUILD=C['BUILD']
PRIOR=ROOT/'manifests/PDP6-GCC-RUNTIME-COMPAT-20261205-V169.json'
CRT=C['CRT']
MEM=('memcpy','memmove','memset','memcmp')
CASES=(
 ('memory','misc/compat/pdp6-libc-memory-v58.c',MEM,False),
 ('blt','tests/semantic/kcc-libc-blt-v3.c',('memcpy','memset'),False),
 ('strings','misc/compat/gcc-pdp6-archive-string-v31.c',
  ('strncpy','strncat','strcmp','strlen','strcspn','strcpy','strtok'),False),
 ('search','misc/compat/gcc-pdp6-runtime-search-v170a.c',
  ('strlen','strcmp','strncmp','strstr','strpbrk','strspn','strcspn','strchr','strrchr'),False),
 ('copy-string','tests/semantic/kcc-libc-freestanding-v1.c',
  (*MEM,'strcpy','strlen','strcmp','strncmp','strcat','strchr','strrchr'),False),
 ('byte-api','tests/semantic/p10bytes-api-c-v2.c',
  ('p10bcopy_v2','p10bfill_v2','p10bcmp_v2'),False),
 ('byte-widths','tests/semantic/p10-byte-pointer-widths-v2.s',
  ('p10bcopy_v2','p10bfill_v2','p10bcmp_v2'),False),
 ('ctype','tests/semantic/regression/pdp10-ctype-c-locale-exhaustive-v1.c',
  ('isprint','isspace'),True),
)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=8)
    p.add_argument('--audit',action='store_true')
    p.add_argument('--reuse',type=Path,help='retain independently verified complete non-search cells')
    a=p.parse_args()
    root,prefix,w=(x.resolve() for x in (a.git_root,a.prefix,a.work))
    if not a.audit:w.mkdir()
    prior=json.loads(PRIOR.read_text());build=json.loads(BUILD.read_text())
    for k,h in prior['source_sha256'].items():require(sha(root/k)==h,'source drift '+k)
    for k,h in prior['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(k,None)
    env['TMPDIR']=os.environ.get('TMPDIR') or str(Path.home()/'tmp')
    arcs={}
    for k,v in build['archives'].items():
        require(sha(lib/k)==v['sha256'],'archive drift '+k)
        arcs[k]=O['archive'](lib/k)
    crt=w/'crt.dobj';abort=w/'abort.dobj'
    # Failure support is not a tested runtime provider. It ensures a
    # fixture's abort can never be mistaken for successful execution.
    support=ROOT/'support/abort-v1.s'
    if not a.audit:
        for f,src in ((crt,CRT),(abort,support)):
            L['run']([bin/'das','-F','-C','-O',f,src],w/(f.stem+'.log'),env)
    jobs=[(bits,arch,opt,case) for bits in (71,72) for arch in ('base','pdp6')
          for case in CASES if not case[3] or bits==71
          for opt in (('asm',) if case[1].endswith('.s') else
                      ('O2',) if case[0]=='search' else ('O0','O2','Os'))]
    def task(job):
        bits,arch,opt,case=job
        tag,path,names,ctype=case
        raw='raw72/' if bits==72 else ''
        libc=raw+'freestanding/libp10c-v2.a'
        key=('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'
        target='freestanding/libp10ctype-c-locale-v1.a' if ctype else libc
        paths=list(dict.fromkeys((target,libc,key)))
        providers={k:arcs[k] for k in paths}
        d=w/('%d-%s-%s-%s'%(bits,arch,opt,tag))
        src=(ROOT/path).read_text()
        # The original memory/search/ctype fixtures already expose fail_id.
        # Add a zero-initialized marker to the other unchanged test bodies.
        if tag not in ('memory','search','ctype'):
            src+= '\n.bss\n.globl fail_id\nfail_id: .block 1\n' if opt=='asm' else '\nint fail_id;\n'
        f=d/('oracle.s' if opt=='asm' else 'oracle.c');o=d/'oracle.dobj'
        reused=False
        if a.reuse and tag!='search' and not a.audit:
            old=a.reuse/d.name
            if all((old/n).is_file() and (old/n).stat().st_size for n in
                   (f.name,'oracle.dobj','guest.dxr','guest.map','aap.log','simh.log')):
                shutil.copytree(old,d)
                reused=True
        if not a.audit and not reused:
            d.mkdir();f.write_text(src,encoding='ascii')
            if opt=='asm':
                L['run']([bin/'das','-F','-C','-O',o,f],d/'assemble.log',env)
            else:
                L['run']([bin/'pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,
                    '-std=c99','-'+opt,'-fno-builtin','-fno-common','-ffreestanding',
                    '-I',prefix/'pdp10-dec-none/include','-I',prefix/'lib/kcc/include',
                    '-c',f,'-o',o],d/'assemble.log',env)
            L['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr',
                      '-M',d/'guest.map',crt,o,abort,*[lib/k for k in paths]],d/'link.log',env)
        require(f.read_text()==src,'oracle drift '+str(d))
        # Demand a relocation to every claimed direct export in the
        # compiled caller, not simply extraction of a multi-export object.
        parsed=O['object_data'](O['words'](o))
        refs={parsed['symbols'][r[4]-1][0] for r in parsed['relocs'] if r[1] in (2,4)}
        require(set(names)<=refs,'missing caller references '+str((d,set(names)-refs)))
        addr,link=C['replay']([crt,o,abort],providers,d,names,False)
        tested=[]
        for name in names:
            off=arcs[target]['index'][name]
            require([target,off] in link['selected'],'incorrect provider '+name)
            m=next(m for m in build['archives'][target]['members'] if m['offset']==off)
            tested.append(dict(archive=target,offset=off,name=name,object_sha256=m['object_sha256']))
        logs=C['verify_logs'](d,addr,0) if a.audit or reused else C['execute'](bin,d,d/'guest.dxr',addr,env,False)
        return dict(bits=bits,arch=arch,opt=opt,tag=tag,source=path,
                    input_sha256=sha(f),object_sha256=sha(o),tested=tested,**link,**logs)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:rows=list(pool.map(task,jobs))
    tested={}
    for row in rows:
        for t in row['tested']:tested.setdefault((t['archive'],t['offset']),set()).add(t['name'])
    coverage=[]
    for c in prior['coverage']:
        names=sorted(tested.get((c['archive'],c['offset']),()))
        coverage.append(dict(c,core_exports=names,remaining_exports=sorted(set(c['remaining_exports'])-set(names))))
    require(all(not c['remaining_exports'] for c in coverage
                if c['archive'].endswith(('libp10c-v2.a','libp10ctype-c-locale-v1.a'))),'core export gap')
    sources=dict(prior['source_sha256'])
    for f in (Path(__file__),support,*[ROOT/c[1] for c in CASES]):
        sources[str(f.resolve().relative_to(root))]=sha(f)
    for k,h in sources.items():require(sha(root/k)==h,'source drift '+k)
    headers={str(f.relative_to(prefix)):sha(f) for f in (
        prefix/'pdp10-dec-none/include/string.h',prefix/'pdp10-dec-none/include/p10bytes-v2.h',
        prefix/'lib/kcc/include/ctype.h')}
    report=dict(schema='gcc-pdp6-runtime-core-g4c3b1-v170a',prior_sha256=sha(PRIOR),
        build_sha256=sha(BUILD),tool_sha256=sha(Path(__file__)),source_sha256=sources,
        tools_sha256=prior['tools_sha256'],header_sha256=headers,
        crt_sha256=sha(crt),abort_fixture_sha256=sha(abort),rows=rows,coverage=coverage,
        links=len(rows),guest_runs=2*len(rows),core_member_instances=len(tested),
        core_distinct_objects=len({t['object_sha256'] for r in rows for t in r['tested']}),
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',report['links'],'links;',report['guest_runs'],'guest runs;',
          report['core_member_instances'],'member instances;',report['core_distinct_objects'],'distinct objects')


if __name__=='__main__':main()
