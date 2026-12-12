#!/usr/bin/env python3
"""Compose the retained ADJBP instruction model with core-bank occupancy.

Private single 16K core bank, fast ACs, executive mode. The time recurrence
uses one scalar state; no measured transition times enter its prediction.
The independent result oracle and AAP executable are reused from V578.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
V = runpy.run_path(str(ROOT / 'tools/audit-gcc-pdp6-timing-tail-v578.py'))
sha, require, load = (V[k] for k in ('sha', 'require', 'load'))
WORD, HALF, ENTRY = (V[k] for k in ('WORD', 'HALF', 'ENTRY'))
EA, OLD = (V[k] for k in ('EA', 'OLD'))
PARENT = '5b7f5a922a7ed32339c7c02a6909db3b995bd629ab8cd4301e999e2b75588afe'
FETCH_ACK = 250
CORE_CYCLE = 4700
READ_RESTART = 2700
WRITE_RESTART = 700
WRITE_TAIL = CORE_CYCLE - 2485
FAST_WRITE = 420


def next_fetch_wait(mem, pc, ticks):
    """Residual occupancy at the next nominal instruction fetch ACK."""
    w = mem[pc]
    op, x, y = w >> 27, (w >> 18) & 15, w & HALF
    index = mem[x] if x else None
    addr = (y + (index or 0)) & HALF
    resolved, ft, core = EA['address_ticks']([(y, index, False)])
    require(resolved == addr, 'EA')
    ready = FETCH_ACK + CORE_CYCLE
    if op in (0o200, 0o550) and addr >= 16:
        # Last read restart, ET301, ST100, fast write420.
        ready = ticks - 821 - READ_RESTART + CORE_CYCLE
    elif op == 0o261:
        require(16 <= (mem[15] & HALF) + 1 < 0o40000, 'stack top')
        # Last core write restart, ST100, fast SP write420.
        ready = ticks - WRITE_RESTART - 100 - FAST_WRITE + CORE_CYCLE
    elif op == 0o262:
        top = mem[15] & HALF
        require(16 <= top < 0o40000 and addr < 16, 'POP domain')
        core.read(ft, 15)
        core.read(ft + 380 + 200, top)
        ready = core.ready
    elif op == 0o135:
        bp = mem[addr]
        bx = (bp >> 18) & 15
        require(addr >= 16 and ((bp & HALF) + (mem[bx] if bx else 0)) & HALF < 16,
                'LDB domain')
        core.read(ft, addr)
        ready = core.ready
    elif op in (0o137, 0o355, 0o542):
        dest = addr
        if op == 0o137:
            bp = mem[addr]
            bx = (bp >> 18) & 15
            dest = ((bp & HALF) + (mem[bx] if bx else 0)) & HALF
        require(16 <= dest < 0o40000 and (op != 0o355 or (w >> 23) & 15 == 0),
                'core RMW domain')
        # WR_RS is 50 ns before next IT0 in these RMW paths.
        ready = ticks - 50 + WRITE_TAIL
    else:
        require(op in (0o133,0o200,0o254,0o270,0o274,0o275,0o307,0o311,
                       0o322,0o327,0o367,0o550), 'unadmitted operation')
        require(op not in (0o133,0o200,0o270,0o274,0o311,0o550) or addr < 16,
                'unexpected data core access')
    return max(0, ready - ticks - FETCH_ACK)


def calculate(mem, start, end, limit=50000):
    """Time recurrence plus independent architectural-state execution."""
    m = dict(mem)
    pc, wait = start, 0
    path = []
    while start <= pc < end:
        require(len(path) < limit, 'sequence limit')
        before = dict(m)
        nxt, ticks = V['step'](m, pc)
        path.append((pc, nxt, ticks + wait))
        wait = next_fetch_wait(before, pc, ticks)
        pc = nxt
    return path, m, pc


def read_vectors(path):
    with path.open() as inp:
        for line in inp:
            q = line.split()
            yield int(q[0]), int(q[3],8), int(q[4],8), {
                int(q[j],8):int(q[j+1],8) for j in range(7,len(q),2)}


def compare(vectors, samples, meta):
    result, final, done = defaultdict(list), {}, {}
    with samples.open() as inp:
        for line in inp:
            q = line.split()
            key = int(q[1])
            if q[0] == 'I':
                result[key].append((int(q[3],8),int(q[4],8),int(q[5])))
            elif q[0] == 'R':
                final[key] = (int(q[2],8),[int(v,8) for v in q[4:]])
            elif q[0] == 'DONE':
                done[key] = int(q[2])
    rows, fails, counts, forms = [], [], Counter(), defaultdict(Counter)
    for key,start,end,mem in read_vectors(vectors):
        desc = meta[key]
        f = desc['form']
        counts['cases'] += 1
        forms[f]['cases'] += 1
        try:
            path, expected, pc = calculate(mem,start,end)
            observed = result[key]
            counts['intervals'] += len(observed)
            forms[f]['intervals'] += len(observed)
            require(pc == end and done.get(key) == 1 and final[key][0] == end,
                    'termination')
            require(final[key][1] == [expected[a] for a in mem], 'physical cells')
            want = (OLD['previous'](desc['pointer'],desc['count'])
                    if desc['count'] < 0 else OLD['forward'](desc['pointer'],desc['count']))
            require(expected[3] == want and expected[0] == mem[0] and
                    expected[15] == mem[15] and expected[8] == mem[8],
                    'coordinate oracle')
            counts['semantic_pass'] += 1
            require(len(path) == len(observed), 'path length')
            bad = [(i,p,g) for i,(p,g) in enumerate(zip(path,observed)) if p != g]
            counts['interval_matches'] += len(path)-len(bad)
            forms[f]['interval_matches'] += len(path)-len(bad)
            if bad:
                fails.append(dict(key=key,form=f,error='timing',mismatches=len(bad),examples=bad[:8]))
            else:
                counts['exact_cases'] += 1
                forms[f]['exact_cases'] += 1
            rows.append(dict(key=key,**desc,intervals=len(path),
                             ticks=sum(p[2] for p in path),
                             observed_ticks=sum(p[2] for p in observed),mismatches=len(bad)))
        except Exception as e:
            fails.append(dict(key=key,form=f,error=str(e)))
    return dict(counts=dict(counts),forms={k:dict(v) for k,v in forms.items()},
                failures=fails,rows=rows,vectors_sha256=sha(vectors),samples_sha256=sha(samples))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    a = p.parse_args()
    w = a.work
    w.mkdir()
    prior = load(M/'PDP6-GCC-PHASE-G-TIMING-TAIL-20261209-V578.json',PARENT)
    for n,h in prior['source_sha256'].items():
        require(sha(ROOT.parent/n)==h,'model/source drift '+n)
    dep = load(M/'PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json',
               'e14c16ca7660a7f74e2dce038b1317cec7ff52f73849eaf5bd61d15586a096d4')
    for base,files in ((a.prefix,dep['installed_files']),(ROOT.parent/'pdp10-gcc',dep['source_sha256'])):
        for n,h in files.items():
            require(sha(base/n)==h,'identity '+n)
    olddir = Path(prior['work'])/'ADJBP'
    r = prior['groups']['ADJBP']
    require(sha(olddir/'vectors.txt')==r['vectors_sha256'] and
            sha(olddir/'samples.txt')==r['samples_sha256'],'V578 witnesses')
    descs = {x['key']:x['meta'] for x in prior['details'] if x['group']=='ADJBP'}
    oldmeta, representatives = {}, {}
    for key,start,end,mem in read_vectors(olddir/'vectors.txt'):
        d = descs[key]
        mode = d['mode']
        bp = mem[3] if mode=='tied' else mem[4]
        oldmeta[key] = dict(form=d['form'],pointer=bp,count=d['count'],mode=mode)
        ident = (d['form'],mode,bp if mode=='literal' else 0)
        representatives.setdefault(ident,(start,end,mem))
    old = compare(olddir/'vectors.txt',olddir/'samples.txt',oldmeta)
    print('RETAINED',old['counts'],'failures',len(old['failures']),old['failures'][:2],flush=True)

    # New operands and SP values, using the exact same linked images.
    # Literal alternatives vary the count and stack, not the literal.
    meta = {}
    key = 0
    with (w/'vectors.txt').open('x') as out:
        for (form,mode,literal),(start,end,original) in representatives.items():
            dynamic = 'dynamic' in form
            pointers = [literal] if mode=='literal' else [
                (pos<<30)|(s<<24)|y
                for s in (3,5,8,11,17,19,33)
                for pos in sorted({0,(36-s)//2,36-s})
                for y in (0o17777,0o37777,0o777700)]
            for bp in pointers:
                for n in ((-31,-7,0,3,11,63) if dynamic else (-1,)):
                    # Change stack alignment and saved AC0 contents. Keep
                    # the original linked code and all literal words.
                    mem = {a:v for a,v in original.items() if 16<=a<0o2000}
                    mem.update(V['regs']())
                    top = (0o2777,0o3770,0o7777)[key%3]
                    mem[15] = ((0o777600+(key%3))<<18)|top
                    mem[0] = (0o765432123456 ^ key)&WORD
                    mem[3] = bp if mode=='tied' else 0o1234567
                    mem[4] = bp
                    mem[8] = n&WORD
                    mem[top] = bp
                    for addr in range(top+1,top+5):
                        mem[addr] = 0o654321076543
                    meta[key] = dict(form=form,mode=mode,pointer=bp,count=n)
                    out.write('%d 1 0 %o %o 50000 %d '%(key,start,end,len(mem))+
                              ' '.join('%o %012o'%(a,v) for a,v in mem.items())+'\n')
                    key += 1
    exe = Path(prior['work']).parent/'probe-v578'
    require(sha(exe)==prior['probe_sha256'],'probe identity')
    with (w/'vectors.txt').open('rb') as inp,(w/'samples.txt').open('xb') as out,(w/'probe.log').open('xb') as err:
        proc = subprocess.run([exe],stdin=inp,stdout=out,stderr=err,timeout=240)
    fresh = compare(w/'vectors.txt',w/'samples.txt',meta)
    fresh.update(returncode=proc.returncode,probe_log_sha256=sha(w/'probe.log'))
    print('HOLDOUT',fresh['counts'],'failures',len(fresh['failures']),fresh['failures'][:3],flush=True)
    report = dict(schema='gcc-pdp6-adjbp-schedule-v579',parent_sha256=PARENT,
                  compiler_sha256=dep['compiler_sha256'],source_commit=dep['source_commit'],
                  work=str(w),script_sha256=sha(__file__),probe_sha256=sha(exe),
                  retained=old,holdout=fresh,scope=__doc__,source_complete=False,
                  full_phase_g_complete=False,release_ready=False)
    with a.output.open('x') as out:
        json.dump(report,out,sort_keys=True,indent=2)
        out.write('\n')


if __name__ == '__main__':
    main()
