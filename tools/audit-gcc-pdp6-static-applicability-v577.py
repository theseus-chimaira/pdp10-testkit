#!/usr/bin/env python3
"""Review every retained static contract against its bound source and evidence.

This is a finite applicability review, not a new semantic or timing sweep.
Keep all path failures in the report rather than stopping at the first one.
"""
import argparse
from collections import Counter
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def require(ok, message):
    if not ok:
        raise ValueError(message)

def load(p, digest=None):
    if digest:
        require(sha(p) == digest, 'identity: ' + str(p))
    return json.loads(Path(p).read_text())

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prefix', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    deploy = load(M/'PDP6-GCC-PHASE-G-POLICY-CONSOLIDATION-UDIV-COST-20261209-V572.json', 'e14c16ca7660a7f74e2dce038b1317cec7ff52f73849eaf5bd61d15586a096d4')
    tail = load(M/'PDP6-GCC-PHASE-G-TAIL-POLICY-20261209-V576.json', 'bf6b8dc7eb1617a49eb2d634541749d2667c1eb2bb632f355d4a81169f018aa2')
    for n,h in deploy['installed_files'].items():
        require(sha(args.prefix/n)==h, 'installed '+n)
    for n,h in deploy['source_sha256'].items():
        require(sha(ROOT.parent/'pdp10-gcc'/n)==h, 'source '+n)
    ref=deploy['reports']['index-v567']; x=load(ref['path'],ref['sha256'])
    ref=x['v531_reports']['inventory-v547']; inv=load(ref['path'],ref['sha256'])
    defs={r['id']:r for r in inv['definitions']}
    hist=load(M/'PDP6-GCC-STATIC-SEQUENCE-20261206-V233.json','4362a7f59c12a76d15c2faf457844167635c5975928210621bca34302f602dba')
    hist={r['id']:r for r in hist['paths']}
    joins={}
    for n,h in [('PDP6-GCC-STATIC-WORD-20261206-V231.json','f523d4a452183368fb91ab4f5b3b54d7e7e9f7ba1a0664ce168495628f3f0395'),('PDP6-GCC-STATIC-SPECIAL-20261206-V232.json','a9651e0c54f6042a7532c5f3d776aff85d18be69f0fe07c5c21517d746cae2c7')]:
        joins.update({r['opcode']:(n,r) for r in load(M/n,h)['joins']})
    ledger=load(M/'PDP6-GCC-PRICE-LEDGER-20261206-V217.json',x['price_policy_ledger_sha256'])
    policy=set(ledger['policies'])|{'fixed','alias'}
    v561=load(M/'PDP6-GCC-PHASE-G-STATIC-FIELD-POLICY-20261209-V561.json','ff788ec534a0828c946b467117858161fc01c009afc18af756c2ffbf0f28fc44')
    ref=v561['reports']['static-v558']; replay=load(ref['path'],ref['sha256'])
    profiles={':'.join((r['domain'],r['family'],r['profile'])):r for r in replay['rows']}
    ref=x['v531_reports']['integer-v541']; integer=load(ref['path'],ref['sha256'])
    profiles.update({'strict:semantic-integer:'+r['profile']:r for r in integer['rows']})
    require(len(profiles)==86,'profile count')
    natural=x['v531_natural_cost_rebind']
    require(natural['unjoined_instances']==natural['unjoined_words']==0,'natural ledger')
    rows=[]; stats=Counter()
    for r in x['static_paths']:
        result={'id':r['original_id'],'current_id':r['current_id'],'disposition':r['current_static_disposition']}
        try:
            d=defs[r['definition']]; b=r['v531_static_binding']; alt=r['current_alternative']
            require(d['sha256']==r['definition_sha256'] and r['code'] in {g['code'] for g in d['generated']},'definition')
            if r['current_static_disposition']=='retired_DIV_negative':
                require(alt is None and r['code']==187 and b['rejections']==24,'retired DIV')
                result['status']='retired';rows.append(result);continue
            action=d['action'];require(action.startswith('"') and action.endswith('"'),'static action')
            template=action[1:-1]; template=template[1:].strip().splitlines()[alt or 0].strip() if template.startswith('@') else template
            alts=d.get('alternatives',[]);constraints=alts[alt or 0]['constraints'] if alts else {}
            q=r['current_static_contract']
            require(q==dict(guard=d['guard'],constraints=constraints,operand_modes=d['operands'],template=template,profile_guards=d['profiles']),'source contract')
            if r['current_static_disposition']=='retired_guard':
                require(d['guard']=='0','guard');result['status']='retired';rows.append(result);continue
            if r['current_static_disposition']=='source_disposition':
                require(template in ('','%; nothing','#'),'source-only');result['status']='source-only';rows.append(result);continue
            require(r['current_static_disposition']=='bounded_current_observation','disposition')
            for p in b['profiles']:
                observed=profiles[p['profile']]
                require(p['observations']>0 and all(p[k]==observed.get(k) for k in ('printer_sha256','object_sha256','log_sha256')),'replay reference')
            require(b['profiles'] or b['natural_annotation']['annotations']>0,'observation')
            result['observation']='replay' if b['profiles'] else 'natural-only'
            c=r['v531_static_cost_contract'];kind=c['kind'];result['policy_kind']=kind
            if kind.startswith('exact-template-'):
                old=hist[r['original_id']]
                require(template==old['template'] and c['control_graph']==old['control_graph'] and c['opcode_evidence']==old['opcode_evidence'],'historical contract')
                tc={str(p['number']):p['selected_constraint'] for p in old['constraints'] if 'selected_constraint' in p}
                delta={k:[tc.get(k),v] for k,v in constraints.items() if tc.get(k)!=v}
                require(delta==c['constraint_delta'],'constraint delta')
                result['local_loop']=c['has_local_loop']
                if c['has_local_loop']:
                    require('ADJBP' in r['original_id'],'loop policy')
                    result['timing_scope']='ADJBP expression heuristic; not complete-loop timing'
                for z in c['opcode_evidence']:
                    a=z.get('additional_context')
                    if a:
                        n,j=joins[z['opcode']];require(n==a['manifest'] and j['first']==a['sample_first'] and j['last']==a['sample_last'],'sample range')
                    else:require(z['observed_form_count']>0,'opcode evidence')
                    stats['opcode_references']+=1
            else:
                require(kind in ('register-field-shared-policy','static-tail-shared-policy'),'policy kind')
                require(set(c['policy_ids'])<=policy and c['contexts'],'policy domain')
                for ctx in c['contexts']:
                    for z in ctx['instructions']:
                        w=int(z['word'],8);require(w>>27==int(z['form'][0],8) and ((w>>23)&15)==z['ac'],'encoded opcode/ac')
                        require(set(z['policy'])<=policy,'instruction policy')
                        if 'count' in z:
                            y=w&0o777777;require(z['count']==((y&255)-256 if y&0o400000 else y&255),'shift count')
                        stats['encoded_instances']+=1
            result['status']='bounded-contract-reviewed'
        except (ValueError,KeyError,IndexError,TypeError) as e:
            result.update(status='review-failure',error=str(e))
        rows.append(result)
    require(len(rows)==450 and len({r['id'] for r in rows})==450,'path extent')
    counts=Counter(r['status'] for r in rows)
    report=dict(schema='gcc-pdp6-static-applicability-v577',compiler_sha256=deploy['compiler_sha256'],source_commit=deploy['source_commit'],index_sha256=deploy['reports']['index-v567']['sha256'],tail_sha256='bf6b8dc7eb1617a49eb2d634541749d2667c1eb2bb632f355d4a81169f018aa2',counts=dict(counts),observations=dict(Counter(r['observation'] for r in rows if 'observation' in r)),policy_kinds=dict(Counter(r['policy_kind'] for r in rows if 'policy_kind' in r)),stats=dict(stats),rows=rows,scope='Bounded retained static source/contract applicability only; not exhaustive static semantic or timing acceptance.',source_complete=False,full_phase_g_complete=False,release_ready=False,script_sha256=sha(__file__))
    with args.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print(dict(counts),dict(stats));print([r for r in rows if r['status']=='review-failure'])
if __name__=='__main__':main()
