#!/usr/bin/env python3
"""Rebind synthetic injections and marked memory requests to v221.

Only changed images need fresh observer execution. Revalidate exact old
inputs, independent link replay, guest results and negative controls.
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
PARENT=M/'PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V221.json'


def load(p):return json.loads(p.read_text())


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','artifact-root','frame-work','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=4);a=p.parse_args();w=a.work;w.mkdir();ar=a.artifact_root
    prior=load(PARENT);require(sha(PARENT)=='12354b44f05eb2544970f2e45576d3e5edfbd36d0e983f6b1ef36b317eb1ea5a','parent identity')
    # Bind retained tools to the committed v221 source, never to the
    # independently evolving native V5 / DSH build tree.
    frozen={'DAIMOS/userland/Makefile':('21b1aea01695','faaf4dcb6c5f69ca758fd1d8af6d90553b7251160729e75595b57e4dd3af8cd0'),
            'das/Makefile':('8b6bd4c71202','56993c693423cd475ce04d7ff3a8f5ee4e5f549c5deaddd2d88d049a70f7bdd1'),
            'das/das.c':('8b6bd4c71202','aebbc1b5cc03baedaf10d878e19e2dfe0feb943509cab6e377f3757a0cfcf781'),
            'das/das_native_runtime.h':('8b6bd4c71202','fd1c47bf6023807616e0e28bf380c2868c2903d344970814bce9c5acf62586c1')}
    drift={}
    def check():
        for n,h in prior['source_sha256'].items():
            actual=sha(ROOT.parent/n)
            if n not in frozen:require(actual==h,'source drift '+n);continue
            ref,current=frozen[n];repo,rel=n.split('/',1)
            b=subprocess.check_output(['git','-C',str(ROOT.parent/repo),'show',ref+':'+rel])
            require(hashlib.sha256(b).hexdigest()==h and actual==current,'unreviewed drift '+n)
            drift[n]=dict(commit=ref,retained_sha256=h,current_sha256=current)
        for n,h in prior['tools_sha256'].items():require(sha(a.prefix/'bin'/n)==h,'tool drift '+n)
        for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive drift '+n)
        require(sha(lib/'cc1')==prior['driver_selection']['cc1'],'cc1 drift')
    bin=a.prefix/'bin';lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';check()
    ancestry={}
    def bound(final,name):
        f=M/final;q=M/name;require(sha(q)==load(f)['manifests'][name],'manifest '+name);ancestry[final]=sha(f);ancestry[name]=sha(q);return load(q)
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'v221 report '+n)
    scan=bound('PDP6-GCC-FRAME-REPAIR-FINAL-20261206-V220B.json','PDP6-GCC-FRAME-REPAIR-SCAN-20261206-V220B.json')
    changed=bound('PDP6-GCC-FRAME-REPAIR-FINAL-20261206-V220B.json','PDP6-GCC-FRAME-REPAIR-REPLAY-20261206-V220B.json');ch={r['cell']:r for r in changed['rows']}
    current=load(M/'PDP6-GCC-FORM-REBIND-20261206-V221.json');require(len(current['forms'])==2253,'current inventory')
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
    # Bind each observer to its original inputs, executable and source
    # generator. Observe only the eight changed main-grid images.
    configs=(('scalar','V202A','PACKED-SCALAR','PACKED-TRANSACTIONS','test-gcc-pdp6-packed-transactions-v202.py','gcc-packed-scalar-v202.KLHQL5us/watch-v202a-r2','gcc-pdp6-packed-transactions-v202.c'),
             ('wide','V203A','PACKED-WIDE','PACKED-WIDE-TRANSACTIONS','test-gcc-pdp6-packed-wide-transactions-v203.py','gcc-packed-width-v203.iNo9d35x/watch-v203a','gcc-pdp6-packed-wide-transactions-v203.c'),
             ('sc','V205','PACKED-PRICE','SC-TRANSACTIONS','test-gcc-pdp6-sc-transactions-v205.py','gcc-packed-sc-v205.BqNSuPN2/grid-v205/observer',None),
             ('root','V206','SC-ROOT-SCALAR','SC-ROOT-TRANSACTIONS','test-gcc-pdp6-sc-root-transactions-v206.py','gcc-sc-static-v206.9FO7K1gx/grid-v206/observer',None))
    scells={(r['bits'],r['arch'],r['opt'],r['fixture']):r for r in scan['natural_rows'] if r['cell'].startswith('main-')};cells={r['cell']:r for r in scan['natural_rows']};work=[];models={}
    for tag,ver,final,detail,script,obs,fixture in configs:
        finalver='V205A' if tag=='sc' else ver;report=bound('PDP6-GCC-'+final+'-FINAL-20261206-'+finalver+'.json','PDP6-GCC-'+detail+'-20261206-'+ver+'.json');model=report['observer'];require(sha(ROOT/'tools'/script)==report['script_sha256'],'observer script '+tag)
        obs=ar/obs;exe=obs/('pdp6-aap-watch-v206' if tag=='root' else 'pdp6-aap-watch-v202');adapter=obs/('batch-watch-v206.c' if tag=='root' else 'batch-watch-v202.c')
        for n,h in model['input_sha256'].items():require(sha(ROOT.parent/n)==h,'observer input '+n)
        for f,k in ((exe,'observer_sha256'),(adapter,'adapter_sha256'),(obs/'apr-batch-core-v1.c','generated_cpu_sha256')):require(sha(f)==model[k],'observer identity '+str(f))
        models[tag]=model;mod=runpy.run_path(str(ROOT/'tools'/script))
        for r in report['rows']:
            bits,arch,opt=(r[k] for k in ('bits','arch','opt'));profile='%d-%s-%s'%(bits,arch,opt)
            if fixture:cell=scells[bits,arch,opt,fixture];oldlog=obs/('candidate-'+profile+'.log')
            else:cell=cells[('sc-dynamic-' if tag=='sc' else 'sc-root-'+r['kind']+'-')+profile];oldlog=Path(cell['origin'])/'watch.log'
            work.append((tag,mod,exe,r,cell,oldlog))
    require(len(work)==96,'observer grid')
    def watch(job):
        tag,mod,exe,r,cell,oldlog=job;n=cell['cell'];origin=Path(cell['origin']);oldaddr={s:int(v,8) for s,v in (l.split() for l in (origin/'guest.map').read_text().splitlines())}
        require(sha(origin/'guest.dxr')==r['image_sha256'],'old watch image '+n);require(sha(oldlog)==r.get('log_sha256',r.get('trace_sha256')),'old watch trace '+n)
        def inspect(log,addr):
            args=(False,) if tag in ('scalar','sc') else (r['kind'],) if tag=='root' else ();return json.loads(json.dumps(mod['inspect'](log,addr,*args)))
        require(inspect(oldlog,oldaddr)==r['groups'],'old request contract '+n)
        if tag=='sc':
            neg=origin/'watch-negative.log';require(sha(neg)==r['negative_trace_sha256'],'negative trace identity')
            try:inspect(neg,oldaddr)
            except ValueError:pass
            else:raise ValueError('negative accepted '+n)
        if cell['identical']:
            require(n not in ch,'unexpected change');return dict(cell=n,kind=tag,image_sha256=r['image_sha256'],trace_sha256=sha(oldlog),groups=r['groups'],fresh=False)
        d=a.frame_work/'changed-v220b'/n;q=ch[n];require(sha(d/'guest.dxr')==q['image_sha256'] and sha(d/'guest.map')==q['map_sha256'],'changed image identity')
        addr={s:int(v,8) for s,v in (l.split() for l in (d/'guest.map').read_text().splitlines())};log=w/(n+'.watch.log');request=w/(n+'.batch.txt');request.write_text('P10RUN_BATCH_V1\n%s\n1000\n1000\n100000000\n%s\n'%(d/'guest.dxr','\n'.join('%o'%addr[s] for s in ('__test_exit','fail_id'))))
        e=dict(env,WATCH202_S='%o'%addr['watch_scalar'],WATCH202_P='%o'%addr['watch_pair'],WATCH202_M='%o'%addr['phase'],WATCH206_P='%o'%addr.get('watch_parameter',0));L['run']([exe,request],log,e);t=log.read_text();require('P10RUN_STOP_V1 HALT' in t and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[s]) in t for i,s in enumerate(('__test_exit','fail_id'))),'observer guest result')
        groups=inspect(log,addr);print('PASS fresh observer',n,flush=True);return dict(cell=n,kind=tag,image_sha256=q['image_sha256'],trace_sha256=sha(log),groups=groups,fresh=True)
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:rows=list(ex.map(watch,work))
    require(sum(r['fresh'] for r in rows)==8 and sum(len(r['groups']) for r in rows)==1536,'observer coverage');check()
    out=dict(schema='gcc-pdp6-observer-rebind-v222',parent_sha256=sha(PARENT),manifest_sha256=ancestry,source_sha256=prior['source_sha256'],tools_sha256=prior['tools_sha256'],archive_sha256=prior['archive_sha256'],cc1_sha256=sha(lib/'cc1'),gdb_sha256=sha(gdb),script_sha256=sha(Path(__file__)),injections=injections,retained_source_drift=drift,observer_models=models,transactions=rows,retained_guest_runs=48,fresh_observer_runs=8,retained_observer_runs=88,marked_intervals=1536,retained_negative_controls=16,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS 96 observer cells; 1536 intervals; 8 fresh observations; 16 negative controls',flush=True)


if __name__=='__main__':main()
