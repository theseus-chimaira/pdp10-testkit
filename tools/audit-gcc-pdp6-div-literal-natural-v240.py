#!/usr/bin/env python3
"""Recompile or audit the retained 924 natural cells after the DIV repair."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for name in ('prefix','old-work','work','output','regression'):ap.add_argument('--'+name,type=Path,required=True)
    ap.add_argument('--audit',action='store_true');ap.add_argument('--jobs',type=int,default=8);a=ap.parse_args()
    r=json.loads(a.regression.read_text());parent=M/'PDP6-GCC-MOVE-ARITH-FINAL-20261206-V239.json';require(sha(parent)==r['parent_sha256'],'parent');ref=M/'PDP6-GCC-INDEX-NATURAL-REPLAY-20261206-V236.json';v236=json.loads((M/'PDP6-GCC-INDEX-REPAIR-FINAL-20261206-V236.json').read_text());require(sha(ref)==v236['manifests'][ref.name],'natural baseline');p=json.loads(ref.read_text());cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';require(sha(cc)==r['cc1_sha256'],'compiler')
    if not a.audit:a.work.mkdir()
    def cell(row):
        n=row['cell'];src=a.old_work/n;out=a.work/n
        require(sha(src/'oracle.c')==row['source_sha256'] and sha(src/'oracle.s')==row['assembly_sha256'] and sha(src/'command.json')==row['command_sha256'],'old artifacts '+n);cmd=json.loads((src/'command.json').read_text());require(sha(Path(cmd[0]))==r['old_cc1_sha256'],'old compiler');cmd[0]=str(cc)
        if not a.audit:
            out.mkdir();(out/'oracle.c').write_bytes((src/'oracle.c').read_bytes());(out/'command.json').write_text(json.dumps(cmd)+'\n')
            with (out/'compile.log').open('wb') as f:subprocess.run(cmd,cwd=out,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=90)
        require(json.loads((out/'command.json').read_text())==cmd and sha(out/'oracle.c')==row['source_sha256'],'new inputs '+n);h=sha(out/'oracle.s');require(h==row['assembly_sha256'],'changed assembly '+n)
        return dict(cell=n,source_sha256=row['source_sha256'],old_assembly_sha256=row['assembly_sha256'],assembly_sha256=h,command_sha256=sha(out/'command.json'),identical=True)
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:rows=list(pool.map(cell,p['rows']))
    require(len(rows)==924 and len({r['cell'] for r in rows})==924,'natural domain');require(sha(cc)==r['cc1_sha256'],'compiler drift')
    report=dict(schema='gcc-pdp6-div-literal-natural-v240',cc1_sha256=sha(cc),previous_report_sha256=sha(ref),identical=924,rows=rows)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 924 exact natural assembly outputs',flush=True)


if __name__=='__main__':main()
