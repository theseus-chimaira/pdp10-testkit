#!/usr/bin/env python3
"""Replay original strict compiler probes and compare exact outputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-NARROW-REPAIR-FINAL-20261207-V260.json'
ANCHOR='fa48be6caec9792cd0c385b646be8e76c80c53571bae16d51327ade7c6a46055'
SPECS={
 'mask':(255,'SEMANTIC-LEDGER-FINAL','INDEXED-MASK-SEMANTICS','masks-v255'),
 'constraints':(255,'SEMANTIC-LEDGER-FINAL','INDEXED-MASK-CONSTRAINTS','constraints-v255'),
 'boolean':(256,'SEMANTIC-LEDGER-FINAL','BOOLEAN-MEMORY','boolean-v256'),
 'halfword':(257,'SEMANTIC-LEDGER-FINAL','BOOLEAN-HALFWORD','halfword-r4-v257'),
 'pair':(253,'REBIND-FINAL','PAIR-NEG-BIAS','pair-r3-v253'),
 'integer':(254,'STATIC-COVERAGE-FINAL','INTEGER-SEQUENCES','integer-r5-v254'),
 'xor':(252,'XORDISI-REPAIR-FINAL','XORDISI-OVERLAP','overlap-v252'),
}

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def require(ok,msg):
    if not ok:raise ValueError(msg)
def name(tag,version):return 'PDP6-GCC-%s-20261207-V%d.json'%(tag,version)
def cases(log):return [l for l in log.splitlines() if l.startswith(('CASE ','DONE ','REJECT ','PRINT '))]

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=2)
    a=ap.parse_args();w=a.work;w.mkdir()
    require(sha(PARENT)==ANCHOR,'parent')
    p=load(PARENT);ancestry=dict(p['manifest_sha256'],**p['manifests'])
    prefix=Path(p['private_prefix']);cc=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';das=prefix/'bin/das'
    require(sha(cc)==p['cc1_sha256'] and sha(das)==p['tools_sha256']['das'],'tools')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    jobs=[];reports={}
    for family,(version,final,tag,folder) in SPECS.items():
        f,r=name(final,version),name(tag,version)
        for n in (f,r):require(sha(M/n)==ancestry[n],'historical '+n)
        old=load(M/f);ref=load(M/r);base=Path(old['private_work'])/folder
        require(sha(M/r)==old['manifests'][r] and ref['cc1_sha256']=='07e94c59a8589bc089b6f218e5aec012ddb28127d85f7c92cdc98d0600fe3864','report identity '+family)
        reports[family]=dict(report=r,sha256=sha(M/r),checkpoint=f,checkpoint_sha256=sha(M/f))
        for pr in ref['profiles']:
            if family=='xor' and not pr['profile'].startswith('new-'):continue
            jobs.append((family,base,pr))
    require(len(jobs)==28,'profile extent')
    def task(job):
        family,base,pr=job;profile=pr['profile'];src=base/profile
        d=w/family/profile;d.mkdir(parents=True)
        for f,k in (('probe.gdb','script_sha256'),('seed.s','seed_sha256'),('printer.s','printer_sha256'),('probe.dobj','object_sha256'),('gdb.log','log_sha256')):
            if pr.get(k) is not None:require(sha(src/f)==pr[k],'old artifact '+str(src/f))
        for f in ('probe.gdb','seed.c'):(d/f).write_bytes((src/f).read_bytes())
        with (d/'gdb.log').open('xb') as log:
            subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
        oldlog=(src/'gdb.log').read_text();newlog=(d/'gdb.log').read_text()
        observed=cases(newlog)
        require('exited normally' in newlog and 'Python Exception' not in newlog and observed==cases(oldlog),'strict results '+family+'/'+profile)
        require(sha(d/'seed.s')==pr['seed_sha256'],'seed identity')
        if 'observed' in pr:
            require([list(map(int,l.split()[1:])) for l in observed if l.startswith('CASE ')]==pr['observed'],'recorded constraints')
        count=len([l for l in observed if l.startswith('CASE ')])
        require(count==pr.get('printer_cases',len(pr.get('observed',[]))) and count>0,'case count')
        if 'printer_sha256' in pr:
            require(sha(d/'printer.s')==pr['printer_sha256'],'printer identity')
            if pr.get('object_sha256'):
                (d/'wrapped.s').write_bytes(b'.text\n'+(d/'printer.s').read_bytes())
                subprocess.run([das,'-c','-o',d/'probe.dobj',d/'wrapped.s'],env=env,check=True)
                require(sha(d/'probe.dobj')==pr['object_sha256'],'object identity')
        print('PASS',family,profile,count,flush=True)
        return dict(family=family,profile=profile,cases=count,old_log_sha256=sha(src/'gdb.log'),
                    log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'),
                    seed_sha256=sha(d/'seed.s'),printer_sha256=pr.get('printer_sha256'),object_sha256=pr.get('object_sha256'))
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:rows=list(ex.map(task,jobs))
    require(sha(cc)==p['cc1_sha256'],'compiler drift')
    result=dict(schema='gcc-pdp6-semantic-reprint-v261',parent_sha256=ANCHOR,
                cc1_sha256=sha(cc),script_sha256=sha(__file__),reports=reports,profiles=rows,
                strict_cases=sum(r['cases'] for r in rows),new_guest_runs=0,source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',len(rows),'profiles',result['strict_cases'],'strict cases')

if __name__=='__main__':main()
