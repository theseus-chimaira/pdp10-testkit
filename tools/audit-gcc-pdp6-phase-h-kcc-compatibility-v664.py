#!/usr/bin/env python3
"""Classify Phase H KCC compatibility gaps and near misses without changing workloads."""
import argparse, collections, hashlib, json, statistics
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);p.add_argument('--comparison',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(a.comparison)=='9ac995e50aff1945e8f30904f0e6cd9134292e02e44912b8425fd409d51a9540'
q=json.loads(a.comparison.read_text());assert len(q['rows'])==256
M=a.root/'manifests';t=M/'PDP6-GCC-PHASE-H-TIMING-20261209-V588.json';m=M/'PDP6-GCC-PHASE-H-MISSING-20261209-V589.json';v=M/'PDP6-GCC-PHASE-H-MATRIX-20261209-V591.json';assert sha(v)=='ba7131e8d1d379fba4055af13f87ef119bd4c276c4b62e279d1a96dadd0313f9';mat=json.loads(v.read_text());baseline={g['variants']['O1']['cell']:g['variants']['O1'] for g in mat['rows']};g={c:r for r in json.loads(t.read_text())['records'] for c in r['cells']};g.update({r['cell']:r for r in json.loads(m.read_text())['rows']});rows=[]
for r in q['rows']:
    x=dict(cell=r['cell'],test=r['test'],arch=r['arch'],bits=r['bits'],original_status=r['status']);d=a.comparison.parent/r['cell'];status=r['status'];name=r['test']
    if status=='ABI_INCOMPATIBLE':x['classification']='raw72_incompatible'
    elif status=='COMPILE_GAP':
        log=d/'compile.log';s=log.read_text();x['diagnostic_sha256']=sha(log)
        if '__complex__' in s:x['classification']='gnu_complex'
        elif 'GNU attribute mode is not supported' in s:x['classification']='gnu_machine_modes'
        elif 'GNU packed currently supports integers, arrays, and nested packed aggregates' in s:
            if any(name.endswith(n) for n in ('packed-di-roots-v199','packed-di-v199','packed-element-address-v204','packed-transactions-v202')):x['classification']='packed_wide_integer'
            elif any(name.endswith(n) for n in ('packed-sf-param-v197','packed-sf-v197','packed-sf-volatile-v197')):x['classification']='packed_float'
            elif any(name.endswith(n) for n in ('packed-mixed-pair-v195','packed-mixed-pair-words-v195','packed-pair-access-v198','packed-param-pair-v196','packed-volatile-pair-v196')):x['classification']='packed_double'
            else:raise ValueError(name)
        else:raise ValueError(name)
    elif status=='AAP_GAP':
        assert name.endswith(('packed-pointer-words-v60c','packed-double-words-v60d'));x['classification']='member_packed_layout_failure';x['source_sha256']=sha(d/'oracle.c');assert x['source_sha256']==r['source_sha256']
    elif status=='PASS':
        # A self-check can succeed using a different object layout.  This
        # known case uses a word-aligned KCC pointer, vs GCC split halves.
        x['classification']='member_packed_layout_mismatch_pass' if name.endswith('packed-union-identifier-v1') else 'pass_pending_equivalence_review';
        assert baseline[r['cell']]['ticks']==r['gcc_ticks']==g[r['cell']]['ticks'];x.update(gcc_ticks=r['gcc_ticks'],kcc_ticks=r['ticks'],gcc_resident_words=r['gcc_resident_words'],kcc_resident_words=r['resident_words'],gcc_stack_peak=r['gcc_stack_peak'],kcc_stack_peak=r['stack_peak'],gcc_steps=g[r['cell']]['steps'],kcc_steps=r['steps'],time_reduction_percent=100*(1-r['gcc_ticks']/r['ticks']),gcc_delta_resident_words=r['gcc_delta_resident_words'],gcc_delta_stack=r['gcc_delta_stack']);x['near_miss']=x['time_reduction_percent']<=15 and x['classification']=='pass_pending_equivalence_review'
        if x['near_miss']:
            old=g[r['cell']]['opcode'];new=r['opcode'];x['opcode_delta_kcc_minus_gcc']={o:[new.get(o,[0,0])[i]-old.get(o,[0,0])[i] for i in (0,1)] for o in sorted(set(old)|set(new))};assert sum(z[1] for z in x['opcode_delta_kcc_minus_gcc'].values())==r['ticks']-r['gcc_ticks']
    else:raise ValueError(status)
    rows.append(x)
counts=dict(collections.Counter(r['classification'] for r in rows));assert counts=={'raw72_incompatible':128,'gnu_complex':16,'gnu_machine_modes':2,'packed_wide_integer':8,'packed_float':6,'packed_double':10,'member_packed_layout_failure':4,'member_packed_layout_mismatch_pass':2,'pass_pending_equivalence_review':80},counts
ps=[r for r in rows if r['classification']=='pass_pending_equivalence_review'];wins=[r for r in ps if r['near_miss']];assert len(wins)==8 and all(r['time_reduction_percent']>0 for r in ps)
report=dict(schema='gcc-pdp6-phase-h-kcc-classification-v664',comparison_sha256=sha(a.comparison),gcc_baselines={p.name:sha(p) for p in (v,t,m)},counts=counts,near_miss_threshold='GCC model time reduction <=15 percent, diagnostic only',near_miss_cells=len(wins),near_miss_families=len({r['test'] for r in wins}),remaining_candidates=len(ps),candidate_gcc_time_win=len(ps),median_time_reduction_percent=statistics.median(r['time_reduction_percent'] for r in ps),kcc_smaller=sum(r['gcc_delta_resident_words']>0 for r in ps),kcc_lower_stack=sum(r['gcc_delta_stack']>0 for r in ps),rows=rows,limitations=['No formal proof of identical semantics for all remaining passed cases.','Known member packed layout mismatch excluded despite passing self-check.','No raw72 inference from native71.'])
a.out.write_text(json.dumps(report,indent=2,sort_keys=True)+'\n');print({k:v for k,v in report.items() if k not in ('rows','gcc_baselines')})
