#!/usr/bin/env python3
"""Replay v301-v303 repair regressions against the v322 candidate."""
import argparse
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ROOT=Path(__file__).resolve().parents[1]
CC='de3b1fa515fba2cb970c81f70f114146caff54d8be6756fab378f320f58d7403'
SUITES=('repair-v301','repair-context-v302','scalar-range-repair-v303')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--suite',choices=SUITES)
    a=p.parse_args()
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    if sha(cc)!=CC:raise ValueError('compiler')
    if a.suite:
        f=ROOT/'tools'/('test-gcc-pdp6-'+a.suite+'.py')
        m=runpy.run_path(str(f))['main'];m.__globals__['CC_HASH']=CC
        sys.argv=[str(f),'--prefix',str(a.prefix),'--work',str(a.work),'--output',str(a.output)]
        if a.suite=='repair-v301':sys.argv+=['--jobs','4']
        m()
        return
    a.work.mkdir()
    def task(n):
        d=a.work/n;out=a.work/(n+'.json');log=a.work/(n+'.log')
        with log.open('xb') as f:
            p=subprocess.run([sys.executable,__file__,'--suite',n,'--prefix',str(a.prefix),'--work',str(d),'--output',str(out)],stdout=f,stderr=subprocess.STDOUT,timeout=900)
        r=dict(suite=n,returncode=p.returncode,log_sha256=sha(log),status='FAIL')
        if out.exists():
            t=json.load(out.open());r.update(report_sha256=sha(out),counts=t.get('counts'),status='PASS' if p.returncode==0 else 'FAIL')
        print(r,flush=True)
        return r
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(task,SUITES))
    a.output.write_text(json.dumps(dict(cc1_sha256=sha(cc),runner_sha256=sha(__file__),rows=rows,all_pass=all(x['status']=='PASS' for x in rows)),indent=2,sort_keys=True)+'\n')
    if not all(x['status']=='PASS' for x in rows):raise SystemExit(1)


if __name__=='__main__':main()
