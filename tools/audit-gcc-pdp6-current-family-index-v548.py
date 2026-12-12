#!/usr/bin/env python3
"""Bind V531 observed contexts and the original finite obligation set.

Keep historical direct-family evidence separate from newly replayed
evidence. Reuse the V54 omission/stale-source controls; this index does
not substitute mnemonic membership for a reviewed cost or EA policy.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
ANCHORS={
 'PDP6-GCC-PHASE-G-ABSOLUTE-BYTE-CONTEXT-20261209-V536.json':'0f5100d3d709e58312a183c1fedc3d90488efb2ad8eb02b161213c2ea9738493',
 'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json':'b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042',
 'PDP6-GCC-PHASE-G-CURRENT-CONTEXT-20261209-V510.json':'b143c075c1b94ff254ac1d1b9aedd95b5d5cf40372abd2d72920662108e6343d',
 'PDP6-GCC-PHASE-G-CONTEXT-GAP-CLOSURE-20261209-V520.json':'15b33df55c31d03ed13bb5a78ef221a40db9dfd3e80545dc9081a727ba920b0f',
 'PDP6-GCC-PHASE-G-PRODUCER-CONTEXT-20261209-V524.json':'453c4b604d21d49b730c906170b313f60a055974c7ea83d85d7d5775c4a2f7d6',
 'PDP6-GCC-PHASE-G-DEPLOYMENT-20261208-V333.json':'334b2edfee1483eac858ab8a68c75eed9af8fc0001b4be2eaed1c4eb5f9b5f03',
 'PDP6-GCC-COMBINED-REPAIR-20261208-V322.json':'7514154c1dc11c09669674123834b8bb74754cddb150de10ee500a7169002e9e',
 'PDP6-GCC-DYNAMIC-COVERAGE-LEDGER-20261208-V321.json':'65563b6c3da5b82c5fc46288952a6e911a5a4ea8ccbe65140d99a98f0ce299d1',
}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def read(p,h=None):
    if h is not None:require(sha(p)==h,'anchor '+str(p))
    return json.loads(Path(p).read_text())
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();prefix,w=arg.prefix.resolve(),arg.work.resolve()
    dep,sys,old,closure,prod,origin,v322,v321=[read(M/n,h) for n,h in ANCHORS.items()]
    cc=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';ccsha=dep['compiler_sha256']
    src=ROOT.parent/'pdp10-gcc';clean=Path(dep['source_patch']['path']).parent
    def bind():
        require(sha(cc)==ccsha==sha(clean/'build-v531/gcc/cc1'),'compiler')
        for k,h in dep['installed_files'].items():require(sha(prefix/k)==h,'installed '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(prefix/'bin'/k)==h,'tool '+k)
        for k,h in dep['source_sha256'].items():require(sha(src/k)==sha(clean/'source-v531'/k)==h,'source '+k)
        for k,h in dep['generated_sha256'].items():require(sha(clean/'build-v531/gcc'/k)==h,'generated '+k)
        require(subprocess.check_output(['git','-C',str(src),'rev-parse','HEAD'],text=True).strip()==dep['source_commit'],'source commit')
    bind()
    def parent_report(parent,name):
        r=parent['reports'][name];return read(Path(r['path']),r['sha256'])
    a=parent_report(dep,'acceptance-v535')
    require(a['candidate_cc1_sha256']==dep['previous_compiler_sha256'] and not a['qualification_complete'],'prior')
    scripts={'dynamic-v537':'audit-gcc-pdp6-dynamic-replay-v537.py','length-v538':'audit-gcc-pdp6-length-replay-v538.py','integer-v541':'audit-gcc-pdp6-integer-rebind-v541.py','generators-v542':'audit-gcc-pdp6-current-generators-v542.py','probe-v543':'audit-gcc-pdp6-residual-host-v436.py','guest-v543':'test-gcc-pdp6-residual-guest-v543.py','abi-v545':'test-gcc-pdp6-untyped-v395.py','divmod-v546':'test-gcc-pdp6-udivmod-optab-v546.py'}
    reports={};refs={}
    for n,s in scripts.items():
        p=w/(n+'.json');r=read(p)
        require(r.get('compiler_sha256',r.get('cc1_sha256'))==ccsha and r['script_sha256']==sha(ROOT/'tools'/s),'report '+n)
        reports[n]=r;refs[n]=dict(path=str(p),sha256=sha(p),script=s,script_sha256=r['script_sha256'])
    inv=read(w/'inventory-v547.json')
    require(inv['cc1_sha256']==ccsha and len(inv['definitions'])==630 and len(inv['profiles'])==64 and not inv['unresolved_profile_atoms'],'inventory')
    for k,h in inv['source_sha256'].items():require(sha(src/k)==h,'inventory source '+k)
    require(inv['generated_codes_sha256']==dep['generated_sha256']['insn-codes.h'] and inv['generated_output_sha256']==dep['generated_sha256']['insn-output.c'],'inventory generated')
    refs['inventory-v547']=dict(path=str(w/'inventory-v547.json'),sha256=sha(w/'inventory-v547.json'))
    definitions={r['id']:r for r in inv['definitions']}
    original={r['id'] for r in origin['source_rebind']['obligations']}
    def validate_rows(rows):
        ids=[r['id'] for r in rows]
        require(len(ids)==len(set(ids))==508 and set(ids)==original,'missing or duplicate obligation')
        for r in rows:
            d=definitions[r['current_id']]
            require(r['definition_sha256']==d['sha256'],'stale definition '+r['id'])
            require(set(r['current_codes'])=={g['code'] for g in d['generated']},'code drift '+r['id'])
            require(not r['qualification_complete'],'premature acceptance')
    validate_rows(a['rows'])
    neg={}
    # The same validation path must reject omitted, duplicate and stale entries.
    for name,rows in [('omitted',a['rows'][1:]),('duplicate',a['rows'][:-1]+a['rows'][:1]),('stale',[dict(a['rows'][0],definition_sha256='0'*64)]+a['rows'][1:])]:
        try:validate_rows(rows)
        except ValueError as exc:neg[name]=str(exc)
        else:raise ValueError('negative accepted '+name)
    dynamic=reports['dynamic-v537'];historic=parent_report(old,'dynamic-v500')
    require(dynamic['counts']=={'PASS':48} and dynamic['cases']==5104 and dynamic['rejects']==80 and dynamic['guest_counts']=={'RETAINED_IDENTITY':68},'dynamic extent')
    dp={(r['family'],r['profile']):r for r in dynamic['rows']}
    hp={(r['family'],r['profile']):r for r in historic['rows']}
    require(set(dp)==set(hp),'dynamic profiles')
    for k,r in dp.items():
        q=hp[k];d=w/'dynamic-v537'/k[0]/k[1]
        for f,key in [('gdb.log','log_sha256'),('probe.gdb','script_sha256'),('seed.s','seed_sha256')]:
            require(sha(d/f)==r[key],'dynamic artifact '+f)
        for f,h in r['sequence_sha256'].items():require(sha(d/f)==h,'dynamic sequence')
        for k2 in ('cases','rejected','script_sha256','seed_sha256','sequence_sha256'):require(r[k2]==q[k2],'dynamic delta '+k2)
    no=parent_report(dep,'no-data-core-policy-v536')
    require(len(no['rows'])==126 and no['parent_sha256']==dep['reports']['acceptance-v535']['sha256'],'no data policy')
    no_data={(r['family'],r['profile'],r['index']):r for r in no['rows']}
    used=set();counts=Counter();bycode=defaultdict(Counter)
    for r in a['context_rows']:
        k=(r['family'],r['profile']);q=dp[k];status=r['status'];counts[status]+=1
        if status=='PRINTER_OBSERVED':
            i=r['index'];h=q['sequence_sha256']['seq-%03d.s'%i]
            require(h==r['sequence_sha256'] and any(not g['negative'] for g in r['guests']),'context identity')
            r['current_compiler_sha256']=ccsha
            r['current_sequence_report']='dynamic-v537'
            r['result_evidence_rebind']='exact printer sequence and frozen model/tool/runtime identity; V535 retained direct result'
            r['cost_scope']=dict(inline_words=r['inline_words'],literal_pool_and_control_flow='not inferred from inline words',timing='existing model policy, not exact per-context timing')
            bycode[r['code']]['result']+=1
            if r.get('current_ordered_request_evidence'):
                counts['watched']+=1;bycode[r['code']]['watched']+=1
                r['request_rebind']='V535 ordered data request oracle and exact V537 sequence'
            else:
                t=(*k,i);z=no_data[t]
                require(z['sequence_sha256']==h and z['instructions']==r['instructions'],'no data policy')
                used.add(t);counts['no-data-policy']+=1;bycode[r['code']]['no-data-policy']+=1
                r['data_request_policy']=z['policy']
        elif status=='ELISION_OBSERVED':
            r['current_elision_report']='dynamic-v537'
        elif status=='REJECTED':
            r['current_rejection_report']='dynamic-v537'
        else:raise ValueError(status)
    require(counts=={'PRINTER_OBSERVED':4432,'ELISION_OBSERVED':672,'REJECTED':80,'watched':4306,'no-data-policy':126} and used==set(no_data),'context domain')
    length=reports['length-v538'];require(length['counts']=={'PASS_OBSERVED':56} and length['calls']==119955 and length['over']==length['under']==0,'length')
    gen=reports['generators-v542'];prev=parent_report(closure,'generators-v514')
    before={(r['domain'],r['cell']):r for r in prev['rows']}
    require(len(before)==len(gen['rows'])==1386 and gen['counts']=={'PASS':1386},'generator extent')
    for r in gen['rows']:
        q=before[r['domain'],r['cell']];require(r['counts']==q['counts'] and r['source_sha256']==q['source_sha256'],'generator delta')
    host=reports['probe-v543'];guest=reports['guest-v543'];abi=reports['abi-v545'];div=reports['divmod-v546']
    require(guest['probe_sha256']==refs['probe-v543']['sha256'],'directed anchor')
    require(len(guest['rows'])==8 and all(m['status']=='PASS' for r in guest['rows'] for m in r['models'].values()),'directed')
    require(len(abi['rows'])==48 and all(r['status']=='PASS' and all(m['status']=='PASS' for m in r['models'].values()) for r in abi['rows']),'ABI')
    require(len(div['rows'])==16 and all(r['status']=='PASS' and all(m['status']=='PASS' for m in r['models'].values()) for r in div['rows']),'DIV')
    reached=set(gen['observed_nonnull'])
    directed={c['code'] for r in guest['rows'] for c in r['cases']}
    require(directed=={496,497,503,597,598,599,601,602,604,612,617,619,620,623},'directed extent')
    require(any(r['nonnull_577'] for r in abi['rows']) and all(r['nonnull_534'] for r in div['rows']),'optab/ABI reach')
    require(len(host['dfsc'])==6 and sum(r['rejected'] for r in host['dfsc'])==4 and sum(r['reached'] for r in host['dfsc'])==2,'DFSC guard')
    all_generators=reached|directed|{534,577,560}
    require(len(all_generators)==104,'generator union')
    # Explicit older family references, with original repairs replacing
    # failed V321 cases. These remain historical unless independently
    # rebound by a current direct or natural observation.
    historic_dyn=read(Path(v321['report_path']),v321['report_sha256'])
    hd={r['id']:r for r in historic_dyn['obligations']}
    require(len(hd)==121,'historical dynamic extent')
    for n,h in historic_dyn['manifests'].items():read(M/n,h)
    w322=Path(v322['private_work']);replay=read(w322/'replay-v322.json',v322['reports']['replay-v322.json'])
    require(replay['all_pass'],'V322 repaired reports')
    hist_by_code=defaultdict(list)
    for x in replay['rows']:
        n=x['suite'];f=w322/'replay-v322'/(n+'.json');r=read(f,x['report_sha256'])
        require(x['pass'],'V322 suite')
        for c,nr in Counter(g['code'] for g in r.get('guests',[]) if g.get('status')=='PASS' and not g['negative']).items():
            hist_by_code[c].append(dict(report=str(f),sha256=x['report_sha256'],positive_groups=nr))
    tlzn=read(w322/'tlzn-v322.json',v322['reports']['tlzn-v322.json'])
    require(len(tlzn['results'])==24 and all(r['status']=='PASS' for r in tlzn['results']),'TLZN repair')
    hist_by_code[390].append(dict(report=str(w322/'tlzn-v322.json'),sha256=v322['reports']['tlzn-v322.json'],positive_groups=24))
    # No exact timing claim for a shared historical family, nor an
    # invented cost for an unsupported control/operand context.
    families=Counter()
    for r in a['rows']:
        codes=set(r['current_codes']);d=definitions[r['current_id']]
        r['current_source_identity']=dict(compiler_sha256=ccsha,definition_sha256=d['sha256'],guard=d['guard'],alternatives=d['alternatives'],operand_modes=d['operands'])
        if r['group']=='dynamic':
            h=hd[r['id']];require(set(h['codes'])==codes,'dynamic code map')
            hist=[z for c in codes for z in hist_by_code[c]]
            require(h['state']=='BOUNDED_PASS' or hist,'unresolved historical defect')
            c=Counter()
            for code in codes:c.update(bycode[code])
            r['historical_dynamic_family_reference']=dict(v321=h,v322_positive_reports=hist,scope='historical direct family evidence, not automatically current')
            r['current_direct_contexts']=dict(c)
            state='current-direct' if c['result'] else 'current-natural-only' if r['current_final_annotation_observations'] else 'historical-family-only'
            r['bounded_evidence_state']=state;families[state]+=1
        elif r['group']=='lowering':
            code=r['generator_code'];require(code in all_generators,'missing generator')
            r['current_generator_evidence']=('natural-v542' if code in reached else 'directed-v543' if code in directed else 'divmod-v546' if code==534 else 'abi-v545' if code==577 else 'KI10-only-DFSC-v543')
        else:
            require(r.get('shared_bounded_family_reference'),'semantic reference')
    require(sum(families.values())==121,'dynamic families')
    validate_rows(a['rows'])
    a.update(schema='gcc-pdp6-current-family-index-v548',candidate_cc1_sha256=ccsha,source_commit=dep['source_commit'],inventory_sha256=refs['inventory-v547']['sha256'],v531_reports=refs,v531_direct_context_counts=dict(counts),dynamic_family_states=dict(families),v531_generator_roots=104,v531_pdp6_generator_roots=103,v531_negative_controls=neg,v531_fresh_model_runs=176,v531_retained_dynamic_model_runs=136,qualification_complete=False,release_ready=False,full_context_complete=False,script_sha256=sha(__file__))
    bind()
    with arg.output.open('x') as out:json.dump(a,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',len(a['rows']),dict(counts),dict(families),'generators',len(all_generators),'negative controls',neg,flush=True)
if __name__=='__main__':main()
