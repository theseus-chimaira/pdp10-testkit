#!/usr/bin/env python3
"""Replay the eight focused v295 SUBREG printer profiles on v301."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
OLD='20dde6e79feda5cbcbd9f182c45021613b4f5cb074261b43e2a5e0891470fc75'
NEW='61203e355aae2fe34b1d137d675de0dc5370b1d20ac2b24f9f9d448330ba1c3d'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:raise ValueError(msg)


def markers(p):
    return [l for l in p.read_text().splitlines()
            if l.startswith(('CASE ','REJECT ','SIMPLIFY ','DONE '))]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--prior-printer-report',type=Path)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc)==NEW,'compiler')
    p=M/'PDP6-GCC-STATIC-SOURCE-REBIND-20261207-V295.json'
    require(sha(p)=='c1080c0d9f03018dd574a0b00b0712116c675186375f32a66edfc0e94a0bda3b','parent')
    parent=load(p);old=Path(parent['private_work'])
    jobs=[];reports={}
    for n in ('subreg-v265-current','subreg-v266-current'):
        p=old/(n+'.json')
        require(sha(p)==parent['reports'][p.name],'old report')
        r=load(p)
        require(r['cc1_sha256']==OLD and not r['errors'],'prior compiler/status')
        reports[n]=r
        for q in r['profiles']:jobs.append((n,q))
    require(len(jobs)==8,'profile domain')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),
             TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):
        env.pop(k,None)
    def task(job):
        n,q=job;s=old/n/q['profile'];d=a.work/n/q['profile'];d.mkdir(parents=True)
        r=dict(family=n,profile=q['profile'],status='FAIL')
        try:
            require(sha(s/'probe.gdb')==q['script_sha256'] and
                    sha(s/'gdb.log')==q['log_sha256'],'prior artifacts')
            for f in ('probe.gdb','seed.c'):shutil.copyfile(s/f,d/f)
            with (d/'gdb.log').open('xb') as log:
                subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,
                               env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=240)
            txt=(d/'gdb.log').read_text()
            require('exited normally' in txt and 'Python Exception' not in txt and
                    'Traceback' not in txt,'completion')
            require(markers(d/'gdb.log')==markers(s/'gdb.log'),'marker delta')
            require(sha(d/'seed.s')==sha(s/'seed.s'),'seed delta')
            require(len(q['sequences'])==q['accepted'],'case extent')
            for i,h in q['sequences'].items():
                f='seq-%03d.s'%int(i)
                require(sha(s/f)==sha(d/f)==h,'sequence '+f)
            r.update(status='PASS',cases=q['accepted'],recognized=q['recognized'],
                     log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'))
        except Exception as e:r['error']=str(e)
        return r
    rows=[]
    if a.prior_printer_report:
        previous=load(a.prior_printer_report)
        require(previous['cc1_sha256']==NEW and previous['counts']=={'PASS':8}
                and previous['cases']==1504,'retained current printer report')
        require(previous['script_sha256']==sha(a.prior_printer_report.parent/'initial-focused-v309.py'),
                'original audit source')
        retained={(r['family'],r['profile']):r for r in previous['rows']}
        require(len(retained)==8,'retained profile domain')
        for n,q in jobs:
            r=retained[n,q['profile']]
            d=a.prior_printer_report.with_suffix('')/n/q['profile']
            s=old/n/q['profile']
            require(r['status']=='PASS' and r['cases']==q['accepted'] and r['recognized']==q['recognized'],'retained profile')
            require(sha(d/'gdb.log')==r['log_sha256'] and
                    sha(d/'probe.gdb')==r['script_sha256']==q['script_sha256'],'retained artifacts')
            require(markers(d/'gdb.log')==markers(s/'gdb.log') and
                    sha(d/'seed.s')==sha(s/'seed.s'),'retained markers/seed')
            require(all(sha(d/('seq-%03d.s'%int(i)))==h for i,h in q['sequences'].items()),'retained sequences')
            rows.append(r)
    else:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for r in pool.map(task,jobs):
                rows.append(r);print(r['family'],r['profile'],r['status'],r.get('error',''),flush=True)
    C=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
    guests=[]
    for n,r in reports.items():
        for q in r['guests']:
            d=old/n/q['cell'];g=dict(family=n,cell=q['cell'],status='FAIL')
            try:
                require(q['status']=='pass' and not q['selected'],'prior guest')
                for file,key in (('oracle.s','source_sha256'),('guest.dxr','image_sha256'),
                                 ('guest.map','map_sha256'),('aap.log','aap_log_sha256'),
                                 ('simh.log','simh_log_sha256')):
                    require(sha(d/file)==q[key],'guest artifact '+file)
                objs=[d/('%d.dobj'%i) for i in range(len(q['objects']))]
                require([sha(p) for p in objs]==q['objects'],'guest objects')
                _,link=C['replay'](objs,{},d,(),False)
                require(link['image_sha256']==q['image_sha256'] and
                        link['map_sha256']==q['map_sha256'],'guest image')
                g.update(status='RETAINED_IDENTITY',checks=q['checks'],
                         negative=q['negative'],image_sha256=link['image_sha256'])
            except Exception as e:g['error']=str(e)
            guests.append(g)
    require(sha(cc)==NEW,'compiler drift')
    counts=Counter(r['status'] for r in rows);gc=Counter(g['status'] for g in guests)
    out=dict(schema='gcc-pdp6-focused-rebind-v309',cc1_sha256=NEW,
             script_sha256=sha(__file__),rows=rows,counts=dict(counts),
             cases=sum(r.get('cases',0) for r in rows),
             guests=guests,guest_counts=dict(gc),
             retained_model_runs=2*gc['RETAINED_IDENTITY'],fresh_model_runs=0,
             source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    if a.prior_printer_report:out['prior_printer_report_sha256']=sha(a.prior_printer_report)
    with a.output.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',dict(counts),out['cases'],dict(gc),flush=True)
    require(counts=={'PASS':8} and out['cases']==1504 and gc=={'RETAINED_IDENTITY':138},'incomplete rebind')


if __name__=='__main__':main()
