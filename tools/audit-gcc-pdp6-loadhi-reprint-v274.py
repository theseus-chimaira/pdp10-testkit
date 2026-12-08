#!/usr/bin/env python3
"""Bind retained loadhi execution and request witnesses to current output.

Only the original strict printer inputs are replayed.  No simulator
is restarted. The historical stack matrix includes invalid SP+0 cases;
only the valid displacement rows contribute execution evidence.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy
import subprocess
ROOT=Path(__file__).resolve().parents[1]
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-length-v274.py'))
sha,load,require=T['sha'],T['load'],T['require']
CC='dfe7116b37860c394727d50fe5361406ae7dd358f953c8858519ddf8dc52daae'
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','prior','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/T['LIB'];require(sha(cc)==CC,'compiler')
    m=ROOT/'manifests'
    f263=m/'PDP6-GCC-LOADHI-BOUNDED-REVIEW-20261207-V263.json'
    f264=m/'PDP6-GCC-LOADHI-SUBREG-REVIEW-20261207-V264.json'
    require(sha(f263)=='8de5314f9be060ad7d1711dd98cc21ae1b040237b897ad15eb313e13df93759a','v263')
    require(sha(f264)=='51975eadc95774b120f5b8a8870303f2e272390b330223bdfd4d7168944b08d5','v264')
    p263,p264=load(f263),load(f264)
    tasks=[];families={}
    for tag,tool,p in (
            ('context-r2-v263','test-gcc-pdp6-loadhi-context-r2-v263.py',p263),
            ('stack-v263','test-gcc-pdp6-loadhi-stack-v263.py',p263),
            ('stack-r2-v263','test-gcc-pdp6-loadhi-stack-r2-v263.py',p263),
            ('constant-v264','test-gcc-pdp6-loadhi-constant-v264.py',p264)):
        base=a.prior/tag;f=base.with_suffix('.json')
        require(sha(f)==p['report_sha256'][f.name],'retained report')
        r=load(f);S=runpy.run_path(str(ROOT/'tools'/tool));rows=S['cases']()
        require(r['rows']==rows and r['script_sha256']==sha(ROOT/'tools'/tool),'retained rows')
        families[tag]=dict(report_sha256=sha(f),strict_profiles=len(r['profiles']))
        for q in r['profiles']:tasks.append((tag,base,q,S,rows))
    def task(t):
        tag,base,q,S,rows=t;name=q['profile'];arch,bits=name.split('-')
        d=a.work/(tag+'-'+name);d.mkdir();src=base/name
        require(sha(src/'probe.gdb')==q['script_sha256'] and sha(src/'gdb.log')==q['log_sha256'],'prior printer')
        require((src/'probe.gdb').read_text()==S['script'](arch,int(bits),rows),'script identity')
        for f in ('seed.c','probe.gdb'):(d/f).write_bytes((src/f).read_bytes())
        subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%sbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True)
        with (d/'gdb.log').open('xb') as f:subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
        log=(d/'gdb.log').read_text()
        require('DONE %d'%len(rows) in log and 'exited normally' in log,'printer completion')
        require(sha(d/'seed.s')==sha(d/'plain.s')==sha(src/'seed.s'),'seed identity')
        decision=lambda text:[l for l in text.splitlines() if l.startswith(('CASE ','REJECT '))]
        require(decision(log)==decision((src/'gdb.log').read_text()),'recognizer identity')
        seq={}
        for i,h in q['sequences'].items():
            f='seq-%03d.s'%int(i);require(sha(src/f)==h==sha(d/f),'sequence '+i);seq[i]=h
        print(tag,name,len(seq),flush=True)
        return dict(family=tag,profile=name,checks=len(seq),sequences=seq,script_sha256=sha(d/'probe.gdb'),log_sha256=sha(d/'gdb.log'),seed_sha256=sha(d/'seed.s'))
    def collect(t):
        try:return task(t),None
        except Exception as e:return None,dict(family=t[0],profile=t[2]['profile'],error=str(e))
    with ThreadPoolExecutor(max_workers=4) as ex:done=list(ex.map(collect,tasks))
    rows=[r for r,e in done if r];errors=[e for r,e in done if e]
    p=dict(schema='gcc-pdp6-loadhi-reprint-v274',cc1_sha256=CC,script_sha256=sha(__file__),families=families,rows=rows,errors=errors,
           strict_cases=sum(r['checks'] for r in rows),parent_v263_sha256=sha(f263),parent_v264_sha256=sha(f264),
           retained_guest_runs=p263['valid_guest_runs']+p264['constant_guest_runs'],
           source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(p,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',len(rows),'profiles;',len(errors),'errors;',p['strict_cases'],'cases',flush=True)
    if errors:raise SystemExit(1)
if __name__=='__main__':main()
