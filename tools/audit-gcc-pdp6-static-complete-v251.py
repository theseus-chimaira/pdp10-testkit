#!/usr/bin/env python3
"""Close the retained static witness rebind for the frozen v248 compiler.

This does not certify the 27 genuinely unwitnessed paths or the later
v252 compiler. Check actual historical and fresh printer/object bytes
and the exact formerly pending path sets.
"""
import argparse
import hashlib
import json
from pathlib import Path
from collections import Counter

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-REBIND-PARTIAL-20261207-V250.json'
ANCHOR='ae3d5ec8b915ef8c61870e9c5ca73b63c3c9afdc5da481c0b104346f5d45f744'
SPECS=(
    ('count','synthetic-printer-machine-context',42,3818,
     'audit-gcc-pdp6-static-replay-v250a.py','static-count-v251'),
    ('logic','synthetic-logic-printer-machine-context',83,16272,
     'audit-gcc-pdp6-static-replay-v251.py','static-logic-r2-v251'),
    ('movement','synthetic-move-arith-printer-machine-context',34,5208,
     'audit-gcc-pdp6-static-replay-v251.py','static-movement-r2-v251'),
)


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
    a=ap.parse_args();w=a.work
    require(sha(PARENT)==ANCHOR,'v250 anchor');p=load(PARENT)
    for n,h in p['manifests'].items():require(sha(M/n)==h,'report '+n)
    for n,h in p['manifest_sha256'].items():require(sha(M/n)==h,'ancestry '+n)
    prefix=Path(p['private_prefix']);lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    build=Path(p['compiler_build'])
    require(sha(lib/'cc1')==sha(build/'cc1')==p['cc1_sha256'],'frozen compiler')
    for n,h in p['generated'].items():require(sha(build/n)==h,'generated '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    require(sha(prefix/'bin/das')==p['tools_sha256']['das'],'assembler')
    q=load(M/'PDP6-GCC-REBIND-AUDIT-20261206-V241.json')
    paths={r['id']:r for r in q['static_paths']}
    require(len(paths)==382,'historical static domain')
    matrices=[];rebound=set();reports={};scripts={}
    for family,status,expected,total,script,folder in SPECS:
        f=w/('static-'+family+'-v251.json');r=load(f)
        sp=ROOT/'tools'/script;require(sha(sp)==r['script_sha256'],'script '+family)
        require(r['parent_sha256']==p['parent_sha256'] and
                r['cc1_sha256']==p['cc1_sha256'] and
                r['family']==family and r['cases']==total,'matrix '+family)
        cp=M/r['source_checkpoint']
        require(sha(cp)==r['source_checkpoint_sha256']==
                p['manifest_sha256'][cp.name],'historical checkpoint '+family)
        sr=M/r['source_report']
        require(sha(sr)==r['source_report_sha256']==
                load(cp)['manifests'][sr.name],'historical report '+family)
        old=load(sr);historical={x['id'] for x in old['paths']}
        require(set(r['path_ids'])==historical,'matrix path domain '+family)
        pending={n for n,x in paths.items() if x['status']==status}
        require(len(pending)==expected and pending<=historical and
                not pending&rebound,'pending paths '+family)
        rebound.update(pending)
        require(len(r['profiles'])==len(old['profiles'])==4,'profile domain')
        for x,y in zip(r['profiles'],old['profiles']):
            d=w/folder/x['profile']
            require(x['profile']==y['profile'] and x['cases']==y['cases'] and
                    sha(d/'printer.s')==x['printer_sha256']==y['printer_sha256'] and
                    sha(d/'probe.dobj')==x['object_sha256']==y['object_sha256'] and
                    sha(d/'seed.s')==x['seed_sha256']==y['seed_sha256'] and
                    sha(d/'printer.gdb')==x['script_sha256']==y['gdb_script_sha256']
                    and sha(d/'gdb.log')==x['log_sha256'],'fresh artifacts '+family)
        matrices.append(dict(r,report_sha256=sha(f),pending_paths_rebound=sorted(pending),
                             retained_samples=old['samples']))
        reports['PDP6-GCC-STATIC-'+family.upper()+'-REPLAY-20261207-V251.json']=sha(f)
        scripts['tools/'+script]=sha(sp)
    require(len(rebound)==159 and p['static_witnesses_rebound']==193 and
            p['static_candidate_witnesses']==352,'witness domain')
    require(sum(x['cases'] for x in matrices)==25298 and
            sum(x['retained_samples'] for x in matrices)==188458,'case domain')
    require(len(p['static_work_queue'])==27,'remaining queue')
    result=dict(p,checkpoint='v251',schema='gcc-pdp6-static-rebind-v251',
                parent_sha256=ANCHOR,private_work=str(w),
                manifest_sha256=dict(p['manifest_sha256'],**{PARENT.name:ANCHOR},
                                     **p['manifests']),
                manifests=reports,scripts_sha256=scripts,script_sha256=sha(__file__),
                static_replay_matrices=matrices,static_replay_cases=25298,
                static_retained_intervals=188458,static_witnesses_rebound=352,
                static_retained_witnesses_pending=0,static_pending_families=[],
                static_context_evidence_rebind_complete=True,
                source_complete=False,deployment_ready=False,new_guest_runs=0)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 25298 printer cases; 159 retained witnesses rebound; 352/352 current for v248')


if __name__=='__main__':main()
