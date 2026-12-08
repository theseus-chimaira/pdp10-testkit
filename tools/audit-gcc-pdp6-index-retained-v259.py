#!/usr/bin/env python3
"""Bind the v236 AC0 and sign-store witnesses to the v252 compiler.

Recompile the actual prior C source in every positive configuration.
Replay the prior synthetic recognizer/printer controls without changing
operands or expected results. Machine evidence is retained only after
exact assembly and object identity checks.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-SCALAR-PRECISION-REPAIR-FINAL-20261207-V258.json'
OLD=M/'PDP6-GCC-INDEX-REPAIR-FINAL-20261206-V236.json'

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-work','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir();prior=load(PARENT);old=load(OLD)
    require(sha(PARENT)=='7c698a25790285daf384b758f88da22253c6e0b57712e107af36f45c847bb9f3','parent')
    def bound(n):
        p=M/n;require(sha(p)==old['manifests'][n],'prior '+n);return load(p)
    reg=bound('PDP6-GCC-INDEX-AC0-REGRESSION-20261206-V236.json');store=bound('PDP6-GCC-SSTOREHI-20261206-V236.json');cc1=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';gcc=a.prefix/'bin/pdp10-dec-none-gcc';das=a.prefix/'bin/das';env=dict(os.environ,PDP10_PREFIX=str(a.prefix));require(sha(cc1)==prior['driver_selection']['cc1'],'cc1');require(sha(das)==prior['tools_sha256']['das'],'DAS')
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH'):env.pop(n,None)
    src=a.old_work/'guest-v236/index-ac0-v236.c';require(sha(src)==reg['source_sha256'],'source')
    def cell(r):
        n='new-%s-%d-%s-all'%(r['arch'],r['bits'],r['opt']);d=w/n;d.mkdir();out=d/'probe.s';flags=['-march='+r['arch'],'-mlong-long-%dbit'%r['bits'],'-'+r['opt']];require(Path(subprocess.check_output([gcc,*flags,'-print-prog-name=cc1'],text=True,env=env).strip()).resolve()==cc1.resolve(),'driver')
        subprocess.run([gcc,*flags,'-S',src,'-o',out],check=True,env=env,timeout=60);require(sha(out)==r['assembly_sha256'],'assembly '+n);obj=d/'probe.dobj';subprocess.run([das,'-F','-C','-O',obj,out],check=True,env=env,timeout=60);require(sha(obj)==r['objects'][1],'object '+n)
        return dict(cell=n,assembly_sha256=sha(out),object_sha256=sha(obj))
    with ThreadPoolExecutor(max_workers=4) as ex:rows=list(ex.map(cell,[r for r in reg['rows'] if r['tag']=='new']))
    require(len(rows)==16,'AC0 cells');st=[];gdb=shutil.which('gdb')
    for r in store['rows']:
        if r['tag']!='new':continue
        n='new-%s-%d'%(r['arch'],r['bits']);srcdir=a.old_work/'sstorehi-r3-v236'/n;d=w/('store-'+n);d.mkdir();require(sha(srcdir/'probe.gdb')==r['script_sha256'],'store script');shutil.copyfile(srcdir/'probe.gdb',d/'probe.gdb');shutil.copyfile(srcdir/'seed.c',d/'seed.c')
        with (d/'gdb.log').open('wb') as log:subprocess.run([gdb,'-nx','-batch','-x','probe.gdb',cc1],cwd=d,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=90)
        log=(d/'gdb.log').read_text();require('SIGN_REG 82\nSIGN_MEM -1\n' in log and 'exited normally' in log,'store recognition');require(sha(d/'seed.s')==r['seed_sha256'] and sha(d/'store.s')==r['printer_sha256'],'store assembly');s=d/'wrapped.s';s.write_text('.text\n'+(d/'store.s').read_text());o=d/'store.dobj';subprocess.run([das,'-c','-o',o,s],check=True,env=env,timeout=60);require(sha(o)==r['object_sha256'],'store object');st.append(dict(cell=n,object_sha256=sha(o),printer_sha256=sha(d/'store.s'),log_sha256=sha(d/'gdb.log')))
    require(len(st)==4 and sha(cc1)==prior['driver_selection']['cc1'],'store domain');result=dict(schema='gcc-pdp6-index-retained-v259',parent_sha256=sha(PARENT),cc1_sha256=sha(cc1),script_sha256=sha(Path(__file__)),rows=rows,store=st,index_cells=16,store_cells=4,retained_guest_runs=32,retained_store_intervals=504,source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 16 AC0 C cells / 4 HRREM recognizer cells exact',flush=True)

if __name__=='__main__':main()
