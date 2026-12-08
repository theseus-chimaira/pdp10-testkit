#!/usr/bin/env python3
"""Replay the exact four repaired carry profiles on v252."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-SCALAR-PRECISION-REPAIR-FINAL-20261207-V258.json'
ANCHOR='7c698a25790285daf384b758f88da22253c6e0b57712e107af36f45c847bb9f3'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir()
    require(sha(PARENT)==ANCHOR,'parent')
    p=load(PARENT)
    oldname='PDP6-GCC-CARRY-REPAIR-FINAL-20261207-V248.json'
    require(sha(M/oldname)==p['manifest_sha256'][oldname],'carry anchor')
    old=load(M/oldname);n='PDP6-GCC-CARRY-OVERLAP-20261207-V248.json'
    require(sha(M/n)==old['manifests'][n],'carry report')
    report=load(M/n)
    prefix=Path(p['private_prefix']);cc=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';das=prefix/'bin/das'
    require(sha(cc)==p['cc1_sha256'] and sha(das)==p['tools_sha256']['das'],'tools')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),
             TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH'):env.pop(n,None)
    rows=[]
    for r in report['profiles']:
        name=r['profile']
        if not name.startswith('new-'):continue
        src=Path(old['private_work'])/'run-v248'/name
        d=w/name;d.mkdir()
        for f,k in (('probe.gdb','script_sha256'),('printer.s','printer_sha256'),('probe.dobj','object_sha256'),('seed.s','seed_sha256')):
            require(sha(src/f)==r[k],'old artifact '+name+' '+f)
        for f in ('probe.gdb','seed.c'):shutil.copyfile(src/f,d/f)
        with (d/'gdb.log').open('xb') as log:
            subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],
                           cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,
                           check=True,timeout=120)
        log=(d/'gdb.log').read_text()
        observed=[list(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
        require('DONE 25\n' in log and 'exited normally' in log and observed==r['observed'],
                'strict constraint identity '+name)
        require(sha(d/'seed.s')==r['seed_sha256'] and sha(d/'printer.s')==r['printer_sha256'],
                'printer identity '+name)
        (d/'wrapped.s').write_bytes(b'.text\n'+(d/'printer.s').read_bytes())
        subprocess.run([das,'-c','-o',d/'probe.dobj',d/'wrapped.s'],env=env,check=True)
        require(sha(d/'probe.dobj')==r['object_sha256'],'object identity '+name)
        rows.append(dict(r,log_sha256=sha(d/'gdb.log')))
    require(len(rows)==4 and sha(cc)==p['cc1_sha256'],'profile domain')
    result=dict(schema='gcc-pdp6-carry-rebind-v259',parent_sha256=ANCHOR,
                cc1_sha256=sha(cc),script_sha256=sha(__file__),profiles=rows,
                strict_cases=100,unsafe_rejected=sum(not x[2] for r in rows for x in r['observed']),
                source_complete=False,deployment_ready=False)
    require(result['unsafe_rejected']==24,'unsafe domain')
    with a.output.open('x',encoding='ascii') as f:
        json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 100 carry checks; 24 unsafe rejected; four exact objects')


if __name__=='__main__':main()
