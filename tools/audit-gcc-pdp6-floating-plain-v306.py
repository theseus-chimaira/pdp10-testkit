#!/usr/bin/env python3
"""Recompile the retained 300 floating TUs under the v301 compiler.

Require exact assembly before retaining old floating guest observations.
Any change stops this bounded audit and requires a separate guest replay.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-V300-FAILURE-REPAIR-20261207-V303.json'


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','frame-work','fold-root','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=6);a=ap.parse_args();w=a.work;w.mkdir();prior=load(PARENT)
    require(sha(PARENT)=='30ea36876a291acc59e47ee35ee578a52dec11daace6aa08f3933f43c2451055','parent')
    p=M/'PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V226.json';require(sha(p)=='651eee63167c01659740ec5328489636f93009b8fa61e3aa3af88277f184f032','floating baseline');f=M/'PDP6-GCC-FLOATING-GRID-20261206-V226.json';require(sha(f)==load(p)['manifests'][f.name],'floating report');ref=load(f)
    comp=Path((a.frame_work/'composed-v220b.log').read_text().splitlines()[0].split('Evidence: ')[1]);cc1=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';gcc=a.prefix/'bin/pdp10-dec-none-gcc';require(sha(cc1)==prior['cc1_sha256'],'cc1');env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(n,None)
    old=M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json';require(sha(old)=='a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986','old tool identity');old=load(old)
    for n,h in old['tools_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    def cell(r):
        c=r['cell'];dest=w/r['group']/c;dest.mkdir(parents=True);bits,arch,opt=(r[k] for k in ('bits','arch','opt'))
        if r['group']=='fold':base=(a.fold_root/c).parent;flags=['-std=gnu99','-march=pdp6','-mlong-long-%dbit'%bits,'-'+opt]
        else:base=comp/('%d-%s-sources'%(bits,c.split('-')[-1]));flags=['-std=c99','-march='+arch,'-mtune=pdp6','-mlong-long-%dbit'%bits,'-'+opt]
        sel=Path(subprocess.check_output([gcc,*flags,'-print-prog-name=cc1'],env=env,text=True).strip()).resolve();require(sel==cc1.resolve(),'driver selection')
        rows=[]
        for x in r['compiled']:
            src=base/x['name'];out=dest/(src.stem+'.s');require(sha(src)==x['source_sha256'],'source '+str(src));pr=subprocess.run([gcc,*flags,'-S',src,'-o',out],env=env,capture_output=True,timeout=90,check=True);out.with_suffix('.log').write_bytes(pr.stdout+pr.stderr);h=sha(out);rows.append(dict(name=x['name'],source_sha256=sha(src),assembly_sha256=h,identical=h==x['assembly_sha256']))
        return dict(group=r['group'],cell=c,compiled=rows,identical=all(x['identical'] for x in rows))
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:rows=list(pool.map(cell,ref['rows']))
    require(len(rows)==126 and sum(len(x['compiled']) for x in rows)==300,'floating domain');require(sha(cc1)==prior['cc1_sha256'],'cc1 drift')
    result=dict(schema='gcc-pdp6-floating-plain-v306',parent_sha256=sha(PARENT),script_sha256=sha(Path(__file__)),cc1_sha256=sha(cc1),prior_report_sha256=sha(f),rows=rows,identical=sum(x['identical'] for x in rows),translation_units=300,new_guest_runs=0,source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('RESULT',result['identical'],'of 126 cells;',sum(x['identical'] for r in rows for x in r['compiled']),'of 300 TUs',flush=True)
    require(result['identical']==126,'floating assembly changed')


if __name__=='__main__':main()
