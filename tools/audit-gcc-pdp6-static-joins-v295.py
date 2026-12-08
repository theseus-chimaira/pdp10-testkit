#!/usr/bin/env python3
"""Bind current static paths to observed printer and natural annotation records.

Do not infer a semantic or cost proof from a source or marker match.
Only uniquely resolved natural instruction names are counted.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-strict-rebind-v295.py'))
sha,load,require=(V[k] for k in ('sha','load','require'))
ANCHOR='15c9362e3815c9039b8eaffb27bbc5d532ea60f04bfb3612e85588b9debd8bec'
INITIAL='c26d378baded5f61747c52d16104b97cd9b1fa327f00498f8a32353daf634137'
RETRY='753169727e8749c7f70aef425f911c61f4cd8d8694e63360ddbfa3dd00c1a3db'
SUBREG=('b73f4cb710d08173f2459614244c899746c7592b18ae3269956cbbac374a756f',
        '7cdf2cbb44efcc0fce0716cf7f1fed5ce5fa81a59dea690661ef3d24edb02958')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('work','inventory','scan-work','scan-report','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work
    require(sha(w/'source-v295.json')==ANCHOR and sha(w/'strict-v295.json')==INITIAL and
            sha(w/'strict-r2-v295.json')==RETRY,'report identities')
    s=load(w/'source-v295.json');first=load(w/'strict-v295.json');retry=load(w/'strict-r2-v295.json')
    require(sha(w/'initial-replay-v295.py')=='3c18b8ad78811b66ffde09bf1875bee32088a56f652765fe7660c3a5cff2b4ca','initial executed script')
    require(sha(w/'retry-replay-v295.py')==retry['script_sha256']==first['script_sha256'],'recorded retry script')
    # The initial process had already loaded its script when the file
    # was edited. Its exit-time hash is the retry file, not its loaded
    # code. Retain both reports and explicitly bind the archived variant.
    require(sha(a.inventory)==s['inventory_sha256']==V['NEW_MD'],'inventory')
    inv=load(a.inventory);cc=s['cc1_sha256']
    require(first['cc1_sha256']==retry['cc1_sha256']==inv['cc1_sha256']==cc,'compiler')
    require(first['counts']=={'PASS_EXACT':58,'FAIL':6} and retry['counts']=={'PASS_EXACT':8},'replay counts')
    merged={(r['family'],r['profile']):(r,w/'strict-v295') for r in first['rows']}
    for r in retry['rows']:
        key=r['family'],r['profile']
        require(key in merged,'retry scope')
        merged[key]=(r,w/'strict-r2-v295')
    require(len(merged)==64 and all(r['status']=='PASS_EXACT' for r,_ in merged.values()),'complete replay')
    seen=defaultdict(Counter)
    for (f,p),(r,d) in merged.items():
        d=d/f/p
        require(load(d/'result.json')==r,'result file')
        require(sha(d/'gdb.log')==r['log_sha256'] and sha(d/'printer.s')==r['printer_sha256'],'printer artifacts')
        require(r['markers_identical'] and r['seed_identical'] and r['printer_identical'],'identity')
        if r['object_identical'] is not None:
            require(r['object_identical'] and sha(d/'probe.dobj')==r['object_sha256']==r['old_object_sha256'],'object')
        for l in (d/'gdb.log').read_text().splitlines():
            if not l.startswith(('CASE ','PRINT ')):continue
            t=l.split()
            if f=='semantic-xor':
                if int(t[4])!=1:continue
                k=int(t[3]),0
            elif f=='semantic-constraints':
                if int(t[3])!=1 or int(t[2])<0 or int(t[4])<0:continue
                k=int(t[2]),int(t[4])
            else:k=int(t[2]),int(t[3])
            seen[k][f+':'+p]+=1
    sub=defaultdict(Counter);cases=0;guests=0;checks=0;negative=0
    for name,h in zip(('subreg-v265-current','subreg-v266-current'),SUBREG):
        require(sha(w/(name+'.json'))==h,'focused report')
        r=load(w/(name+'.json'))
        require(r['cc1_sha256']==cc and not r['errors'] and r['completed_guests']==r['planned_guests'],'focused completion')
        for p in r['profiles']:
            d=w/name/p['profile']
            require(sha(d/'gdb.log')==p['log_sha256'] and len(p['recognized'])==p['accepted'],'focused profile')
            for i,c,alt in p['recognized']:
                require(sha(d/('seq-%03d.s'%i))==p['sequences'][str(i)],'focused sequence')
                sub[c,alt][name+':'+p['profile']]+=1
                cases+=1
        for g in r['guests']:
            require(g['status']=='pass','focused guest')
            d=w/name/g['cell']
            for f,k in (('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):
                require(sha(d/f)==g[k],'guest artifact '+f)
            guests+=1
            if g['negative']:negative+=1
            else:checks+=g['checks']
    require((cases,guests,checks,negative)==(1504,138,5264,4),'focused extent')
    m=M/'PDP6-GCC-NATURAL-GUEST-REBIND-20261207-V288.json'
    require(sha(m)=='2d05e01950dfd183f5dece8cb7818a3982529919353f156981dd3fe91fde5006','natural manifest')
    require(sha(a.scan_report)==load(m)['reports']['scan-r2-v288.json'],'natural scan')
    scan=load(a.scan_report)
    parser=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-annotation-delta-v289.py'))
    names=defaultdict(list)
    for d in inv['definitions']:
        for g in d.get('generated',[]):
            if g['role']=='insn':names[g['name']].append((d,g))
    natural=defaultdict(Counter);unresolved=Counter();total=0
    for r in scan['rows']:
        p=a.scan_work/r['cell']/'annotated.s'
        require(sha(p)==r['annotation_sha256'],'annotation file')
        rows,_=parser['parse'](p.read_text())
        require(len(rows)==r['annotation_count'],'annotation count')
        for row in rows:
            name,alt=row[1:3]
            matches=[(d,g) for d,g in names.get(name,[]) if
                (not alt and g['alternatives']<=1) or
                (alt and g['alternatives']>1 and 1<=int(alt)<=g['alternatives'])]
            if len(matches)==1:
                d,g=matches[0]
                natural[g['code'],int(alt)-1 if alt else 0][r['cell']]+=1
            else:unresolved[name,alt]+=1
            total+=1
    require(len(scan['rows'])==924 and total==723985,'natural domain')
    paths=[]
    for r in s['static_paths']:
        k=r['code'],r['alternative'] if r['alternative'] is not None else 0
        paths.append(dict(r,strict_observations=dict(seen[k]),focused_observations=dict(sub[k]),
                          natural_observations=dict(natural[k]),
                          current_observation=bool(seen[k] or sub[k] or natural[k])))
    require(len(paths)==450 and all(r['focused_observations'] for r in paths if r['state']=='new'),'new static paths')
    pending=[r for r in paths if not r['current_observation'] and r['historical_disposition'] not in ('split-only','zero-output')]
    dispositions=[r['id'] for r in paths if r['historical_disposition'] in ('split-only','zero-output')]
    result=dict(schema='gcc-pdp6-static-joins-v295',cc1_sha256=cc,script_sha256=sha(__file__),
                source_report_sha256=ANCHOR,replay_initial_sha256=INITIAL,replay_retry_sha256=RETRY,
                executed_initial_script_sha256=sha(w/'initial-replay-v295.py'),
                executed_retry_script_sha256=sha(w/'retry-replay-v295.py'),
                initial_exit_time_script_hash_misattributed=True,
                replay_profiles=64,replay_cases=sum(r['cases'] for r,_ in merged.values()),
                exact_objects=sum(r['object_identical'] is True for r,_ in merged.values()),
                focused_cases=cases,focused_guest_groups=guests,focused_model_runs=2*guests,
                focused_positive_model_checks=2*checks,focused_negative_model_runs=2*negative,
                strict_path_joins=sum(bool(r['strict_observations']) for r in paths),
                focused_new_paths=sum(bool(r['focused_observations']) for r in paths if r['state']=='new'),
                natural_path_joins=sum(bool(r['natural_observations']) for r in paths),
                observed_paths=sum(r['current_observation'] for r in paths),
                source_dispositions=dispositions,remaining_unobserved_nonempty_paths=[r['id'] for r in pending],
                natural_unresolved_annotations=[[list(k),n] for k,n in sorted(unresolved.items())],
                paths=paths,source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS', {k:result[k] for k in ('replay_profiles','replay_cases','exact_objects','focused_cases','focused_guest_groups','focused_positive_model_checks','strict_path_joins','focused_new_paths','natural_path_joins','observed_paths','remaining_unobserved_nonempty_paths')},flush=True)


if __name__=='__main__':main()
