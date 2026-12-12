#!/usr/bin/env python3
"""Measure retained Phase G images with the existing AAP V3 profiler.

Deduplicate only identical image AND map pairs with identical prior
execution outcomes. Record the full elapsed IT0 intervals, excluding the
terminal HALT, as defined by the qualified profiler. No new compiler run.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT/'manifests'
PARENT = 'PDP6-GCC-PHASE-H-BASELINE-20261209-V587.json'
PARENT_SHA = '88af72d57db1c12a07c1f5a855c68ed342cdfc3ca3230afef56284fe36927a49'
GATE_SHA = 'd58018db75a135b61a335ed7a10a847b3f508fedc3c2f31fd9f8b8c6b0a8f2fc'
MODEL = '33c65aac396d2b00949e34906201e53764a90eca5f1edbf8d2542101bd367593'
PROBE_SHA = '9fdceeba26e5cf3bd563a3dba1773428e24e7a0c3940969c41a45c21229f9b09'
OPTS = ('O0','O1','O2','Os')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(path,digest):
    require(sha(path)==digest,'identity '+str(path))
    return json.loads(Path(path).read_text())


def parse_profile(log, expected_steps, addresses):
    """Reuse the V2 accounting contract, extended with V3 stack data."""
    require('P10PERF_INVALID' not in log and log.count('P10PERF_END_V1')==1,
            'invalid profile')
    header=re.findall(r'^P10PERF_V3 ([0-9a-f]{64}) (\d+) (\d+)$',log,re.M)
    require(len(header)==1 and header[0][0]==MODEL,'model')
    n,t=map(int,header[0][1:])
    rows=re.findall(r'^P10PERF_OP_V1 ([0-7]{3}) (\d+) (\d+)$',log,re.M)
    require(len({x[0] for x in rows})==len(rows) and sum(int(x[1]) for x in rows)==n and
            sum(int(x[2]) for x in rows)==t and 0<n<expected_steps and t>0,'profile sums')
    stop=re.findall(r'^P10RUN_STOP_V1 HALT ([0-7]{6}) (\d+)$',log,re.M)
    require(stop==[('000000',str(expected_steps))],'retained stop/step count')
    result=re.findall(r'^P10RUN_WORD_V1 (\d+) ([0-7]{6}) ([0-7]{12})$',log,re.M)
    require(result==[(str(i),'%06o'%addr,'000000000000') for i,addr in enumerate(addresses)],
            'guest outcome')
    mem=re.findall(r'^P10PERF_MEM_V2((?: \d+){6})$',log,re.M)
    require(len(mem)==1,'memory accounting')
    stack=re.findall(r'^P10PERF_STACK_V3 (\d+) (\d+)$',log,re.M)
    require(len(stack)<=1 and (bool(stack) or 'P10PERF_STACK_V3 unavailable' in log),'stack status')
    cap,peak=map(int,stack[0]) if stack else (None,None)
    require(cap is None or 0<=peak<=cap,'stack extent')
    return dict(intervals=n,ticks=t,steps=expected_steps,
                opcode={op:[int(count),int(ticks)] for op,count,ticks in rows},
                memory_requests=list(map(int,mem[0].split())),
                stack_capacity=cap,stack_peak=peak)


def summarize(groups, measured):
    totals=defaultdict(Counter)
    rows=[]
    for group in groups:
        v=group['variants']
        data={opt:measured.get((r['image_sha256'],r['map_sha256'])) for opt,r in v.items()}
        findings={}
        for left,right in [('O1','O0'),('O2','O0'),('O2','O1'),('O2','Os')]:
            a,b=data.get(left),data.get(right)
            if not a or not b or a['status']!='PASS' or b['status']!='PASS':
                state='missing'
            else:
                x,y=a['ticks'],b['ticks']
                state='better' if x<y else 'equal' if x==y else 'worse'
                steps=a['steps']-b['steps']
                if steps*(x-y)<0:totals[left+'_'+right+'_rank_reversal']['count']+=1
                findings[left+'_'+right+'_ticks_delta']=x-y
            totals[left+'_'+right+'_ticks'][state]+=1
            findings[left+'_'+right+'_ticks']=state
        states=[findings['O2_'+other+'_ticks'] for other in ('O0','O1','Os')]
        state=('missing' if 'missing' in states else 'worse' if 'worse' in states else
               'equal' if 'equal' in states else 'better')
        totals['O2_all4_ticks'][state]+=1
        findings['O2_all4_ticks']=state
        rows.append(dict(test=group['test'],bits=group['bits'],arch=group['arch'],
                         findings=findings,variants={k:dict(
                             ticks=r['ticks'],steps=r['steps'],stack_peak=r['stack_peak'],
                             image_words=v[k]['image_words']) if r and r['status']=='PASS'
                             else None for k,r in data.items()}))
    return dict(summaries={k:dict(c) for k,c in sorted(totals.items())},groups=rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=3)
    p.add_argument('--max-steps',type=int,default=100000000)
    a=p.parse_args()
    a.work.mkdir()
    parent=load(M/PARENT,PARENT_SHA)
    gate=load(M/'PDP6-GCC-PHASE-G-FINAL-20261209-V586.json',GATE_SHA)
    dep=load(M/'PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json',
             gate['parents']['PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json'])
    for n,h in dep['installed_files'].items():require(sha(a.prefix/n)==h,'install '+n)
    exe=a.prefix/'bin/pdp6-aap-batch-v1'
    require(sha(exe)==PROBE_SHA,'profiler identity')
    d457=load(M/'PDP6-GCC-PHASE-G-CURRENT-EVIDENCE-20261209-V457.json',
              gate['parents']['PDP6-GCC-PHASE-G-CURRENT-EVIDENCE-20261209-V457.json'])
    d494=load(M/'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json',
              gate['parents']['PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json'])
    delta=d494['reports']['rebind-v493']
    changes={r['cell'] for r in load(delta['path'],delta['sha256'])['changed_packed_links']}
    cells=defaultdict(list)
    for group in parent['rows']:
        for r in group['variants'].values():
            cells[r['image_sha256'],r['map_sha256']].append(r)
    require(len(cells)==425 and sum(map(len,cells.values()))==924,'retained extent')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),
             TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'),P10PERF_AAP_V3='1')
    for k in ('P10PERF_AAP_V1','P10PERF_AAP_V2','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    def task(item):
        key,variants=item
        r=variants[0]
        record=dict(image_sha256=key[0],map_sha256=key[1],cells=[x['cell'] for x in variants],
                    status='FAIL')
        try:
            require(len({x['steps'] for x in variants})==1,'dedup steps')
            require(len({tuple(x['image_words']) for x in variants})==1,'dedup image size')
            path=(Path(d494['work'])/'linked-v493' if r['cell'] in changes
                  else Path(d457['work'])/'link-v450')/r['cell']
            image,mp=path/'guest.dxr',path/'guest.map'
            require(sha(image)==key[0] and sha(mp)==key[1],'retained image/map')
            syms={s:int(v,8) for s,v in (l.split() for l in mp.read_text().splitlines())}
            addresses=[syms[s] for s in ('__test_exit','fail_id')]
            d=a.work/key[0];d.mkdir()
            request=d/'request.txt'
            request.write_text('P10RUN_BATCH_V1\n%s\n1000\n1000\n100000000\n%s\n' %
                               (image,'\n'.join('%o'%x for x in addresses)),encoding='ascii')
            log=d/'aap-profile.log'
            with log.open('wb') as out:
                proc=subprocess.run([exe,request],env=env,stdout=out,stderr=subprocess.STDOUT,timeout=240)
            require(proc.returncode==0,'AAP exit '+str(proc.returncode))
            record.update(parse_profile(log.read_text(),r['steps'],addresses),status='PASS',
                          source_image=str(image),profile_sha256=sha(log),request_sha256=sha(request))
        except Exception as exc:
            record['error']=str(exc)
        return key,record
    jobs=sorted(((k,v) for k,v in cells.items() if v[0]['steps']<=a.max_steps),
                key=lambda kv:kv[1][0]['steps'])
    measured={}
    with (a.work/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
        futures=[pool.submit(task,item) for item in jobs]
        for fut in as_completed(futures):
            k,r=fut.result();measured[k]=r
            out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if len(measured)%25==0 or r['status']!='PASS':
                print('progress',len(measured),'/',len(jobs),r.get('error',''),flush=True)
    require(sha(exe)==PROBE_SHA,'profiler drift')
    counts=Counter(r['status'] for r in measured.values())
    result=dict(schema='gcc-pdp6-phase-h-timing-v588',parent_sha256=PARENT_SHA,
                script_sha256=sha(__file__),compiler_sha256=parent['compiler_sha256'],
                profiler_sha256=PROBE_SHA,model=MODEL,work=str(a.work),
                image_pairs=len(cells),measured_pairs=len(measured),counts=dict(counts),
                covered_cells=sum(len(r['cells']) for r in measured.values() if r['status']=='PASS'),
                records=list(measured.values()),**summarize(parent['rows'],measured),
                exact_timing_complete=counts=={'PASS':425},phase_h_complete=False,
                scope='AAP V3 complete outer IT0 intervals, terminal HALT excluded; same workload and stop boundary, 16 private noninterleaved core modules. Observed stack at instruction boundaries; no physical time calibration or new compiler run.')
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('RESULT',dict(counts),result['covered_cells'],result['summaries'],flush=True)


if __name__=='__main__':main()
