#!/usr/bin/env python3
"""Replay repaired dynamic-root probes on the current private compiler.

Retain the original context obligations. A length or elision witness
is not sufficient to close ordered memory access or semantic coverage.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT='7fab1666ec0d228730b97837ab5f9c74f4be9d41426035b6f58ab981dbbd4994'
SPECS=(
    ('blt','PDP6-GCC-BLT-LENGTH-20261207-V282.json',
     '472507cecd2ce5650befb182da2ec0951dc18704a83d92095b954cbe362a69c5',
     'check-v282.json','check-v282/strict'),
    ('extension','PDP6-GCC-EARLY-EXTENSION-20261207-V284.json',
     '404dd81ec28c124657a3022bf7e95b687b6735f2a20936e1e4da66db93b3a8bc',
     'strict-r2-v284.json','strict-r2-v284'),
    ('extv','PDP6-GCC-EXTV-LENGTH-20261207-V285.json',
     '156679ba075359bdeabb0380998530c3b3d4bb67bb39cfb29e92afd9a2d328da',
     'strict-r2-v285.json','strict-r2-v285'),
    ('movdi','PDP6-GCC-MOVDI-LENGTH-20261207-V286.json',
     '02f902b91de9e75fca823e13e30a01b03190d5c7243d083b09ee4188a057e1d0',
     'strict-v286.json','strict-v286'),
    ('extract','PDP6-GCC-MEMORY-EXTRACT-LENGTH-20261207-V287.json',
     'c22aa9014643ae2fa24df41b531de5abd300f02cab6b1ae4819f2b4c23108e64',
     'strict-r3-v287.json','strict-r3-v287'),
)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:raise ValueError(msg)


def markers(p):
    return [l.split() for l in p.read_text().splitlines()
            if l.startswith(('CASE ','REJECT ','DONE '))]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    p=M/'PDP6-GCC-DYNAMIC-REBIND-20261207-V297.json'
    require(sha(p)==PARENT,'parent')
    parent=load(p)
    q=Path(parent['private_work'])/'rebind-v297.json'
    require(sha(q)==parent['reports'][q.name],'dynamic ledger')
    ledger=load(q)
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc)==parent['cc1_sha256'],'compiler')
    jobs=[];anchors={}
    for family,name,h,report,folder in SPECS:
        p=M/name;require(sha(p)==h,'historical manifest')
        m=load(p);w=Path(m['private_work'])
        q=w/report
        rh=(m['report_sha256'] if family=='blt' else
            m['strict_report_sha256'] if family=='extension' else m['reports'][report])
        require(sha(q)==rh,'historical strict report')
        r=load(q)
        require(r['cc1_sha256']==m['cc1_sha256'],'historical compiler')
        rows=r['strict'] if family=='blt' else r['profiles']
        anchors[family]=dict(manifest=name,manifest_sha256=h,report_sha256=rh)
        for t in rows:
            require(t['status']=='PASS','historical profile')
            s=w/folder/t['profile']
            if family!='extension':s=s/'new'
            jobs.append((family,t,s))
    require(len(jobs)==24,'profile domain')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),
             TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):
        env.pop(k,None)

    def task(job):
        family,t,s=job
        d=a.work/family/t['profile'];d.mkdir(parents=True)
        r=dict(family=family,profile=t['profile'],status='FAIL')
        try:
            old=markers(s/'gdb.log')
            cases=[z for z in old if z[0]=='CASE']
            require(len(cases)==t['cases'],'historical extent')
            if family=='extension':
                require(sha(s/'gdb.log')==t['log_sha256'] and
                        [z[1:] for z in cases]==t['rows'],'historical elision log')
            else:
                hashes=[sha(s/('seq-%03d.s'%int(z[1]))) for z in cases]
                require(hashes==t['sequence_hashes'],'historical sequence binding')
            for n in ('probe.gdb','seed.c'):shutil.copyfile(s/n,d/n)
            with (d/'gdb.log').open('xb') as log:
                subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,
                               env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=240)
            log=(d/'gdb.log').read_text()
            require('exited normally' in log and 'Python Exception' not in log and
                    'Traceback' not in log,'current completion')
            require(markers(d/'gdb.log')==old,'recognition/length/elision drift')
            require(sha(d/'seed.s')==sha(s/'seed.s'),'seed drift')
            counts=Counter()
            for z in cases:
                if family=='extension':
                    counts[int(z[3])]+=1
                else:
                    n='seq-%03d.s'%int(z[1])
                    require(sha(d/n)==sha(s/n),'sequence drift')
                    counts[int(z[2])]+=1
            r.update(status='PASS',cases=len(cases),counts=dict(counts),
                     rejected=sum(z[0]=='REJECT' for z in old),
                     script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s'),
                     log_sha256=sha(d/'gdb.log'))
        except Exception as e:r['error']=str(e)
        return r

    rows=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(task,jobs):
            rows.append(r);print(r['family'],r['profile'],r['status'],r.get('error',''),flush=True)
    counts=Counter()
    for r in rows:counts.update({int(k):v for k,v in r.get('counts',{}).items()})
    require(sha(cc)==parent['cc1_sha256'],'compiler drift')
    joined=[]
    for r in ledger['obligations']:
        if len(r['current_codes'])==1 and r['current_codes'][0] in counts:
            code=r['current_codes'][0]
            r.update(length_or_elision_rebind=True,length_or_elision_observations=counts[code],
                     length_or_elision_families=sorted({t['family'] for t in rows if code in t.get('counts',{})}))
            joined.append(code)
        require(not r['qualification_complete'],'implicit closure')
    result=dict(schema='gcc-pdp6-length-root-rebind-v298',parent_sha256=PARENT,
                cc1_sha256=sha(cc),script_sha256=sha(__file__),anchors=anchors,profiles=rows,
                counts=dict(counts),joined_codes=sorted(joined),obligations=ledger['obligations'],
                cases=sum(counts.values()),rejected=sum(r.get('rejected',0) for r in rows),
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as out:json.dump(result,out,indent=2,sort_keys=True);out.write('\n')
    print('RESULT',result['cases'],'observations',len(joined),'roots',result['rejected'],'rejects',flush=True)
    require(all(r['status']=='PASS' for r in rows),'failed profiles retained')


if __name__=='__main__':main()
