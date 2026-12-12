#!/usr/bin/env python3
"""Inventory every size tie and small win, with exact object evidence."""
import argparse
import collections
import hashlib
import json
from pathlib import Path

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--root',type=Path,required=True)
p.add_argument('--candidate',type=Path,required=True)
p.add_argument('--objects',type=Path,required=True)
p.add_argument('--out',type=Path,required=True)
a=p.parse_args()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p,h):
    assert sha(p)==h,p
    return json.loads(p.read_text())
M=a.root/'manifests';m=load(M/'PDP6-GCC-PHASE-H-MATRIX-20261209-V591.json','ba7131e8d1d379fba4055af13f87ef119bd4c276c4b62e279d1a96dadd0313f9');c=load(a.candidate,'94182c499514723a636502a4ea6fcd036ee5a3a528a7f254d1e6273f0e37f35c');v611=load(M/'PDP6-GCC-PHASE-H-PRODUCTION-20261209-V611.json','68ffbf93a65df41a40a8c577fc5ba4f38f45a6d08f6b8f54ea393c07efe03775');base=load(M/'PDP6-GCC-PHASE-H-EXPMED-COST-20261209-V602.json','aa0bf29939a2460642ed0d26507c6f8faf9bc159b12c46cad81dd683bd3540f8');b={r['cell']:r for r in base['os_matrix']['rows']};q={r['cell']:r for r in c['rows']};assert len(q)==len(b)==256
rows=[]
for g in m['rows']:
    vs=g['variants'];r=q[vs['Os']['cell']];assert r['status'] in ('PASS','EXACT','REUSED');size=sum(r['image_words']);others=min(vs[k]['resident_words'] for k in ('O0','O1','O2'));delta=size-others;prior=sum(b[r['cell']]['image_words']);gain=prior-size;small_win=delta<0 and (-delta<=5 or -delta*100<=others);small_change=0<gain and (gain<=5 or gain*100<=prior);best=[]
    cp=a.candidate.parent/r['cell']/'oracle.dobj';assert sha(cp)==r['object_sha256'];
    for k in ('O0','O1','O2'):
        v=vs[k];
        if v['resident_words']!=others:continue
        op=a.objects/v['cell']/'oracle.dobj';assert sha(op)==v['object_sha256'];best.append(dict(level=k,object_identical=r['object_sha256']==v['object_sha256'],section_delta=[x-y for x,y in zip(r['image_words'],v['image_words'])],time_delta=r['ticks']-v['ticks']))
    rows.append(dict(cell=r['cell'],test=g['test'],arch=g['arch'],bits=g['bits'],resident_words=size,delta_best=delta,delta_V611=-gain,small_win=small_win,small_change=small_change,unchanged=gain==0,tie=delta==0,best=best,classification=('identical_object_unresolved' if delta==0 and any(x['object_identical'] for x in best) else 'equal_size_different_object_unresolved' if delta==0 else 'small_win_review' if small_win else 'deficit' if delta>0 else 'strict_win'),trivial_justified=False))
assert len(rows)==256
counts=dict(collections.Counter(r['classification'] for r in rows));focus=[r for r in rows if r['tie'] or r['small_win'] or r['unchanged'] or r['small_change']];summary=dict(counts=counts,ties=sum(r['tie'] for r in rows),small_wins=sum(r['small_win'] for r in rows),unchanged=sum(r['unchanged'] for r in rows),small_change=sum(r['small_change'] for r in rows),focus_cells=len(focus),focus_families=len({r['test'] for r in focus}),trivial_approved=0)
report=dict(schema='gcc-pdp6-phase-h-small-v636',candidate_sha256=sha(a.candidate),baseline_sha256=sha(M/'PDP6-GCC-PHASE-H-MATRIX-20261209-V591.json'),policy_sha256=sha(M/'PDP6-GCC-PHASE-H-POLICY-20261209-V592.json'),threshold='<=5 words OR <=1 percent; diagnostic only, never acceptance tolerance',summary=summary,rows=rows);a.out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print(json.dumps(summary,indent=2));
for name,rr in sorted(collections.defaultdict(list, {n:[r for r in focus if r['test']==n] for n in {r['test'] for r in focus}}).items()):
    print(name,','.join(str(r['delta_best']) for r in rr),','.join(str(r['delta_V611']) for r in rr),','.join(sorted({r['classification'] for r in rr})))
