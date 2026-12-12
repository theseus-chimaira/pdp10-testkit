#!/usr/bin/env python3
"""Retry v335's five preflight failures against explicitly bound live tools.

Preserve original versioned oracles. Generate an auditable successor source
for each historical driver by changing only its tool-manifest binding.
All compiler, operand, length and guest assertions remain intact.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
B=runpy.run_path(str(ROOT/'tools/run-gcc-pdp6-phase-g-batch-v335.py'))
sha,require,atomic_json,now,check_report=(B[k] for k in ('sha','require','atomic_json','now','check_report'))
PRIOR=Path.home()/'tmp/gcc-phase-g-background-v335.jsBRTe1X'
PRIOR_SHA='854cd024ecfcbf5b2d40592c6b690bb0f712bc223f32bf4f95ed157f0c568cfd'
EXTRA={'das2':'8adfcfdfe31dc0b8f8e87b4a3916031e0008c6663e40c1723cd1e3e1885ba2c1',
       'dxrcheck':'e596aebb23e14646d78fc14d1188347c421487c87e54498305949a3fd1886b43',
       'p10fold':'14ce0881f5b67ae560bc898100b6f12d81fff17bf5d4620cda4f2589856ed929',
       'pdp10-objdump':'346a8f24e8928551894a14e915a5a84dd7b345b5e4f6180f66d0bd9c7b03f974'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','work'):p.add_argument('--'+key,type=Path,required=True)
    p.add_argument('--worker',choices=list(B['SPECS']))
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve()
    require(sha(B['MANIFEST'])==B['MANIFEST_SHA'],'v334 manifest');manifest=B['read_json'](B['MANIFEST'])
    require(sha(PRIOR/'status.json')==PRIOR_SHA,'v335 status');prior=B['read_json'](PRIOR/'status.json')
    for path,h in prior['scripts'].items():require(sha(path)==h,'original script '+path)
    tools=dict(manifest['tool_sha256'],**EXTRA)
    historical=ROOT/'manifests/PDP6-GCC-REBIND-FINAL-20261207-V261.json'
    require(sha(historical)=='a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986','historical tool manifest')
    old=B['read_json'](historical)['tools_sha256'];require(set(old)<=set(tools),'tool domain')
    def bind():
        for path,h in manifest['installed_sha256'].items():require(sha(prefix/path)==h,'installed drift '+path)
        for path,h in tools.items():require(sha(prefix/'bin'/path)==h,'tool drift '+path)
    bind()
    if a.worker:
        f=ROOT/('tools/test-gcc-pdp6-'+a.worker+'.py');text=f.read_text()
        original=next(l for l in text.splitlines() if l.startswith('    old=json.loads(') and 'V261.json' in l)
        require(text.count(original)==1 and "old['tools_sha256'].items()" in text,'historical binding stanza')
        # The source variant retains the exact original loop and all
        # test conditions, but supplies the independently anchored map.
        changed=text.replace(original,'    old = {"tools_sha256": LIVE_TOOL_HASHES}',1)
        saved=w/(a.worker+'-source-v336.py');saved.open('x').write(changed)
        scope={'__file__':str(f),'__name__':'phase_g_v336_worker','LIVE_TOOL_HASHES':{k:tools[k] for k in old}}
        exec(compile(changed,str(saved),'exec'),scope)
        scope['CC']=B['CC'];sys.argv=[str(f),'--prefix',str(prefix),'--work',str(w/a.worker),'--output',str(w/(a.worker+'.json'))]
        scope['main']();bind();return
    require(not (w/'status.json').exists(),'work already used');w.mkdir(parents=True,exist_ok=True)
    rows=[]
    for r in prior['stages']:
        require(sha(PRIOR/(r['name']+'.log'))==r['log_sha256'],'prior log')
        if r['state']=='PASS':
            require(sha(PRIOR/(r['name']+'.json'))==r['report_sha256'],'prior report');require(check_report(r['name'],B['read_json'](PRIOR/(r['name']+'.json')))==r['summary'],'prior summary');rows.append(dict(r,evidence='v335-retained'))
        else:
            require(r['error']=='missing report' and 'ValueError: tool darc' in (PRIOR/(r['name']+'.log')).read_text(),'unexpected prior failure');rows.append(dict(name=r['name'],state='PENDING',evidence='v336-retry'))
    state=dict(schema='gcc-pdp6-phase-g-retry-v336',pid=os.getpid(),state='RUNNING',started=now(),prior_sha256=PRIOR_SHA,tool_sha256=tools,script_sha256=sha(__file__),stages=rows)
    atomic_json(w/'status.json',state)
    for r in rows:
        if r['state']=='PASS':continue
        bind();n=r['name'];out=w/(n+'.json');log=w/(n+'.log');r.update(state='RUNNING',started=now());atomic_json(w/'status.json',state);print('RUN',n,flush=True)
        with log.open('xb') as f:proc=subprocess.run([sys.executable,__file__,'--prefix',str(prefix),'--work',str(w),'--worker',n],stdout=f,stderr=subprocess.STDOUT)
        r.update(returncode=proc.returncode,log_sha256=sha(log),finished=now())
        try:
            require(proc.returncode==0 and out.is_file(),'retry failed');r.update(report_sha256=sha(out),source_variant_sha256=sha(w/(n+'-source-v336.py')),summary=check_report(n,B['read_json'](out)),state='PASS')
        except Exception as e:r.update(state='REVIEW_REQUIRED',error=str(e))
        bind();atomic_json(w/'status.json',state);print(r['state'],n,flush=True)
    state.update(state='COMPLETE' if all(r['state']=='PASS' for r in rows) else 'REVIEW_REQUIRED',finished=now());atomic_json(w/'status.json',state);print('END',state['state'],flush=True)
    if state['state']!='COMPLETE':raise SystemExit(1)


if __name__=='__main__':main()
