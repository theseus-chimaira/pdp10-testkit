#!/usr/bin/env python3
"""Phase H initial screen of the retained Phase G natural image data.

Resident image words are exact. AAP step counts are a screening metric,
never an execution-time verdict. Equal nontrivial results remain open
until an explicit trivial-case disposition is recorded.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT/'manifests/PDP6-GCC-PHASE-G-FINAL-20261209-V586.json'
PARENT_SHA = 'd58018db75a135b61a335ed7a10a847b3f508fedc3c2f31fd9f8b8c6b0a8f2fc'
OPTS = ('O0', 'O1', 'O2', 'Os')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def measure(variants, metric, left, right):
    if left not in variants or right not in variants:
        return {'result': 'missing'}
    def value(opt):
        row = variants[opt]
        return sum(row['image_words']) if metric == 'resident_words' else row['steps']
    a, b = value(left), value(right)
    return dict(result='better' if a < b else 'equal' if a == b else 'worse',
                left=a, right=b, delta=a-b)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if sha(PARENT) != PARENT_SHA:
        raise ValueError('Phase G identity')
    parent = json.loads(PARENT.read_text())
    if not parent['pdp6_pre_ka10_g_gate_complete']:
        raise ValueError('Phase G not complete')
    comparisons = [('O1','O0','steps')] + [
        ('O2',other,'steps') for other in OPTS if other != 'O2'] + [
        ('Os',other,'resident_words') for other in OPTS if other != 'Os']
    totals = defaultdict(Counter)
    rows = []
    for group in parent['natural_groups']:
        variants = group['variants']
        row = dict(test=group['test'],bits=group['bits'],arch=group['arch'],
                   variants=variants,comparisons={})
        for left,right,metric in comparisons:
            name = left+'_'+right+'_'+metric
            entry = measure(variants,metric,left,right)
            totals[name][entry['result']] += 1
            row['comparisons'][name] = entry
        for opt,metric in (('O2','steps'),('Os','resident_words')):
            name = opt+'_all4_'+metric
            states = [measure(variants,metric,opt,other)['result']
                      for other in OPTS if other != opt]
            state = ('missing' if 'missing' in states else
                     'worse' if 'worse' in states else
                     'equal' if 'equal' in states else 'better')
            totals[name][state] += 1
            row['comparisons'][name] = dict(result=state)
        rows.append(row)
    result = dict(schema='gcc-pdp6-phase-h-baseline-v587',parent_sha256=PARENT_SHA,
                  script_sha256=sha(__file__),compiler_sha256=parent['compiler_sha256'],
                  source_commit=parent['source_commit'],groups=len(rows),
                  natural_cells=sum(len(r['variants']) for r in rows),
                  full_groups=sum(len(r['variants'])==4 for r in rows),
                  summaries={k:dict(v) for k,v in sorted(totals.items())},rows=rows,
                  policy=dict(
                      correctness='mandatory; independent expected results, no new undefined behavior',
                      O1='T(O1)<T(O0) and T(O1)<T(KCC) on comparable cases',
                      O2='T(O2)<T(other GCC optimization level) on comparable cases',
                      Os='W(Os)<W(other GCC optimization level), W=TEXT+DATA+BSS in 36-bit words',
                      ties='non-strict inequality only for explicitly justified trivial cases; no arbitrary tolerance',
                      memory='resident image words primary; report dynamic stack/heap separately',
                      kcc='same workload, ABI, target and execution boundary; report incompatible/missing cases separately',
                      timing='actual AAP model elapsed ticks, not steps or host wall clock'),
                  exact_timing_complete=False,kcc_comparison_complete=False,
                  trivial_case_review_complete=False,phase_h_complete=False,
                  scope='Initial natural corpus screen, no new compilation or execution. No step-based timing acceptance.')
    with args.output.open('x') as out:
        json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('H baseline',result['natural_cells'],'cells',result['groups'],
          'groups',result['full_groups'],'complete')
    for key,c in result['summaries'].items():print(key,c)


if __name__=='__main__':main()
