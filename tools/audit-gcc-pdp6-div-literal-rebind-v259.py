#!/usr/bin/env python3
"""Replay the exact two positive v240 DIV literal printer probes on v248."""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-SCALAR-PRECISION-REPAIR-FINAL-20261207-V258.json'
ANCHOR='7c698a25790285daf384b758f88da22253c6e0b57712e107af36f45c847bb9f3'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,message):
    if not ok:
        raise ValueError(message)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args()
    require(sha(PARENT)==ANCHOR,'v253 anchor')
    p=json.loads(PARENT.read_text())
    fn='PDP6-GCC-DIV-LITERAL-FINAL-20261206-V240.json'
    rn='PDP6-GCC-DIV-LITERAL-REGRESSION-20261206-V240.json'
    for n in (fn,rn):
        require(sha(M/n)==p['manifest_sha256'][n],'historical '+n)
    f=json.loads((M/fn).read_text());r=json.loads((M/rn).read_text())
    require(sha(M/rn)==f['manifests'][rn],'DIV lineage')
    prefix=Path(p['private_prefix'])
    cc=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';das=prefix/'bin/das'
    require(sha(cc)==p['cc1_sha256'] and sha(das)==p['tools_sha256']['das'],
            'tool identity')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),
             TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH'):
        env.pop(n,None)
    a.work.mkdir();rows=[]
    for pr in r['profiles']:
        if pr['tag']!='new':continue
        n='new-'+pr['arch'];src=Path(f['private_work'])/'regression-v240'/n
        d=a.work/n;d.mkdir()
        require(sha(src/'probe.gdb')==pr['script_sha256'] and
                sha(src/'printer.s')==pr['printer_sha256'] and
                sha(src/'probe.dobj')==pr['object_sha256'],'old probe')
        for s in ('probe.gdb','seed.c'):
            shutil.copyfile(src/s,d/s)
        cases=ast.literal_eval(next(l[6:] for l in
            (d/'probe.gdb').read_text().splitlines() if l.startswith('cases=')))
        require(len(cases)==18 and all((c['code'],c['alt'])==(184,2)
                for c in cases),'DIV domain')
        with (d/'gdb.log').open('xb') as log:
            subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],
                           cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,
                           check=True,timeout=120)
        log=(d/'gdb.log').read_text()
        require('exited normally' in log and
                re.findall(r'^PRINT_DONE (\d+)$',log,re.M)==['18'] and
                [l for l in log.splitlines() if l.startswith('PRINT ')]==
                ['PRINT %d 184 2'%i for i in range(18)],'printer completion')
        require(sha(d/'seed.s')==pr['seed_sha256'] and
                sha(d/'printer.s')==pr['printer_sha256'],'printer identity')
        (d/'wrapped.s').write_bytes(b'.text\n'+(d/'printer.s').read_bytes())
        subprocess.run([das,'-c','-o',d/'probe.dobj',d/'wrapped.s'],
                       check=True,env=env,timeout=60)
        require(sha(d/'probe.dobj')==pr['object_sha256'],'object identity')
        rows.append(dict(profile=n,cases=18,script_sha256=pr['script_sha256'],
                         printer_sha256=pr['printer_sha256'],
                         object_sha256=pr['object_sha256'],
                         seed_sha256=pr['seed_sha256'],log_sha256=sha(d/'gdb.log')))
    require(len(rows)==2 and sha(cc)==p['cc1_sha256'],'final identity')
    result=dict(schema='gcc-pdp6-div-literal-rebind-v259',
                parent_sha256=ANCHOR,cc1_sha256=sha(cc),
                script_sha256=sha(__file__),profiles=rows,cases=36,
                retained_samples=r['samples'],retained_positive_checks=r['positive_checks'],
                historical_report_sha256=sha(M/rn),
                source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as out:
        json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 36 DIV literal printer cases; both objects identical')


if __name__=='__main__':main()
