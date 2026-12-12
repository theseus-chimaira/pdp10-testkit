#!/usr/bin/env python3
"""Reconstruct historical/current G4 C header dependencies with both drivers.

The retained historical prefix is evidence, not a substitute for the live
compiler. Compare the complete resolved dependency sets and actual bytes.
This does not retroactively claim historical per-header hashes for files
that were not bound in the original manifests.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import shlex
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
R=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-callers-v330.py'))
sha,require=R['sha'],R['require']
LIB=R['LIB']
OLD_CC='7997107ae1d4d161a25bcc6c2ec7632a0b9ec13c4f893daf3a52c84c8151cec2'
CONSOLE='PDP6-GCC-RUNTIME-CONSOLE-LINK-20261205-V171A.json'
CONSOLE_SHA='bf6299092016aecabfb9318b7623ec8929256bcbf47152276662aabfe2a69268'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','old-prefix','work','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();a.work.mkdir();prefixes={'historical':a.old_prefix.resolve(),'current':a.prefix.resolve()}
    require(sha(M/R['INSTALL'])==R['INSTALL_SHA'],'installed manifest')
    install=json.loads((M/R['INSTALL']).read_text());require(sha(prefixes['historical']/LIB/'cc1')==OLD_CC,'old compiler')
    for k,h in install['files'].items():require(sha(prefixes['current']/k)==h,'installed file '+k)
    jobs=[];parents={};recorded={}
    for group,n,folder,count,h in V['DOMAINS']:
        m=M/('PDP6-GCC-RUNTIME-'+n+'.json');require(sha(m)==h,'manifest '+group);parents[m.name]=h
        hist=json.loads(m.read_text());require(len(hist['rows'])==count,'domain extent')
        for k,digest in hist['header_sha256'].items():
            for prefix in prefixes.values():require(sha(prefix/k)==digest,'recorded header '+k)
            recorded[k]=digest
        for r in hist['rows']:
            if r['opt']=='asm':continue
            cell='%d-%s-%s-%s'%(r['bits'],r['arch'],r['opt'],r['tag']);src=Path.home()/'tmp'/folder/cell/'oracle.c'
            require(sha(src)==r['input_sha256'],'historical source '+cell)
            jobs.append((group,cell,src,r['bits'],r['arch'],r['opt']))
    for group,n,folder,count,h in R['DOMAINS']:
        if group not in ('compat','remaining'):continue
        m=M/('PDP6-GCC-RUNTIME-'+n+'.json');require(sha(m)==h,'manifest '+group);parents[m.name]=h
        hist=json.loads(m.read_text());require(len(hist['rows'])==count,'domain extent')
        for r in hist['rows']:
            cell='%d-%s-%s'%(r['bits'],r['arch'],r['tag']);src=Path.home()/'tmp'/folder/cell/'oracle.c'
            if not src.is_file():continue
            if group=='compat':require(sha(src)==r['input_sha256'],'historical C')
            else:
                helper=R['C']['HELPER'];require(sha(helper)==hist['source_sha256'][str(helper.relative_to(ROOT.parent))],'helper identity')
                require(src.read_text()==helper.read_text()+'\nvolatile unsigned fail_id;\n','historical C')
            jobs.append((group,cell,src,r['bits'],r['arch'],'O2'))
    require(sha(M/CONSOLE)==CONSOLE_SHA,'console manifest');parents[CONSOLE]=CONSOLE_SHA
    hist=json.loads((M/CONSOLE).read_text());src=ROOT/'misc/compat/gcc-p10stdio-daimos-link-v1.c'
    require(sha(src)==hist['source_sha256'][str(src.relative_to(ROOT.parent))],'console source')
    jobs.extend(('console',arch,src,71,arch,'O2') for arch in ('base','pdp6'))
    def task(job):
        group,cell,src,bits,arch,opt=job;d=a.work/group/cell;d.mkdir(parents=True)
        dependencies={};row=dict(group=group,cell=cell,source_sha256=sha(src))
        for label,prefix in prefixes.items():
            env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
            for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
            flags=['-march='+arch,'-mlong-long-%dbit'%bits,'-'+opt,'-fno-builtin']
            if group=='remaining':flags+=['-fno-common']
            elif group=='console':flags+=['-std=c89','-ffreestanding']
            else:flags+=['-std=c99','-ffreestanding']
            if group in ('core','optional'):
                flags+=['-fno-common','-I',prefix/'pdp10-dec-none/include','-I',prefix/'lib/kcc/include' if group=='core' else ROOT/'support/include']
            cmd=[prefix/'bin/pdp10-dec-none-gcc',*flags,'-M',src]
            r=subprocess.run(list(map(str,cmd)),env=env,capture_output=True,timeout=30)
            (d/(label+'.d')).write_bytes(r.stdout);(d/(label+'.log')).write_bytes(r.stderr)
            require(r.returncode==0 and b':' in r.stdout,'dependency extraction '+cell)
            paths=shlex.split(r.stdout.decode('ascii').replace('\\\n',' ').split(':',1)[1]);deps={}
            for f in map(Path,paths):
                if f.resolve()==src.resolve():continue
                if f.is_relative_to(prefix):name='prefix/'+str(f.relative_to(prefix))
                elif f.is_relative_to(ROOT):name='testkit/'+str(f.relative_to(ROOT))
                else:raise ValueError('unbound header '+str(f))
                require(name not in deps,'duplicate dependency');deps[name]=sha(f)
            dependencies[label]=deps
        old,new=dependencies['historical'],dependencies['current']
        row.update(dependencies=dependencies,added=sorted(new.keys()-old.keys()),removed=sorted(old.keys()-new.keys()),changed=sorted(k for k in old.keys()&new.keys() if old[k]!=new[k]),status='IDENTICAL' if old==new else 'DRIFT')
        return row
    with ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(task,jobs))
    require(len({(r['group'],r['cell']) for r in rows})==len(rows),'unique C callers')
    result=dict(schema='gcc-pdp6-runtime-headers-v331',script_sha256=sha(__file__),parents=parents,recorded_header_hashes=recorded,compiler_sha256={k:sha(p/LIB/'cc1') for k,p in prefixes.items()},rows=rows,counts=dict(Counter(r['status'] for r in rows)))
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print(len(rows),result['counts']);print('drift',[(r['cell'],r['added'],r['removed'],r['changed']) for r in rows if r['status']=='DRIFT'])

if __name__=='__main__':main()
