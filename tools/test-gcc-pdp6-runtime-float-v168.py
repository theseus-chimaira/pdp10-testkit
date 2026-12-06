#!/usr/bin/env python3
"""Direct floating-helper execution against exact current archive members.

Both architecture variants execute on PDP-6; this is not later-CPU
integration. Every return checks result words, callee-saved ACs and SP.
Bounded deterministic witnesses; previous full F matrices are not rerun.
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
F=runpy.run_path(str(ROOT/'tools/test-gcc-raw72-float-v37.py'))
A=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-native-addneg-v88.py'))
MUL=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-native-muldiv-v86.py'))
N=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-df-narrow-v79.py'))
K=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-conversion-archives-v104.py'))
C=K['oracle']
PRIOR=M/'PDP6-GCC-RUNTIME-INTEGER-REBASE-20261205-V167.json'


def sample(rows,limit):
    """Deterministic bounded witness selection across the full sequence."""
    rows=list(dict.fromkeys(rows))
    return rows if len(rows)<=limit else [
        rows[i*(len(rows)-1)//(limit-1)] for i in range(limit)]


def cases(bits):
    pair=V['pair'] if bits==71 else Q['pair']
    rows={k:list(v) for k,v in V['cases']().items()
          if ('float' in k or 'fix' in k) and 'di' not in k and '__kcc_' not in k}
    if bits==71:
        rows.update({k:v for k,v in V['cases']().items()
                     if ('float' in k or 'fix' in k) and 'di' in k and '__kcc_' not in k})
    else:
        rows.update({k:sample(v,128) for k,v in F['cases']().items()})
    # Expand all SI and native DI conversions with canonical values
    # spanning precision and word boundaries, fractional truncation.
    from fractions import Fraction
    for width,suffix in ((36,'si'),(bits,'di')):
        for signed in (True,False):
            lo=-(1<<(width-1)) if signed else 0
            hi=(1<<(width-1))-1 if signed else (1<<width)-1
            vals={lo,hi,0,1}
            for bit in (0,1,25,26,27,34,35,36,60,61,62,69,70,71):
                for sign in (-1,1):
                    for d in (-1,0,1):
                        v=sign*(1<<bit)+d
                        if lo<=v<=hi:vals.add(v)
            pack=lambda n: (n&WORD,) if width==36 else pair(n)
            for fp,prec in (('sf',27),('df',62)):
                fn='__float'+('' if signed else 'un')+suffix+fp
                # The historical unsigned SI helper spelling differs.
                if not signed and width==36:
                    fn='__floatunssisf' if fp=='sf' else '__floatunsidf'
                gn='__fix'+('' if signed else 'uns')+fp+suffix
                for n in sorted(vals):
                    rows.setdefault(fn,[]).append((pack(n),C['encode'](Fraction(n),prec)))
                    for d in (Fraction(0),Fraction(1,2),Fraction(-1,2)):
                        w=C['encode'](Fraction(n)+d,prec)
                        if w is None:continue
                        v=C['decode'](w,prec)
                        if lo<=int(v)<=hi and (signed or v>=0):
                            rows.setdefault(gn,[]).append((w,pack(int(v))))
    for op in ('adddf3','subdf3','negdf2'):
        rows['__'+op]=sample(A['cases'](op),128)
    for op in ('mul','div'):
        rows['__'+op+'df3']=sample(MUL['cases'](op),64)+sample(MUL['noncanonical_cases'](op),64)
    narrowing=list(N['cases']())
    rows['__truncdfsf2']=sample([(r[:2],r[2:3]) for r in narrowing],128)
    vals=[r[:2] for r in sample(narrowing,20)]
    rows['__cmpdf2']=[(a+b,((int(C['decode'](a,62)>C['decode'](b,62))-
                     int(C['decode'](a,62)<C['decode'](b,62)))&WORD,))
                     for a in vals for b in vals]
    if bits==71:
        for name in K['FP36']+K['SIGNED']+K['DI']:
            rows[name]=K['conversion_rows'](name)
    return {k:sample(v,128) for k,v in rows.items()}


def providers(bits,arch,name):
    raw='raw72/' if bits==72 else ''
    key=('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a'
    libc=raw+'freestanding/libp10c-v2.a'
    fp='freestanding/libp10fp36-pdp6-v1.a'
    signed='freestanding/libp10fp36-signed-df-pdp6-v1.a'
    if name in K['FP36']:return fp,[fp,libc,key]
    if name in K['SIGNED']:return signed,[signed,fp,libc,key]
    if name in K['DI']:return libc,[libc,key]
    return key,[libc,key]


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
        key,providers_=providers(bits,arch,name)
        d=w/('%d-%s-%s-%04d'%(bits,arch,name,j));d.mkdir()
        src=d/'oracle.s';src.write_text(V['assembly'](name,rows),encoding='ascii')
        f=d/'oracle.dobj'
        L['run']([bin/'das','-F','-C','-O',f,src],d/'assemble.log',env)
        paths={k:lib/k for k in providers_}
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
    print(len(jobs),'planned link cases',flush=True)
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
              ROOT/'tools/test-gcc-raw72-float-v37.py',
              ROOT/'tools/test-gcc-pdp6-native-addneg-v88.py',
              ROOT/'tools/test-gcc-pdp6-native-muldiv-v86.py',
              ROOT/'tools/test-gcc-pdp6-df-narrow-v79.py',
              ROOT/'tools/test-gcc-pdp6-conversion-archives-v104.py',
              ROOT/'tools/test-gcc-pdp6-constants-v74.py',
              ROOT/'tools/test-pdp6-df-rounded-v69.py',
              ROOT/'tools/audit-pdp6-gcc-price-forms-v7.py',
              ROOT/'tools/audit-gcc-pdp6-runtime-deps-v166.py'):
        sources[str(f.resolve().relative_to(root))]=sha(f)
    for k,h in sources.items():require(sha(root/k)==h,'source drift '+k)
    report=dict(schema='gcc-pdp6-runtime-float-g4c2-v168',parent_sha256=sha(PARENT),
        integer_rebase_sha256=sha(PRIOR),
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
