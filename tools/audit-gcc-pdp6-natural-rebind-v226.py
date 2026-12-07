#!/usr/bin/env python3
"""Recompile the exact 924 natural v220b cells under v225.

Only changed assemblies need new objects and guest runs; validate their
complete image and selected archives independently. Unchanged images
retain their v221 source-bound replay and original guest results.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-emitted-price-v208.py'))
G=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C,O,sha,require,L,guest=(G[k] for k in ('C','O','sha','require','L','guest'))
PARENT=M/'PDP6-GCC-NARROW-FLOAT-FINAL-20261206-V225.json'


def load(p):return json.loads(Path(p).read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','runtime-report','frame-work','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=6);a=p.parse_args();w=a.work;w.mkdir();prior=load(PARENT)
    require(sha(PARENT)=='6d3029ec66aa5083306bb3f7676c6f1eb6bdd51ca576eda2d773df54c9ac2e72','v225 anchor')
    rr=load(a.runtime_report);require(rr['parent_sha256']==sha(PARENT) and rr['script_sha256']==sha(ROOT/'tools/recheck-gcc-pdp6-runtime-v226.py'),'runtime report');require(rr['archive_sha256']==prior['archive_sha256'] and rr['driver_selection']==prior['driver_selection'] and len(rr['gcc_objects'])==72 and rr['archive_members']==263,'runtime identity')
    oldfinal=load(M/'PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V221.json');require(sha(M/'PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V221.json')=='12354b44f05eb2544970f2e45576d3e5edfbd36d0e983f6b1ef36b317eb1ea5a','v221 anchor')
    hf=M/'PDP6-GCC-HOST-REBIND-20261206-V221.json.gz';require(sha(hf)==oldfinal['manifests'][hf.name],'host evidence');host=json.load(gzip.open(hf,'rt'));href={r['cell']:r for r in host['natural_rows']};del host
    frame=load(M/'PDP6-GCC-FRAME-REPAIR-FINAL-20261206-V220B.json');sf=M/'PDP6-GCC-FRAME-REPAIR-SCAN-20261206-V220B.json';rf=M/'PDP6-GCC-FRAME-REPAIR-REPLAY-20261206-V220B.json';require(all(sha(f)==frame['manifests'][f.name] for f in (sf,rf)),'frame evidence');scan=load(sf);changed={r['cell']:r for r in load(rf)['rows']}
    oldrows={}
    for r in load(M/V['MAIN'])['rows']:
        name='%s%d-%s-%s-%s'%('' if r['artifact_origin'].endswith('-extra') else 'candidate-',r['bits'],r['arch'],r['opt'],Path(r['fixture']).stem);oldrows['main-'+name]=r
    for n,b,tag in V['EXTRA']:
        for r in load(M/n)['rows']:
            ident=('%s-'%r['kind'] if 'kind' in r else '')+'%d-%s-%s'%(r['bits'],r['arch'],r['opt']);oldrows[tag+'-'+ident]=r
    require(len(oldrows)==len(href)==len(scan['natural_rows'])==924 and set(oldrows)==set(href),'natural domain')
    include=set()
    for n in ('PDP6-GCC-AC0-PACKED-20261205-V186.json','PDP6-GCC-PACKED-UNION-REGRESSION-20261205-V192.json','PDP6-GCC-PACKED-MIXED-GRID-REGRESSION-20261205-V194.json'):
        include.update(tuple(r[k] for k in ('bits','arch','opt','fixture')) for r in load(M/n)['rows'])
    require(len(include)==148,'include domain')
    bin=a.prefix/'bin';lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(n,None)
    def bind():
        drift={}
        for n,h in prior['source_sha256'].items():
            c=sha(ROOT.parent/n)
            if c==h:continue
            d=prior['retained_source_drift'][n];require(d['retained_sha256']==h,'retained source '+n)
            if 'snapshot' in d:require(sha(Path(d['snapshot']))==h,'snapshot '+n)
            else:
                repo,rel=n.split('/',1);require(hashlib.sha256(subprocess.check_output(['git','-C',ROOT.parent/repo,'show',d['commit']+':'+rel])).hexdigest()==h,'committed source '+n)
            drift[n]=dict(d,current_sha256=c)
        for n,h in prior['tools_sha256'].items():require(sha(bin/n)==h,'tool '+n)
        for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
        require(sha(lib/'cc1')==prior['driver_selection']['cc1'],'cc1');return drift
    drift=bind();arcs={n:O['archive'](lib/n) for n in prior['archive_sha256']};crt,abort=w/'crt.dobj',w/'abort.dobj'
    for obj,src in ((crt,C['CRT']),(abort,ROOT/'support/abort-v1.s')):L['run']([bin/'das','-F','-C','-O',obj,src],obj.with_suffix('.log'),env)
    oldcrt=a.frame_work/'changed-v220b';require(all(sha(f)==sha(oldcrt/f.name) for f in (crt,abort)),'startup identity')
    def cell(r):
        name=r['cell'];d=w/name;d.mkdir();src=a.frame_work/'natural-scan-r3-v220b'/name/'oracle.c';prev=src.with_suffix('.s');q=oldrows[name];art=Path(r['origin']) if r['identical'] else a.frame_work/'changed-v220b'/name;old=changed.get(name,q);h=href[name]
        require(sha(src)==r['source_sha256']==q['input_sha256'] and sha(prev)==r['assembly_sha256'],'source or prior assembly '+name)
        for fn,k in (('oracle.dobj','object_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):require(sha(art/fn)==old[k],'old artifact '+name+' '+fn)
        for k in ('object_sha256','image_sha256','map_sha256','selected'):require(old[k]==h[k],'old replay '+name+' '+k)
        (d/'oracle.c').write_bytes(src.read_bytes());args=['-march='+r['arch'],'-mlong-long-%dbit'%r['bits'],'-std=c99','-'+r['opt'],'-fno-builtin','-fno-common','-ffreestanding']
        if name.startswith('main-'):
            args+=['-I',str(ROOT/'support/gcc'),'-I',str(ROOT/'support/common')]
            if tuple(r[k] for k in ('bits','arch','opt','fixture')) in include:args+=['-I',str(ROOT/'support/include')]
        asm=d/'oracle.s'
        with (d/'compile.log').open('wb') as log:subprocess.run([bin/'pdp10-dec-none-gcc',*args,'-S','oracle.c','-o','oracle.s'],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        # The three supplementary manifests have an explicit (0,0)
        # oracle in their original harnesses, not an expected field.
        expected=q['expected'] if name.startswith('main-') else [0,0]
        same=sha(asm)==sha(prev);out=dict(cell=name,source_sha256=sha(src),assembly_sha256=sha(asm),old_assembly_sha256=sha(prev),identical=same,arch=r['arch'],bits=r['bits'],opt=r['opt'],fixture=r['fixture'],prior_artifact=str(art),expected=expected)
        if same:out.update({k:old[k] for k in ('object_sha256','image_sha256','map_sha256','selected','aap_log_sha256','simh_log_sha256')})
        else:
            obj=d/'oracle.dobj';L['run']([bin/'das','-F','-C','-O',obj,asm],d/'assemble.log',env);raw='raw72/' if r['bits']==72 else '';keys=(raw+'freestanding/libp10c-v2.a',('pdp6/' if r['arch']=='pdp6' else '')+raw+'libgcc.a');roots=[crt,obj,abort]
            L['run']([bin/'dlink','--integer-abi=%d'%r['bits'],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots,*[lib/n for n in keys]],d/'link.log',env);addr,link=C['replay'](roots,{n:arcs[n] for n in keys},d,(),False);logs=guest(bin,d,addr,env,tuple(expected),False);out.update(object_sha256=sha(obj),**link,**logs);print('Changed PASS',name,flush=True)
        return out
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:rows=list(ex.map(cell,scan['natural_rows']))
    require(bind()==drift,'source change during replay');n=sum(not r['identical'] for r in rows)
    result=dict(schema='gcc-pdp6-natural-rebind-v226',parent_sha256=sha(PARENT),runtime_report_sha256=sha(a.runtime_report),old_host_sha256=sha(hf),script_sha256=sha(Path(__file__)),retained_source_drift=drift,cc1_sha256=sha(lib/'cc1'),rows=rows,identical=924-n,changed=n,guest_runs=2*n,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',924-n,'identical;',n,'changed;',2*n,'new guests',flush=True)


if __name__=='__main__':main()
