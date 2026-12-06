#!/usr/bin/env python3
"""Direct integer-helper execution against exact current archive members.

Both architecture variants execute on PDP-6; this is not later-CPU
integration. Every return checks result words, callee-saved ACs and SP.
Checked arithmetic here uses only representable results.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import random
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-RUNTIME-DEPENDENCIES-20261205-V166.json'
BUILD=M/'PDP6-GCC-RUNTIME-BUILD-20261205-V164.json'
D=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-runtime-deps-v166.py'))
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-abi-v30.py'))
R=runpy.run_path(str(ROOT/'tools/test-gcc-raw72-runtime-v38.py'))
Q=runpy.run_path(str(ROOT/'tools/test-gcc-raw72-div-v36.py'))
L=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-library-abi-v103.py'))
O,sha,require=D['O'],D['sha'],D['require']
WORD=(1<<36)-1
INTEGER=('__udivsi3','__umodsi3','__negdi2','__ffsdi2','__ashldi3',
         '__ashrdi3','__lshrdi3','__muldi3','__cmpdi2','__ucmpdi2')


def cases(bits):
    pair=V['pair'] if bits==71 else Q['pair']
    sign=1<<(bits-1);mask=2*sign-1
    rows={k:list(v) for k,v in V['cases']().items() if k in INTEGER[:2]}
    if bits==71:
        rows.update({k:v for k,v in V['cases']().items() if k in INTEGER[2:]})
    else:
        rows.update(R['cases']())
        rows.update(Q['cases']())
    def add(name,args,result):
        rows.setdefault('__'+name,[]).append((args,result))
    rng=random.Random(16700+bits)
    values=[0,1,-1,2,-2,(1<<35)-1,1<<35,-(1<<35),
            (1<<36)-1,1<<36,sign-1,-sign,-sign+1]
    if bits==71:
        vals=values+[rng.randrange(-sign,sign) for _ in range(32)]
        pairs=[(a,b) for a in values for b in values]+[
            (a,rng.randrange(-sign,sign)) for a in vals]
        for a,b in pairs:
            args=pair(a)+pair(b)
            if b and not(a==-sign and b==-1):
                q=abs(a)//abs(b)
                if (a<0)!=(b<0):q=-q
                add('divdi3',args,pair(q))
                add('moddi3',args,pair(a-q*b))
            if b&mask:
                q,r=divmod(a&mask,b&mask)
                # Native unsigned division uses 36+35 physical bits
                # with the low sign-copy bit clear on input and output.
                # This is the documented direct helper ABI, distinct
                # from signed canonical pairs.
                uargs=divmod(a&mask,1<<35)+divmod(b&mask,1<<35)
                add('udivdi3',uargs,divmod(q,1<<35))
                add('umoddi3',uargs,divmod(r,1<<35))
            for name,value in [('addvdi3',a+b),('subvdi3',a-b),('mulvdi3',a*b)]:
                if -sign<=value<sign:add(name,args,pair(value))
        for a in vals:
            if a!=-sign:
                add('negvdi2',pair(a),pair(-a))
                add('absvdi2',pair(a),pair(abs(a)))
    # Checked 36-bit results, including the exact signed boundaries.
    s=1<<35
    vals=[0,1,-1,2,-2,s-1,-s,-s+1,1<<17,-(1<<17)]
    vals += [rng.randrange(-s,s) for _ in range(16)]
    for a in vals:
        if a!=-s:
            add('negvsi2',(a&WORD,),((-a)&WORD,))
            add('absvsi2',(a&WORD,),(abs(a),))
        for b in vals[:10]:
            for name,value in [('addvsi3',a+b),('subvsi3',a-b),('mulvsi3',a*b)]:
                if -s<=value<s:add(name,(a&WORD,b&WORD),(value&WORD,))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=8)
    a=p.parse_args()
    root,prefix,w=(x.resolve() for x in (a.git_root,a.prefix,a.work))
    w.mkdir()
    parent=json.loads(PARENT.read_text());build=json.loads(BUILD.read_text())
    require(parent['build_sha256']==sha(BUILD),'build ancestry')
    for k,h in parent['source_sha256'].items():require(sha(root/k)==h,'source drift '+k)
    for k,h in parent['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    env.pop('SIMH_PDP6',None)
    env['TMPDIR']=os.environ.get('TMPDIR') or str(Path.home()/'tmp')
    archives={}
    for key,v in build['archives'].items():
        require(sha(lib/key)==v['sha256'],'archive drift '+key)
        archives[key]=O['archive'](lib/key)
    crt=w/'crt.dobj';crtsrc=ROOT/'support/crt0-upstream-v1.s'
    L['run']([bin/'das','-F','-C','-O',crt,crtsrc],w/'crt.log',env)
    jobs=[]
    for bits in (71,72):
        for name,rows in sorted(cases(bits).items()):
            # Bounded batches avoid giant test images and simulator
            # step budgets, without dropping any oracle vector.
            for j in range(0,len(rows),128):
                sub=rows[j:j+128]
                for arch in ('base','pdp6'):jobs.append((bits,arch,name,j,sub))
    def task(job):
        bits,arch,name,j,rows=job
        raw='raw72/' if bits==72 else ''
        key=('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'
        libc=raw+'freestanding/libp10c-v2.a'
        d=w/('%d-%s-%s-%04d'%(bits,arch,name,j));d.mkdir()
        src=d/'oracle.s';src.write_text(V['assembly'](name,rows),encoding='ascii')
        f=d/'oracle.dobj'
        L['run']([bin/'das','-F','-C','-O',f,src],d/'assemble.log',env)
        paths={libc:lib/libc,key:lib/key}
        L['link_and_run'](bin,d,[crt,f],paths,[(key,name)],bits,env)
        objects,selected,defs=O['resolve'](
            [O['object_data'](O['words'](x)) for x in (crt,f)],
            {k:archives[k] for k in paths})
        target=archives[key]['index'][name]
        member=next(m for m in build['archives'][key]['members'] if m['offset']==target)
        require((key,target) in selected,'wrong helper')
        return dict(bits=bits,arch=arch,archive=key,symbol=name,batch=j,
            vectors=len(rows),offset=target,member_sha256=member['object_sha256'],
            input_sha256=sha(src),object_sha256=sha(f),image_sha256=sha(d/'guest.dxr'),
            map_sha256=sha(d/'guest.map'),selected=[list(x) for x in selected],
            aap_pass=True,simh_pass=True)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        results=list(pool.map(task,jobs))
    covered={(r['archive'],r['offset']) for r in results}
    helpers={(r['archive'],r['symbol']) for r in results}
    n=sum(r['vectors'] for r in results)
    sources=dict(parent['source_sha256'])
    for f in (crtsrc,Path(__file__),
              ROOT/'tools/test-gcc-pdp6-runtime-abi-v30.py',
              ROOT/'tools/test-gcc-raw72-runtime-v38.py',
              ROOT/'tools/test-gcc-raw72-div-v36.py',
              ROOT/'tools/test-gcc-pdp6-library-abi-v103.py',
              ROOT/'misc/compat/test-wide-float-abi-v59s.py',
              ROOT/'misc/compat/test-gcc-wide-divider-v59m.py',
              ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py',
              ROOT/'tools/audit-gcc-pdp6-runtime-deps-v166.py'):
        sources[str(f.resolve().relative_to(root))]=sha(f)
    for k,h in sources.items():require(sha(root/k)==h,'source drift '+k)
    report=dict(schema='gcc-pdp6-runtime-integer-g4c1-v167',parent_sha256=sha(PARENT),
        build_sha256=sha(BUILD),source_sha256=sources,tool_sha256=sha(Path(__file__)),
        tools_sha256={**parent['tools_sha256'],**{k:sha(bin/k) for k in
            ('pdp6','pdp6-aap-batch-v1','dxrconvert')}},
        crt_sha256=sha(crt),rows=results,direct_member_instances=len(covered),
        distinct_direct_objects=len({r['member_sha256'] for r in results}),
        helper_profiles=len(helpers),links=len(results),guest_runs=2*len(results),
        oracle_calls=2*n,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print(len(results),'links;',2*len(results),'guest runs;',2*n,'oracle calls')
    print(len(helpers),'helper profiles;',len(covered),'direct member instances;',
          report['distinct_direct_objects'],'distinct object identities')


if __name__=='__main__':main()
