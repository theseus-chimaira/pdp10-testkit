#!/usr/bin/env python3
"""Recompile retained natural source cells after the AC0 constraint repair.

Use the exact original cc1 command and source. Only changed assembly
gets new objects, independently replayed image/map and two guest runs.
This does not requalify archives or the entire producer inventory.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-COUNT-CONTEXT-FINAL-20261206-V235.json'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C,O,sha,require,L,guest=(V[k] for k in ('C','O','sha','require','L','guest'))


def load(p):return json.loads(Path(p).read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','regression','provenance-root','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=8);a=p.parse_args();w=a.work;w.mkdir();prior=load(PARENT)
    require(sha(PARENT)=='0c07ce56300de8b7269a7868cd58764631b409dcadff232b1514da2953ccf458','parent');reg=load(a.regression);require(reg['parent_sha256']==sha(PARENT) and reg['script_sha256']==sha(ROOT/'tools/test-gcc-pdp6-index-ac0-v236.py'),'regression evidence')
    old=load(M/'PDP6-GCC-REBIND-FINAL-20261206-V234.json');require(sha(M/'PDP6-GCC-REBIND-FINAL-20261206-V234.json')==prior['parent_sha256'],'v234 lineage')
    for n,h in old['manifests'].items():require(sha(M/n)==h,'retained evidence '+n)
    nat=load(M/'PDP6-GCC-NATURAL-REBIND-20261206-V226.json');im=load(M/'PDP6-GCC-IMAGE-FORMS-20261206-V234.json');im={r['cell']:r for r in im['natural']};require(len(im)==len(nat['rows'])==924,'natural domain')
    prov={}
    for n in ('PDP6-GCC-PROVENANCE-REBIND-20261206-V234.json','PDP6-GCC-SUPPLEMENTARY-PROVENANCE-20261206-V234.json'):
        for r in load(M/n)['rows']:prov[r['cell']]=r
    require(len(prov)==924,'producer domain')
    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';cc1=lib/'cc1';bin=a.prefix/'bin';require(sha(cc1)==reg['cc1_sha256'],'cc1');env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(k,None)
    for n,h in prior['tools_sha256'].items():
        if n!='kcc':require(sha(bin/n)==h,'tool '+n)
    for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    arcs={n:O['archive'](lib/n) for n in prior['archive_sha256']};crt,abort=w/'crt.dobj',w/'abort.dobj'
    for o,s in ((crt,C['CRT']),(abort,ROOT/'support/abort-v1.s')):L['run']([bin/'das','-F','-C','-O',o,s],o.with_suffix('.log'),env)
    def cell(r):
        n=r['cell'];d=w/n;d.mkdir();src=a.provenance_root/('provenance-r2-v234' if n.startswith('main-') else 'supplementary-provenance-r2-v234')/n;art=Path(r['prior_artifact']);q=prov[n];h=im[n]
        require(sha(src/'oracle.c')==r['source_sha256']==q['input_sha256'] and sha(src/'oracle.s')==r['assembly_sha256']==h['assembly_sha256'],'input '+n)
        require(sha(src/'command.json')==q['command_sha256'],'command '+n);cmd=load(src/'command.json');require(sha(Path(cmd[0]))==reg['old_cc1_sha256'],'old compiler '+n)
        for f,k in (('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):require(sha(art/f)==r[k]==h[k],'prior artifact '+n+' '+f)
        (d/'oracle.c').write_bytes((src/'oracle.c').read_bytes());cmd[0]=str(cc1);(d/'command.json').write_text(json.dumps(cmd)+'\n')
        with (d/'compile.log').open('wb') as log:subprocess.run(cmd,cwd=d,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=90)
        asm=d/'oracle.s';same=sha(asm)==r['assembly_sha256'];out=dict(r,assembly_sha256=sha(asm),old_assembly_sha256=r['assembly_sha256'],identical=same,command_sha256=sha(d/'command.json'))
        if not same:
            obj=d/'oracle.dobj';L['run']([bin/'das','-F','-C','-O',obj,asm],d/'assemble.log',env);raw='raw72/' if r['bits']==72 else '';keys=(raw+'freestanding/libp10c-v2.a',('pdp6/' if r['arch']=='pdp6' else '')+raw+'libgcc.a');roots=[crt,obj,abort]
            L['run']([bin/'dlink','--integer-abi=%d'%r['bits'],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,*[lib/k for k in keys]],d/'link.log',env);addr,link=C['replay'](roots,{k:arcs[k] for k in keys},d,(),False);logs=guest(bin,d,addr,env,tuple(r['expected']),False);out.update(object_sha256=sha(obj),**link,**logs);print('Changed PASS',n,flush=True)
        return out
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:rows=list(ex.map(cell,nat['rows']))
    n=sum(not r['identical'] for r in rows);require(sha(cc1)==reg['cc1_sha256'],'compiler changed')
    result=dict(schema='gcc-pdp6-index-replay-v236',parent_sha256=sha(PARENT),regression_sha256=sha(a.regression),script_sha256=sha(Path(__file__)),cc1_sha256=sha(cc1),rows=rows,identical=924-n,changed=n,guest_runs=2*n,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',924-n,'identical;',n,'changed;',2*n,'new guests',flush=True)


if __name__=='__main__':main()
