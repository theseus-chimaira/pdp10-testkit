#!/usr/bin/env python3
"""Rebuild each installed libgcc member from recorded recipes and source.

Use the live driver, retained generated headers, current repository
sources and independent archive decoder. Never update the installation.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
R = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
O, sha, require = R['O'], R['sha'], R['require']
KEYS = ('libgcc.a','pdp6/libgcc.a','raw72/libgcc.a','pdp6/raw72/libgcc.a')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','build','work','output','installation'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();prefix,build,w=(x.resolve() for x in (a.prefix,a.build,a.work));w.mkdir()
    require(sha(a.installation)=='d8b7e48f6175420d66e3e3d43a07ebb7f9f5aba3ccef36fc83ad50ca3e5b431b','installation manifest')
    ins=json.loads(a.installation.read_text())
    for k,h in ins['files'].items():require(sha(prefix/k)==h,'installed file '+k)
    lib=prefix/R['LIB'];bin=prefix/'bin';require(sha(lib/'cc1')==ins['compiler_sha256'],'installed compiler identity')
    clean=json.loads((M/'PDP6-GCC-PHASE-G-CLEAN-CONTEXT-20261208-V364.json').read_text())
    require(all(sha(build/n)==h for n,h in clean['generated_sha256'].items()),'generated header identity')
    src=M/'PDP6-GCC-RUNTIME-BUILD-20261205-V164.json';prior=json.loads(src.read_text())
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    orders={}
    for line in (build/'libgcc.mk').read_text().splitlines():
        if line.split(':',1)[0].endswith('libgcc.a') and ':' in line:
            k,rest=line.split(':',1);orders[str(Path(k))]=[str(Path(x)) for x in rest.split()]
    require(set(orders)==set(KEYS),'archive recipe domain')
    jobs=[];live={};tools={k:sha(bin/k) for k in ('pdp10-dec-none-gcc','das','darc')}
    for k in KEYS:
        live[k]=O['archive'](lib/k)
        rows=prior['archives'][k]['members'];require([r['member'] for r in rows]==orders[k],'member order '+k)
        jobs.extend((k,r) for r in rows)
    require(len(jobs)==220,'member extent')
    def run(cmd,log):
        with log.open('wb') as out:
            subprocess.run(list(map(str,cmd)),cwd=build,env=env,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=120)
    def task(job):
        k,r=job;member=r['member'];d=w/'members'/member;d.mkdir(parents=True)
        obj=d/'member.dobj';asm=d/'member.s';again=d/'reassembled.dobj'
        args=[x.replace('$GIT',str(ROOT.parent)).replace('$PREFIX',str(prefix)) for x in r['recipe']]
        cmd=[bin/'pdp10-dec-none-gcc',*args];run([*cmd,'-o',obj],d/'compile.log')
        acmd=cmd[:];acmd[acmd.index('-c')]='-E' if '-xassembler-with-cpp' in acmd else '-S';run([*acmd,'-o',asm],d/'assembly.log')
        run([bin/'das','-C','-O',again,asm],d/'reassemble.log');require(sha(again)==sha(obj),'assembly identity '+member)
        dep=cmd[:];dep[dep.index('-c')]='-M';raw=subprocess.check_output(list(map(str,dep)),cwd=build,env=env,stderr=subprocess.PIPE,timeout=60,text=True)
        (d/'dependencies.d').write_text(raw);deps={}
        for f in raw.replace('\\\n',' ').split(':',1)[1].split():
            path=(build/f).resolve()
            if path.is_relative_to(build):name='generated:'+str(path.relative_to(build))
            elif path.is_relative_to(prefix):name='prefix:'+str(path.relative_to(prefix))
            elif path.is_relative_to(ROOT.parent):name='source:'+str(path.relative_to(ROOT.parent))
            else:raise ValueError('unbound input '+str(path))
            deps[name]=sha(path)
        names=[e['name'] for e in r['exports']];offsets={live[k]['index'][n] for n in names};require(len(offsets)==1,'member export identity');off=offsets.pop()
        require(O['object_data'](O['words'](obj))==live[k]['members'][off],'installed member mismatch '+member)
        print(k,member,'PASS',flush=True)
        return dict(archive=k,member=member,offset=off,object_sha256=sha(obj),assembly_sha256=sha(asm),dependencies=deps,recipe=r['recipe'])
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(task,jobs))
    archives={}
    for k in KEYS:
        f=w/'archives'/k;f.parent.mkdir(parents=True,exist_ok=True)
        run([bin/'darc','-o',f,*[w/'members'/m/'member.dobj' for m in orders[k]]],f.with_suffix('.log'))
        require(sha(f)==sha(lib/k),'installed archive mismatch '+k);archives[k]=sha(f)
    for k,h in tools.items():require(sha(bin/k)==h,'tool changed')
    report=dict(schema='gcc-pdp6-libgcc-rebuild-v387',script_sha256=sha(__file__),recipe_manifest_sha256=sha(src),generated_makefile_sha256=sha(build/'libgcc.mk'),cc1_sha256=sha(lib/'cc1'),tools_sha256=tools,archive_sha256=archives,rows=rows)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('220 rebuilt members, 4 exact installed archives PASS')

if __name__=='__main__':main()
