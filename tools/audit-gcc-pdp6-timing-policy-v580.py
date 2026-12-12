#!/usr/bin/env python3
"""Bind V578/V579 timing policies; exercise all full-width carry lengths.

Reuse the same actual AAP probe and independent DPB oracle. This is a
bounded policy extension, not a change to GCC's cost heuristics.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT/'manifests'
V = runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-timing-tail-v578.py'))
sha, load, require = (V[k] for k in ('sha','load','require'))
WORD, HALF, ENTRY = (V[k] for k in ('WORD','HALF','ENTRY'))
PARENTS = {
    'PDP6-GCC-PHASE-G-TIMING-TAIL-20261209-V578.json':
        '5b7f5a922a7ed32339c7c02a6909db3b995bd629ab8cd4301e999e2b75588afe',
    'PDP6-GCC-PHASE-G-ADJBP-SCHEDULE-20261209-V579.json':
        '98fd249551e82d6e187f9f5102c581632a79566001479774db3fb56eedd7c549',
}


def operands(n):
    """Generate an exact ripple of n stages, terminating at E=0."""
    if n == 0:
        return 0,0
    if n <= 18:
        y = 1 << (18-n)
        return y,(1<<18)-y
    return 1,(1<<n)-1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a = p.parse_args()
    w = a.work
    w.mkdir()
    prior, adj = [load(M/n,h) for n,h in PARENTS.items()]
    for n,h in prior['source_sha256'].items():
        require(sha(ROOT.parent/n)==h,'model/source drift '+n)
    require(sha(ROOT/'tools/audit-gcc-pdp6-adjbp-schedule-v579.py')==adj['script_sha256'],
            'V579 source')
    dep = load(M/'PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json',
               'e14c16ca7660a7f74e2dce038b1317cec7ff52f73849eaf5bd61d15586a096d4')
    for base,files in ((a.prefix,dep['installed_files']),(ROOT.parent/'pdp10-gcc',dep['source_sha256'])):
        for n,h in files.items():
            require(sha(base/n)==h,'identity '+n)
    for k,r in prior['groups'].items():
        d = Path(prior['work'])/k
        for n,h in (('vectors.txt',r['vectors_sha256']),('samples.txt',r['samples_sha256']),
                    ('probe.log',r['probe_log_sha256'])):
            require(sha(d/n)==h,'V578 artifact '+k+'/'+n)
    for k,r in [('retained',adj['retained']),('holdout',adj['holdout'])]:
        d = Path(prior['work'])/'ADJBP' if k=='retained' else Path(adj['work'])
        require(sha(d/'vectors.txt')==r['vectors_sha256'] and
                sha(d/'samples.txt')==r['samples_sha256'],'V579 artifact '+k)
        require(not r['failures'] and r['counts']['interval_matches']==r['counts']['intervals'],
                'V579 incomplete')
    exe = Path(prior['work']).parent/'probe-v578'
    require(sha(exe)==prior['probe_sha256']==adj['probe_sha256'],'probe identity')
    cases = {}
    with (w/'vectors.txt').open('x') as out:
        for n in range(37):
            y,ix = operands(n)
            require((y+ix)&HALF==0,'carry final address')
            delay = V['EA']['transfer'].carry_extra(y,ix)
            require(delay==max(0,20*n-15),'carry length')
            for ac in (1,4,14):
                for pos,size in ((30,6),(0,9),(0,36)):
                    for value in (0,WORD,0o525252123456):
                        m = V['regs']()
                        m[ac] = value
                        m[15] = ix
                        m[0] = 0o123456701234
                        m[0o1200] = (pos<<30)|(size<<24)|(15<<18)|y
                        m[ENTRY] = V['ins'](0o137,ac,0,0o1200)
                        e = dict(m)
                        end,t = V['step'](e,ENTRY)
                        k = len(cases)
                        cases[k] = (n,m,e,end,t)
                        out.write('%d 1 0 %o %o 10 %d '%(k,ENTRY,end,len(m))+
                                  ' '.join('%o %012o'%(addr,val) for addr,val in m.items())+'\n')
    with (w/'vectors.txt').open('rb') as inp,(w/'samples.txt').open('xb') as out,(w/'probe.log').open('xb') as err:
        proc = subprocess.run([exe],stdin=inp,stdout=out,stderr=err,timeout=120)
    samples,regs,done = {},{},{}
    with (w/'samples.txt').open() as inp:
        for line in inp:
            q = line.split()
            k = int(q[1])
            if q[0]=='I':
                require(k not in samples and q[2]=='0','duplicate interval')
                samples[k] = (int(q[3],8),int(q[4],8),int(q[5]))
            elif q[0]=='R':
                require(k not in regs,'duplicate result')
                regs[k] = (int(q[2],8),int(q[3]),[int(v,8) for v in q[4:]])
            elif q[0]=='DONE':
                done[k] = int(q[2])
    coverage, failures = Counter(),[]
    for k,(n,m,e,end,t) in cases.items():
        if (samples.get(k)==(ENTRY,end,t) and regs.get(k)==(end,2,[e[a] for a in m])
                and done.get(k)==1):
            coverage[n] += 1
        else:
            failures.append(dict(key=k,carry_length=n,predicted_ticks=t,observed=samples.get(k)))
    require(proc.returncode==0 and set(samples)==set(regs)==set(done)==set(cases),'probe extent')
    report = dict(schema='gcc-pdp6-timing-policy-v580',parents=PARENTS,
                  compiler_sha256=dep['compiler_sha256'],source_commit=dep['source_commit'],
                  work=str(w),script_sha256=sha(__file__),probe_sha256=sha(exe),
                  cases=len(cases),passed=sum(coverage.values()),carry_coverage=dict(coverage),
                  failures=failures,artifacts={n:sha(w/n) for n in ('vectors.txt','samples.txt','probe.log')},
                  policies={
                    'DPB':dict(forms=3,scope='valid local byte fields, direct literal pointer, no inner indirection, actual 36-bit inner index, single private bank, fast ACs; admitted operand classes',
                               v578_intervals=6042,additional_intervals=len(cases),
                               unknown_index='retain existing conservative GCC carry allowance'),
                    'SKIP':dict(forms=4,scope='direct core SKIPL/SKIPGE nonzero destination AC, isolated IT0, two private Type 161C modules, fast ACs, ordinary or interleaved',
                                v578_intervals=1344,same_bank_ticks=9435,other_bank_ticks=7685,
                                unknown_bank='retain existing GCC estimate; do not assume faster bank'),
                    'ADJBP':dict(forms=4,scope='four raw minus-one/dynamic templates, private single bank, fast ACs, admitted code/literal/stack placements and valid local byte fields; initially idle memory',
                                 intervals=adj['retained']['counts']['intervals']+adj['holdout']['counts']['intervals'],
                                 sequences=adj['retained']['counts']['cases']+adj['holdout']['counts']['cases'],
                                 formula='T=sum(t_i+w_i); w_0=0; w_(i+1)=max(0,r_i-t_i-250), r_i=last core ready time relative to effective IT0',
                                 unknown_operands='existing GCC expression heuristic, not exact timing; no O(count) simulation in compiler')
                  },
                  timing_tail_qualified=not failures and len(coverage)==37,
                  source_complete=False,full_phase_g_complete=False,release_ready=False)
    with a.output.open('x') as out:
        json.dump(report,out,sort_keys=True,indent=2)
        out.write('\n')
    print('DPB full carry length coverage',len(coverage),'of 37; PASS',sum(coverage.values()),'of',len(cases),'failures',failures[:3],flush=True)


if __name__=='__main__':
    main()
