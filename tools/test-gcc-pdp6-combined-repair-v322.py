#!/usr/bin/env python3
"""Replay the bounded repair matrices with an explicit compiler identity.

The historical sources and their failure reports remain immutable. The
runner changes only their frozen compiler identity and output directory.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
SUITES=('addition-v313','halfword-stores-v314','bitfield-v316',
        'wide-arith-v318','memory-roots-v319','control-roots-v320')
CC='de3b1fa515fba2cb970c81f70f114146caff54d8be6756fab378f320f58d7403'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--suite',choices=SUITES+('copy-eight-natural-v319',))
    a=p.parse_args()
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    if sha(cc)!=CC:raise ValueError('compiler identity')
    if a.suite:
        f=ROOT/'tools'/('test-gcc-pdp6-'+a.suite+'.py')
        v=runpy.run_path(str(f))
        m=v['main'];g=m.__globals__
        if a.suite=='copy-eight-natural-v319':
            g['V']['CC']=CC
            # The historical natural test deliberately ends by requiring
            # the old failure population. Preserve its execution report,
            # then judge the new result independently in the parent.
        else:g['CC']=CC
        sys.argv=[str(f),'--prefix',str(a.prefix),'--work',str(a.work),'--output',str(a.output)]
        m()
        return
    a.work.mkdir()
    def task(n):
        d=a.work/n;out=a.work/(n+'.json');log=a.work/(n+'.log')
        with log.open('xb') as f:
            p=subprocess.run([sys.executable,__file__,'--suite',n,'--prefix',str(a.prefix),'--work',str(d),'--output',str(out)],stdout=f,stderr=subprocess.STDOUT,timeout=900)
        r={'suite':n,'returncode':p.returncode,'log_sha256':sha(log)}
        if out.exists():
            t=json.loads(out.read_text())
            r.update(report_sha256=sha(out),counts=t.get('counts'),profiles=[(x['profile'],x['status'],x.get('error')) for x in t.get('profiles',[])],
                     failures=[(x['cell'],x.get('error')) for x in t.get('guests',[]) if x['status']!='PASS'],
                     natural=[(x['bits'],x['opt'],x['status']) for x in t.get('results',[])],
                     length_deltas=t.get('default_length_deltas',t.get('conservative_length_cases')),
                     printer_cases=t.get('printer_cases'))
            r['pass']=all(x[1]=='PASS' for x in r['profiles']) and not r['failures'] and (all(x[2]=='PASS' for x in r['natural']) if n.startswith('copy-eight') else bool(r['profiles']) and p.returncode==0 and r['length_deltas']==0)
        else:r['pass']=False
        print(n,r,flush=True)
        return r
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(task,SUITES+('copy-eight-natural-v319',)))
    a.output.write_text(json.dumps(dict(cc1_sha256=sha(cc),runner_sha256=sha(__file__),rows=rows,all_pass=all(x['pass'] for x in rows)),indent=2,sort_keys=True)+'\n')
    if not all(x['pass'] for x in rows):raise SystemExit(1)


if __name__=='__main__':main()
