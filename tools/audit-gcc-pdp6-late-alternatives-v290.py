#!/usr/bin/env python3
"""Bind all changed late move alternatives to exact halfword stores.

Compare annotated instruction populations per cell and destination address.
This proves the observed replacement, not general dataflow equivalence.
The separate v288 guest evidence covers the changed images.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
OLD = 'a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986'
PARENT = '0a2c069e957a2d5f5534da44ee2c7e06190f5b14604b26cb0cafaf2906ecfb2a'
MOV = re.compile(r';\s*\d+\s+\*movsi_nocache/(\d+)\s+\[length = \d+\]$')
INS = re.compile(r';\s*\d+\s+\*insv_memsi\s+\[length = \d+\]$')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok, message):
    if not ok:
        raise ValueError(message)


def forms(text):
    return Counter((int(m[1])-1, l[:m.start()].strip())
                   for l in text.splitlines() if (m := MOV.search(l)))


def inserts(text):
    return Counter(l[:m.start()].strip()
                   for l in text.splitlines() if (m := INS.search(l)))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for n in ('scan-work','scan-report','producer-report','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a = ap.parse_args()
    f = M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json'
    p = M/'PDP6-GCC-ANNOTATION-PRODUCER-20261207-V289.json'
    require(sha(f)==OLD and sha(p)==PARENT,'manifest anchors')
    old = load(f)
    parent = load(p)
    g = M/'PDP6-GCC-NATURAL-GUEST-REBIND-20261207-V288.json'
    require(sha(g)==parent['parent_sha256'],'guest parent')
    require(sha(a.scan_report)==load(g)['reports']['scan-r2-v288.json'],'scan report')
    require(sha(a.producer_report)==parent['reports']['producer-changed-v289.json'],'trace report')
    scan = {r['cell']:r for r in load(a.scan_report)['rows']}
    trace = load(a.producer_report)
    require(trace['counts']=={'PASS_TRACE':80},'trace domain')
    work = Path(old['private_work'])/'annotated-v261'
    totals=Counter()
    rows=[]
    for r in trace['rows']:
        name=r['cell']
        s=scan[name]
        require(s['status']=='CHANGED_OBJECT','object delta')
        before=work/name/'oracle.s'
        after=a.scan_work/name/'annotated.s'
        require(sha(before)==s['old_annotation_sha256'] and sha(after)==s['annotation_sha256'],'annotation hashes')
        x,y=before.read_text(),after.read_text()
        u,v=forms(x),forms(y)
        removed=u-v
        added=v-u
        d=r['late_delta']
        # Check the printer-observed alternative count delta independently
        # of assembly annotation labels and UID changes.
        def counts(c):
            z=Counter()
            for (alt,_),n in c.items():z[alt]+=n
            return z
        require(counts(removed)==Counter({k[0]:n for k,n in d['removed']}) and
                counts(added)==Counter({k[0]:n for k,n in d['added']}),'annotation/trace delta '+name)
        if not removed and not added:continue
        targets=Counter()
        for (alt,t),n in removed.items():
            if alt==8 and t.startswith('setzm '):
                targets[t.split(' ',1)[1]]+=n
                totals['retired_setzm']+=n
            elif alt==10 and t.startswith('movem '):
                targets[t.split(',',1)[1]]+=n
                totals['retired_movem']+=n
            else:raise ValueError('unexpected removed form '+str((name,alt,t)))
        for (alt,t),n in added.items():
            require(alt==1 and re.fullmatch(r'movei [^,]+,0',t),'unexpected added form '+name)
            totals['added_movei_zero']+=n
        newins=inserts(y)-inserts(x)
        actual=Counter()
        for t,n in newins.items():
            require(t.startswith('hrrm '),'unexpected insert '+name)
            actual[t.split(',',1)[1]]+=n
            totals['added_hrrm']+=n
        require(actual==targets,'changed destination '+name)
        rows.append(dict(cell=name,removed=[[list(k),n] for k,n in sorted(removed.items())],
                         added=[[list(k),n] for k,n in sorted(added.items())],
                         inserted=sorted(newins.items()),destinations=sorted(targets.items())))
    require(len(rows)==36 and totals=={'retired_setzm':56,'retired_movem':24,
                                      'added_movei_zero':56,'added_hrrm':80},'expected bounded delta')
    report=dict(schema='gcc-pdp6-late-alternatives-v290',parent_sha256=PARENT,
                cc1_sha256=trace['cc1_sha256'],script_sha256=sha(__file__),
                producer_report_sha256=sha(a.producer_report),
                scan_report_sha256=sha(a.scan_report),cells=rows,totals=dict(totals),
                source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',len(rows),'cells',dict(totals))


if __name__=='__main__':main()
