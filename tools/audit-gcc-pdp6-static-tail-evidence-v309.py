#!/usr/bin/env python3
"""Bind retained historical guest artifacts to the exact static tail replay.

Do not count historical emulator runs as fresh executions.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-tail-v309.py'))
sha,load,require=(V[k] for k in ('sha','load','require'))
ANCHOR='79de75c6b1afd9f58036538c44ef5a5e335dd2847de9805ac499d7c0763ffde4'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('replay-report','replay-work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args()
    require(sha(a.replay_report)==ANCHOR,'replay report')
    r=load(a.replay_report)
    require(r['exact_objects']==14 and not r['missing'],'replay extent')
    require(sha(ROOT/'tools/audit-gcc-pdp6-static-tail-v309.py')==r['script_sha256'],'replay script')
    for p in r['profiles']:
        require(p['status']=='PASS','profile')
        d=a.replay_work/p['family']/p['profile']
        for n,k in (('probe.gdb','script_sha256'),('printer.s','printer_sha256'),
                    ('probe.dobj','object_sha256'),('seed.s','seed_sha256'),('gdb.log','log_sha256')):
            require(sha(d/n)==p[k],'replayed artifact '+str(d/n))
    C=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-compat-v169.py'))
    rows=[];totals=Counter()
    for family,(name,folder) in V['SPECS'].items():
        require(sha(M/name)==r['historical_reports'][family],'historical manifest')
        for g in load(M/name)['guests']:
            if family=='carry' and not g['profile'].startswith('new-'):continue
            if family=='div' and g['tag']!='new':continue
            cell='new-'+g['arch']+'-all' if family=='div' else g['cell']
            d=Path.home()/'tmp'/folder/cell
            for n,k in (('oracle.s','source_sha256'),('guest.dxr','image_sha256'),
                        ('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):
                require(sha(d/n)==g[k],'retained artifact '+str(d/n))
            require([sha(d/('%d.dobj'%i)) for i in range(len(g['objects']))]==g['objects'],'retained objects '+cell)
            require(not g.get('selected', []),'unexpected archive dependency')
            objs=[d/('%d.dobj'%i) for i in range(len(g['objects']))]
            _,link=C['replay'](objs,{},d,(),False)
            require(link['image_sha256']==g['image_sha256'] and
                    link['map_sha256']==g['map_sha256'],'independent guest replay')
            want=g['expected']
            require(want in ([0,0],[1,1]),'expected outcome')
            totals['groups']+=1
            totals[family+'_groups']+=1
            totals['model_runs']+=2
            if want==[0,0]:totals['positive_checks']+=2*g.get('checks',g.get('cases',0))
            else:totals['intentional_negative_runs']+=2
            rows.append(dict(family=family,cell=cell,expected=want,
                             checks=g.get('checks',g.get('cases',0)),
                             artifacts={k:g[k] for k in ('source_sha256','image_sha256','map_sha256',
                                                         'aap_log_sha256','simh_log_sha256','objects')}))
    out=dict(schema='gcc-pdp6-static-tail-evidence-v309',replay_report_sha256=ANCHOR,
             cc1_sha256=r['cc1_sha256'],script_sha256=sha(__file__),
             totals=dict(totals),rows=rows,new_guest_runs=0,source_complete=False,
             deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS retained',dict(totals))


if __name__=='__main__':main()
