#!/usr/bin/env python3
"""Merge retained V588 profiles and V589 missing cells.

Strict comparisons on the complete fixed corpus. Ties remain open
until justified; do not infer triviality from equal measurements.
No KCC comparison or new execution is performed here.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
OPTS=('O0','O1','O2','Os')
PARENTS={
    'PDP6-GCC-PHASE-H-BASELINE-20261209-V587.json':
        '88af72d57db1c12a07c1f5a855c68ed342cdfc3ca3230afef56284fe36927a49',
    'PDP6-GCC-PHASE-H-TIMING-20261209-V588.json':
        '7e3a7c3ada4fe6ddd549e74476d3133fba73c4866849916ad84ebc54a35012bb',
    'PDP6-GCC-PHASE-H-MISSING-20261209-V589.json':
        '058a02639bdb3e5396e5d834171f7520b6a7f096c9f3ba98e20e0835eee49b60',
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,message):
    if not ok:raise ValueError(message)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--prefix',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    reports=[]
    for n,h in PARENTS.items():
        require(sha(M/n)==h,'manifest '+n)
        reports.append(json.loads((M/n).read_text()))
    parent,old,new=reports
    require(old['exact_timing_complete'] and new['missing_cells_complete'],'measurement extent')
    require(parent['compiler_sha256']==old['compiler_sha256']==new['compiler_sha256'],
            'compiler binding')
    require(sha(a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1')==parent['compiler_sha256'],
            'installed compiler')
    require(old['profiler_sha256']==new['profiler_sha256']==sha(a.prefix/'bin/pdp6-aap-batch-v1'),
            'profiler binding')
    require(old['script_sha256']==sha(ROOT/'tools/measure-gcc-pdp6-phase-h-v588.py')==
            new['timing_runner_sha256'],'V588 source')
    require(new['script_sha256']==sha(ROOT/'tools/measure-gcc-pdp6-phase-h-missing-v589.py'),
            'V589 source')
    prior={(r['image_sha256'],r['map_sha256']):r for r in old['records']}
    fresh={(r['test'],r['bits'],r['arch'],r['opt']):r for r in new['rows']}
    require(len(prior)==425 and len(fresh)==100,'matrix source extent')
    for key,r in prior.items():
        d=Path(old['work'])/key[0]
        require(r['status']=='PASS' and sha(d/'aap-profile.log')==r['profile_sha256'] and
                sha(d/'request.txt')==r['request_sha256'] and
                sha(r['source_image'])==key[0] and
                sha(Path(r['source_image']).with_suffix('.map'))==key[1],
                'retained measurement '+key[0])
    for key,r in fresh.items():
        d=Path(new['work'])/r['cell']
        require(r['status']=='PASS','new cell '+r['cell'])
        for n,k in [('oracle.s','assembly_sha256'),('oracle.dobj','object_sha256'),
                    ('guest.dxr','image_sha256'),('guest.map','map_sha256'),
                    ('aap-profile.log','profile_sha256'),('request.txt','request_sha256')]:
            require(sha(d/n)==r[k],'new artifact '+r['cell']+'/'+n)
        for k in ('aap','simh'):
            require(sha(d/(k+'.log'))==r['logs'][k+'_log_sha256'],'guest log '+r['cell'])
    totals=defaultdict(Counter)
    rows=[];reversals=[];used=set();stack=0
    metrics=(('O1','ticks',('O0',)),('O2','ticks',('O0','O1','Os')),
             ('Os','resident_words',('O0','O1','O2')))
    for g in parent['rows']:
        key=(g['test'],g['bits'],g['arch'])
        v={}
        for opt in OPTS:
            if opt in g['variants']:
                r=g['variants'][opt];q=prior[r['image_sha256'],r['map_sha256']]
                require(r['cell'] in q['cells'] and r['steps']==q['steps'],'prior result')
            else:
                r=q=fresh[key+(opt,)];used.add(key+(opt,))
            v[opt]=dict(cell=r['cell'],source_sha256=r['source_sha256'],args=r['args'],
                image_sha256=r['image_sha256'],map_sha256=r['map_sha256'],
                object_sha256=r['object_sha256'],image_words=r['image_words'],
                resident_words=sum(r['image_words']),ticks=q['ticks'],steps=q['steps'],
                intervals=q['intervals'],stack_peak=q['stack_peak'],stack_capacity=q['stack_capacity'],
                memory_requests=q['memory_requests'])
            stack+=q['stack_peak'] is not None
        require(len({r['source_sha256'] for r in v.values()})==1,'source comparison')
        require(len({tuple(x for x in r['args'] if x not in ('-O0','-O1','-O2','-Os')) for r in v.values()})==1,
                'option comparison')
        findings={}
        for left,metric,others in metrics:
            x=v[left][metric];best=min(v[o][metric] for o in others)
            state='better' if x<best else 'equal' if x==best else 'worse'
            rule=left+'_'+metric
            totals[rule][state]+=1
            findings[rule]=dict(result=state,actual=x,best_other=best,
                                delta=x-best,best_levels=[o for o in others if v[o][metric]==best])
        for x,y in [('O1','O0'),('O2','O0'),('O2','O1'),('O2','Os')]:
            if (v[x]['steps']-v[y]['steps'])*(v[x]['ticks']-v[y]['ticks'])<0:
                reversals.append(dict(test=key[0],bits=key[1],arch=key[2],left=x,right=y,
                                      steps=[v[x]['steps'],v[y]['steps']],ticks=[v[x]['ticks'],v[y]['ticks']]))
        rows.append(dict(test=key[0],bits=key[1],arch=key[2],variants=v,findings=findings))
    require(len(rows)==256 and used==set(fresh) and stack==1024,'merged matrix extent')
    result=dict(schema='gcc-pdp6-phase-h-matrix-v591',parents=PARENTS,script_sha256=sha(__file__),
                compiler_sha256=parent['compiler_sha256'],groups=len(rows),cells=4*len(rows),
                summaries={k:dict(v) for k,v in sorted(totals.items())},rows=rows,
                step_time_rank_reversals=reversals,stack_observed_cells=stack,
                gcc_matrix_complete=True,kcc_comparison_complete=False,
                trivial_case_review_complete=False,phase_h_complete=False,
                scope='Exact AAP model intervals and resident image words for fixed matched GCC matrix; stack observed at instruction boundaries; no KCC or trivial-case acceptance.')
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print(result['summaries'],'rank reversals',len(reversals),'stack',stack,flush=True)


if __name__=='__main__':main()
