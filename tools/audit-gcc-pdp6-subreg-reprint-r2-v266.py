#!/usr/bin/env python3
"""Reprint only the two affected strict SUBREG matrices.

The retained guest outcomes are reusable if actual printer output,
recognizer alternatives, seed and all associated inputs match.
No guest execution takes place here.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy
import subprocess
ROOT=Path(__file__).resolve().parents[1]
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-subreg-repair-v265.py'))
sha,load,require=T['sha'],T['load'],T['require']
CC='c384fda5d8c4d3bd91a8180c624727877b98f5bb4618ac26949188e1f55ead7d'
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','prior-v265','prior-v266','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/T['LIB'];require(sha(cc)==CC,'frozen compiler')
    parent=ROOT/'manifests/PDP6-GCC-SUBREG-REPAIR-BOUNDED-20261207-V265.json'
    require(sha(parent)=='f91379c52d65386c3d48b044afdbc7a92f7118e18af70d6fdb7240983c673c15','parent')
    prior265=load(parent)
    old=load(a.prior_v265/'strict-v265.json');new=load(a.prior_v266/'other-repair-v266.json')
    require(sha(a.prior_v265/'strict-v265.json')==prior265['report_sha256']['strict-v265.json'],'prior strict')
    tasks=[];families={}
    for tag,base,r,tool in (
            ('si',a.prior_v265/'strict-v265',old,'test-gcc-pdp6-subreg-repair-v265.py'),
            ('hi-di',a.prior_v266/'other-repair-v266',new,'test-gcc-pdp6-subreg-other-repair-v266.py')):
        require(not r['errors'] and all(g['status']=='pass' for g in r['guests']),'retained guest')
        S=runpy.run_path(str(ROOT/'tools'/tool))
        require(r['script_sha256']==sha(ROOT/'tools'/tool) and r['rows']==S['cases'](),'matrix source')
        families[tag]=dict(report_sha256=sha(base.with_suffix('.json')),guest_runs=2*len(r['guests']))
        for q in r['profiles']:tasks.append((tag,base,q,S,S['cases']()))
    def task(t):
        tag,base,r,S,rows=t;name=r['profile'];arch,bits=name.split('-')
        d=a.work/(tag+'-'+name);d.mkdir();src=base/name
        require(sha(src/'probe.gdb')==r['script_sha256'] and sha(src/'gdb.log')==r['log_sha256'],'prior printer')
        require((src/'probe.gdb').read_text()==S['script'](arch,int(bits),rows),'script identity')
        for f in ('seed.c','probe.gdb'):(d/f).write_bytes((src/f).read_bytes())
        subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%sbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True)
        with (d/'gdb.log').open('xb') as f:subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
        log=(d/'gdb.log').read_text()
        require('DONE %d'%len(rows) in log and 'exited normally' in log,'printer completion')
        require(sha(d/'seed.s')==sha(d/'plain.s')==sha(src/'seed.s'),'seed identity')
        got=[list(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
        simp=[l.split()[1:] for l in log.splitlines() if l.startswith('SIMPLIFY ')]
        require(got==r['recognized'] and simp==r['simplify'] and not any(l.startswith('REJECT ') for l in log.splitlines()),'recognizer identity')
        seq={}
        for i,h in r['sequences'].items():
            f='seq-%03d.s'%int(i);require(sha(src/f)==h==sha(d/f),'sequence '+i);seq[i]=h
        print(tag,name,len(seq),flush=True)
        return dict(family=tag,profile=name,checks=len(seq),sequences=seq,script_sha256=sha(d/'probe.gdb'),log_sha256=sha(d/'gdb.log'),seed_sha256=sha(d/'seed.s'))
    def collect(t):
        try:return task(t),None
        except Exception as e:return None,dict(family=t[0],profile=t[2]['profile'],error=str(e))
    with ThreadPoolExecutor(max_workers=2) as ex:done=list(ex.map(collect,tasks))
    rows=[r for r,e in done if r];errors=[e for r,e in done if e]
    p=dict(schema='gcc-pdp6-subreg-reprint-r2-v266',parent_sha256=sha(parent),cc1_sha256=CC,script_sha256=sha(__file__),families=families,rows=rows,errors=errors,strict_cases=sum(r['checks'] for r in rows),source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(p,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',len(rows),'of',len(tasks),'profiles;',len(errors),'errors;',p['strict_cases'],'cases')
    if errors:raise SystemExit(1)
if __name__=='__main__':main()
