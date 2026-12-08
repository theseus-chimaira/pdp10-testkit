#!/usr/bin/env python3
"""Rebind synthetic compiler injections to v236.

Retain the original injection contracts and replay exact objects,
archive extraction and images. Observer checks are separate.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import hashlib
import os
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-volatile-pair-v196a.py'))
C,O,sha,require,L,guest=(V[k] for k in ('C','O','sha','require','L','guest'))
PARENT=M/'PDP6-GCC-SCALAR-PRECISION-REPAIR-FINAL-20261207-V258.json'


def load(p):return json.loads(p.read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','artifact-root','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=4);a=p.parse_args();w=a.work;w.mkdir();ar=a.artifact_root
    prior=load(PARENT);require(sha(PARENT)=='7c698a25790285daf384b758f88da22253c6e0b57712e107af36f45c847bb9f3','parent identity')
    bin=a.prefix/'bin';lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    def check():
        drift={}
        for n,h in prior['source_sha256'].items():
            c=sha(ROOT.parent/n)
            if c==h:continue
            d=prior['retained_source_drift'][n]
            require(d['retained_sha256']==h,'retained source '+n)
            if 'snapshot' in d:require(sha(Path(d['snapshot']))==h,'snapshot '+n)
            else:
                repo,rel=n.split('/',1)
                require(hashlib.sha256(subprocess.check_output(['git','-C',ROOT.parent/repo,'show',d['commit']+':'+rel])).hexdigest()==h,'committed source '+n)
            drift[n]=dict(d,current_sha256=c)
        for n,h in prior['tools_sha256'].items():
            if n!='kcc':require(sha(bin/n)==h,'tool '+n)
        for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
        require(sha(lib/'cc1')==prior['driver_selection']['cc1'],'cc1');return drift
    drift=check()
    ancestry={}
    def bound(final,name):
        f=M/final;q=M/name;require(sha(q)==load(f)['manifests'][name],'manifest '+name);ancestry[final]=sha(f);ancestry[name]=sha(q);return load(q)
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'v221 report '+n)
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    gdb=Path(shutil.which('gdb')).resolve();arcs={n:O['archive'](lib/n) for n in prior['archive_sha256']}
    crt,abort=w/'crt.dobj',w/'abort.dobj'
    for obj,src in ((crt,C['CRT']),(abort,ROOT/'support/abort-v1.s')):L['run']([bin/'das','-F','-C','-O',obj,src],obj.with_suffix('.log'),env)
    retained=bound('PDP6-GCC-PACKED-PRICE-FINAL-20261206-V205A.json','PDP6-GCC-PACKED-PRICE-INJECTION-RECHECK-20261206-V205A.json');ret={r['configuration']:r for r in retained['rows']};jobs=[]
    for tag,version,base in (('split','V200B','gcc-packed-split-v200.r7JJNpjJ/inject-v200b-r2'),('symbol','V201A','gcc-packed-symbol-v201.EWt3mEDi/inject-v201a')):
        report=bound('PDP6-GCC-PACKED-'+tag.upper()+'-FINAL-20261206-'+version+'.json','PDP6-GCC-PACKED-'+tag.upper()+'-INJECTION-20261206-'+version+'.json');require(sha(gdb)==report['gdb_sha256'],'GDB identity')
        for r in report['rows']:
            if r['version']=='candidate':jobs.append((tag,ar/base,r))
    require(len(jobs)==24,'injection domain')
    def injection(job):
        tag,base,r=job;bits,arch,opt=(r[k] for k in ('bits','arch','opt'));name='candidate-%d-%s-%s'%(bits,arch,opt);old=base/name;ident=tag+'-'+name;d=w/ident;d.mkdir()
        require(ret[ident]['prior_artifacts']==r['artifacts'],'retained injection identity')
        for n,h in r['artifacts'].items():require(sha(old/n)==h,'old injection artifact '+n)
        for n,k in (('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):require(sha(old/n)==r[k],'old guest artifact '+n)
        for n in ('probe.c','oracle.c','inject.gdb')+ (('words.s',) if tag=='symbol' else ()):shutil.copyfile(old/n,d/n)
        with (d/'gdb.log').open('wb') as log:subprocess.run([gdb,'-nx','-batch','-x','inject.gdb',lib/'cc1'],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=90)
        trace=(d/'gdb.log').read_text();expected=24 if tag=='split' else 48;require('exited normally' in trace and ('INJECT_DONE %d'%expected) in trace and trace.count('\nINJECT ')==expected,'injection witness '+ident)
        with (d/'compile.log').open('wb') as log:subprocess.run([bin/'pdp10-dec-none-gcc','-march='+arch,'-mlong-long-%dbit'%bits,'-std=c99','-'+opt,'-fno-builtin','-fno-common','-ffreestanding','-S','oracle.c','-o','oracle.s'],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=60)
        objects=[crt]
        for n in ('probe','oracle')+(('words',) if tag=='symbol' else ()):
            require(sha(d/(n+'.s'))==r['artifacts'][n+'.s'],'changed injection '+ident+' '+n)
            obj=d/(n+'.dobj');L['run']([bin/'das','-F','-C','-O',obj,d/(n+'.s')],d/(n+'-assemble.log'),env);require(sha(obj)==r['artifacts'][n+'.dobj'],'changed injection object '+ident);objects.append(obj)
        objects.append(abort);raw='raw72/' if bits==72 else '';keys=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
        L['run']([bin/'dlink','--integer-abi=%d'%bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects,*[lib/n for n in keys]],d/'link.log',env)
        addr,link=C['replay'](objects,{n:arcs[n] for n in keys},d,(),False)
        for k in ('image_sha256','map_sha256','selected'):require(link[k]==r[k],'injection link drift '+ident)
        require(guest(bin,old,addr,env,tuple(r['expected']),True)=={k:r[k] for k in ('aap_log_sha256','simh_log_sha256')},'injection result')
        print('PASS injection',ident,flush=True)
        return dict(configuration=ident,witnesses=expected,gdb_log_sha256=sha(d/'gdb.log'),assembly_sha256={n:sha(d/n) for n in ('probe.s','oracle.s')},**link,retained_guest_runs=2)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:injections=list(ex.map(injection,jobs))
    print('PASS 24 injections and 48 retained guest results',flush=True)
    require(check()==drift,'source change during injection replay')
    out=dict(schema='gcc-pdp6-injection-rebind-v259',parent_sha256=sha(PARENT),manifest_sha256=ancestry,source_sha256=prior['source_sha256'],tools_sha256=prior['tools_sha256'],archive_sha256=prior['archive_sha256'],cc1_sha256=sha(lib/'cc1'),gdb_sha256=sha(gdb),script_sha256=sha(Path(__file__)),retained_source_drift=drift,injections=injections,retained_guest_runs=48,new_guest_runs=0,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')


if __name__=='__main__':main()
