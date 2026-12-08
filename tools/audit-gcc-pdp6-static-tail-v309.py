#!/usr/bin/env python3
"""Replay the remaining static paths using exact historical probes."""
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
PARENT='c1080c0d9f03018dd574a0b00b0712116c675186375f32a66edfc0e94a0bda3b'
SPECS={
    'pointer':('PDP6-GCC-POINTER-SEQUENCES-20261207-V254.json','gcc-static-v254.CYmpMoYF/pointer-r4-v254'),
    'scalar':('PDP6-GCC-SCALAR-WIDTH-GUARDS-20261207-V258.json','gcc-narrow-v258.0cFpkLJQ/width-guards-r3-v258'),
    'carry':('PDP6-GCC-CARRY-OVERLAP-20261207-V248.json','gcc-carry-v248.H6LmXQIx/run-v248'),
    'div':('PDP6-GCC-DIV-LITERAL-REGRESSION-20261206-V240.json','gcc-special-arith-v240.39gdPGcf/regression-v240')
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:raise ValueError(msg)


def markers(p):
    return [l for l in p.read_text().splitlines() if l.startswith(('CASE ','REJECT ','DONE ','PRINT ','PRINT_DONE ','METADATA '))]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    p=M/'PDP6-GCC-STATIC-SOURCE-REBIND-20261207-V295.json'
    require(sha(p)==PARENT,'parent')
    parent=load(p)
    j=Path(parent['private_work'])/'joins-v295.json'
    require(sha(j)==parent['reports'][j.name],'join ledger')
    paths={(r['code'],r['alternative']):r['id'] for r in load(j)['paths'] if r['id'] in parent['remaining_unobserved_nonempty_paths']}
    require(len(paths)==12,'pending paths')
    f=M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json'
    require(sha(f)=='a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986','old final')
    old=load(f)
    # Bind the original reports through the final historical ledger.
    anchors=dict(old['manifest_sha256']);anchors.update(old['manifests'])
    for n in ('PDP6-GCC-CARRY-REPAIR-FINAL-20261207-V248.json','PDP6-GCC-DIV-LITERAL-FINAL-20261206-V240.json'):
        require(sha(M/n)==anchors[n],'historical checkpoint '+n)
        anchors.update(load(M/n)['manifests'])
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';das=a.prefix/'bin/das'
    require(sha(cc)=='61203e355aae2fe34b1d137d675de0dc5370b1d20ac2b24f9f9d448330ba1c3d' and sha(das)==old['tools_sha256']['das'],'tools')
    gdb=Path(shutil.which('gdb')).resolve()
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH'):env.pop(n,None)
    jobs=[];reports={}
    for family,(name,folder) in SPECS.items():
        require(sha(M/name)==anchors[name],'historical report '+name)
        report=load(M/name);reports[family]=sha(M/name)
        for r in report['profiles']:
            if family=='carry' and not r['profile'].startswith('new-'):continue
            if family=='div' and r['tag']!='new':continue
            profile='new-'+r['arch'] if family=='div' else r['profile']
            jobs.append((family,profile,r,Path.home()/'tmp'/folder/profile))
    require(len(jobs)==14,'profile extent')

    def task(t):
        family,name,r,s=t;d=a.work/family/name;d.mkdir(parents=True)
        result=dict(family=family,profile=name,status='FAIL')
        try:
            for n,k in (('probe.gdb','script_sha256'),('printer.s','printer_sha256'),('probe.dobj','object_sha256'),('seed.s','seed_sha256')):
                require(sha(s/n)==r[k],'old artifact '+str(s/n))
            for n in ('probe.gdb','seed.c'):shutil.copyfile(s/n,d/n)
            with (d/'gdb.log').open('xb') as log:
                subprocess.run([gdb,'-nx','-batch','-x','probe.gdb',cc],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=240)
            txt=(d/'gdb.log').read_text()
            require('exited normally' in txt and 'Python Exception' not in txt and 'Traceback' not in txt,'GDB completion')
            before,after=markers(s/'gdb.log'),markers(d/'gdb.log')
            require(before==after,'marker delta')
            require(sha(d/'seed.s')==r['seed_sha256'] and sha(d/'printer.s')==r['printer_sha256'],'printer/seed identity')
            wrapped=d/'wrapped.s';wrapped.write_bytes(b'.text\n'+(d/'printer.s').read_bytes())
            subprocess.run([das,'-c','-o',d/'probe.dobj',wrapped],env=env,check=True,timeout=60)
            require(sha(d/'probe.dobj')==r['object_sha256'],'object identity')
            counts=Counter();rejected=0
            for line in after:
                z=line.split()
                if z[0]=='REJECT':rejected+=1;continue
                if z[0] not in ('CASE','PRINT'):continue
                if family=='carry':
                    if int(z[3])==0:rejected+=1;continue
                    pair=int(z[2]),int(z[4])
                else:pair=int(z[2]),int(z[3])
                if pair in paths:counts[paths[pair]]+=1
            require(counts,'no pending path observed')
            result.update(status='PASS',observations=dict(counts),accepted=sum(counts.values()),rejected=rejected,
                          markers=len(after),script_sha256=sha(d/'probe.gdb'),printer_sha256=sha(d/'printer.s'),
                          object_sha256=sha(d/'probe.dobj'),seed_sha256=sha(d/'seed.s'),log_sha256=sha(d/'gdb.log'))
        except Exception as exc:result['error']=str(exc)
        return result

    rows=[]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(task,jobs):
            rows.append(r);print(r['family'],r['profile'],r['status'],r.get('error',''),flush=True)
    require(sha(cc)=='61203e355aae2fe34b1d137d675de0dc5370b1d20ac2b24f9f9d448330ba1c3d','compiler drift')
    counts=Counter()
    for r in rows:counts.update(r.get('observations',{}))
    missing=sorted(set(paths.values())-set(counts))
    out=dict(schema='gcc-pdp6-static-tail-v309',parent_sha256=PARENT,cc1_sha256=sha(cc),script_sha256=sha(__file__),
             historical_reports=reports,profiles=rows,observations=dict(counts),missing=missing,
             exact_objects=sum(r['status']=='PASS' for r in rows),new_guest_runs=0,source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',out['exact_objects'],'objects',len(counts),'paths',sum(counts.values()),'observations',flush=True)
    require(not missing and out['exact_objects']==14,'incomplete replay')


if __name__=='__main__':main()
