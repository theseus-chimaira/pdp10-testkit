#!/usr/bin/env python3
"""Revalidate Boolean M/B evidence and extend the exact v255 ledger.

Separate instruction-level RTL/word/RMW equivalence from natural
volatile C producer evidence. Do not close general lowering or timing.
"""
import argparse
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
B=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-boolean-memory-v256.py'))
P=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-boolean-producer-v256.py'))
sha,load,require=B['sha'],B['load'],B['require']
C,O,guest=B['C'],B['O'],B['guest']
PARENT,ANCHOR,LIB=B['PARENT'],B['ANCHOR'],B['LIB']
REPORTS={
    'PDP6-GCC-BOOLEAN-MEMORY-20261207-V256.json':
        ('boolean-v256.json','test-gcc-pdp6-boolean-memory-v256.py',
         '2693d0746fc13ce5e3f47576ca4e038caff82ed4b2762694133bacbea5765f37'),
    'PDP6-GCC-BOOLEAN-PRODUCER-20261207-V256.json':
        ('producer-v256.json','test-gcc-pdp6-boolean-producer-v256.py',
         '5b5708953eb50c6be59dd24183b838fa2798f0ff870b9d9e450f656386e327fd')}
MEM,PROD=REPORTS
PROFILES={'base-71','base-72','pdp6-71','pdp6-72'}


def canonical(x):
    return json.loads(json.dumps(x))


def checkfiles(d,r,files):
    for f,k in files:
        require(sha(d/f)==r[k],'artifact '+str(d/f))


def checked_guest(d,r,objects,archives):
    addr,link=C['replay'](objects,archives,d,(),False)
    require(link=={k:r[k] for k in link},'image replay '+d.name)
    expected=tuple(r.get('expected',[0,0]))
    logs=guest(None,d,addr,None,expected,True)
    require(logs=={k:r[k] for k in logs},'guest replay '+d.name)
    return addr,expected


def watch_result(text,addr,expected):
    require('P10RUN_STOP_V1 HALT' in text,'observer stop')
    for i,(n,v) in enumerate(zip(('__test_exit','fail_id'),expected)):
        require('P10RUN_WORD_V1 %d %06o %012o'%(i,addr[n],v) in text,
                'observer guest result')


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();w=a.work
    require(sha(PARENT)==ANCHOR,'v255 anchor');p=load(PARENT)
    ancestry=dict(p['manifest_sha256'],**p['manifests'])
    for n,h in ancestry.items():require(sha(M/n)==h,'ancestry '+n)
    ancestry[PARENT.name]=ANCHOR
    require(p['static_candidate_coverage_complete'] and p['static_context_review_required']==266
            and p['semantic_current_paths_pending']==268 and p['semantic_obligations_closed']==17,'parent scope')
    prefix=Path(p['private_prefix']);lib=prefix/LIB.parent;build=Path(p['compiler_build'])
    require(sha(lib/'cc1')==sha(build/'cc1')==p['cc1_sha256'],'compiler')
    for n,h in p['generated'].items():require(sha(build/n)==h,'generated '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    drift={}
    for n,h in p['source_sha256'].items():
        current=sha(ROOT.parent/n)
        if current==h:continue
        d=p['retained_source_drift'][n]
        require(d['retained_sha256']==h,'retained source '+n)
        if 'snapshot' in d:require(sha(d['snapshot'])==h,'snapshot '+n)
        else:
            repo,rel=n.split('/',1)
            raw=subprocess.check_output(['git','-C',ROOT.parent/repo,'show',d['commit']+':'+rel])
            require(hashlib.sha256(raw).hexdigest()==h,'commit '+n)
        drift[n]=dict(d,current_sha256=current)
    reports={};scripts={};data={}
    for n,(f,s,h) in REPORTS.items():
        require(sha(w/f)==h,'retained report '+n);r=load(w/f)
        require(r['parent_sha256']==ANCHOR and r['cc1_sha256']==p['cc1_sha256']
                and r['script_sha256']==sha(ROOT/'tools'/s)
                and not r['source_complete'] and not r['deployment_ready'],'report '+n)
        reports[n]=h;scripts['tools/'+s]=r['script_sha256'];data[n]=r
    b,c=data[MEM],data[PROD]
    inv=load(M/'PDP6-GCC-MD-INVENTORY-20261207-V252.json')
    require(inv['cc1_sha256']==p['cc1_sha256'],'inventory')
    defs={(g['code'],alt['index']):d for d in inv['definitions']
          for g in d.get('generated',[]) for alt in d.get('alternatives',[])
          if (g['code'],alt['index']) in B['SPEC']}
    require(set(defs)==set(B['SPEC']),'definition domain')
    proofs={(r['code'],r['alternative']):r for r in b['proofs']}
    require(len(proofs)==len(b['proofs'])==28 and set(proofs)==set(defs),'proof set')
    for (code,alt),d in defs.items():
        r=proofs[code,alt]
        want=canonical(B['proof'](d,alt,*B['SPEC'][code,alt]))
        require(r['id']==d['alternatives'][alt]['id'] and r['definition_sha256']==d['sha256']
                and want=={k:r[k] for k in want},'proof replay')
    rows=B['cases'](defs)
    require(len(rows)==280 and canonical(rows)==b['rows'],'printer domain')
    require(len(b['profiles'])==4 and {r['profile'] for r in b['profiles']}==PROFILES,'profile set')
    expect_words=[B['I']['V']['ins'](0o400+4*B['SPEC'][r['code'],r['alt']][0]+B['SPEC'][r['code'],r['alt']][1],
                                     r['ac'],r['y'],r['x']) for r in rows]
    guest_tasks={}
    for r in b['profiles']:
        name=r['profile'];d=w/'boolean-v256'/name
        checkfiles(d,r,[('printer.s','printer_sha256'),('probe.dobj','object_sha256'),
                         ('probe.gdb','script_sha256'),('seed.s','seed_sha256'),('gdb.log','log_sha256')])
        arch,bits=name.split('-')
        require((d/'probe.gdb').read_text()==B['script'](arch,int(bits),rows),'printer script')
        log=(d/'gdb.log').read_text()
        actual=[tuple(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
        require(actual==[(i,x['code'],x['alt'],1) for i,x in enumerate(rows)]
                and r['printer_cases']==280 and 'DONE 280\n' in log and 'exited normally' in log
                and sha(d/'plain.s')==sha(d/'seed.s'),'strict printer replay '+name)
        obj=O['object_data'](O['words'](d/'probe.dobj'))
        require(list(obj['text'])==expect_words and not obj['relocs'] and not obj['data'] and not obj['bss'],'word replay')
        lines=(d/'printer.s').read_text().splitlines();require(len(lines)==280,'printer extent')
        if arch!='pdp6':continue
        for code,alt in sorted(defs):
            group=[f for x,seq in zip(rows,lines) if (x['code'],x['alt'])==(code,alt) and x['volatile']==1
                   for f in B['vectors'](x,defs[code,alt],seq)]
            require(len(group)==125,'vector extent')
            for i in range(0,len(group),100):
                guest_tasks['%s-%d-%d-guest-%03d'%(name,code,alt,i//100)]=(name,code,alt,group[i:i+100],False)
            guest_tasks['%s-%d-%d-neg-000'%(name,code,alt)]=(name,code,alt,group[:1],True)
    require(len(b['guests'])==len(guest_tasks)==168
            and {r['cell'] for r in b['guests']}==set(guest_tasks),'guest domain')
    for r in b['guests']:
        d=w/'boolean-v256'/r['cell'];name,code,alt,group,negative=guest_tasks[r['cell']]
        require((r['profile'],r['code'],r['alternative'],r['negative'],r['checks'])==
                (name,code,alt,negative,len(group)),'guest identity')
        require((d/'oracle.s').read_text()==B['harness'](group,negative)
                and sha(d/'oracle.s')==r['source_sha256'],'guest oracle')
        objs=[d/('%d.dobj'%i) for i in range(2)]
        require([sha(o) for o in objs]==r['objects'],'guest objects')
        checkfiles(d,r,[('watch.log','watch_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256')])
        addr,expected=checked_guest(d,r,objs,{})
        require(expected==((1,1) if negative else (0,0)),'guest expectation')
        watch_result((d/'watch.log').read_text(),addr,expected)
        require(len(B['inspect'](d/'watch.log',len(group)))==r['intervals']==len(group),'RMW intervals')
    require(b['guest_runs']==336 and b['positive_checks']==14000
            and sum(r['intervals'] for r in b['guests'])==b['marked_intervals']==7056
            and b['observer_runs']==168,'memory totals')
    print('PASS 28 proofs, 1120 strict prints, 336 retained guest outcomes, 7056 intervals',flush=True)
    # The observer is a read-only instrumented build of the retained AAP.
    orig=load(M/'PDP6-GCC-PACKED-TRANSACTIONS-20261206-V202A.json')['observer']
    for tag,r in (('boolean-v256',b),('producer-v256',c)):
        ob=w/tag/'observer';model=r['observer']
        for k in ('input_sha256','generated_cpu_sha256','adapter_sha256','model_id'):
            require(model[k]==orig[k],'observer identity '+k)
        for n,h in model['input_sha256'].items():require(sha(ROOT.parent/n)==h,'observer source '+n)
        checkfiles(ob,model,[('apr-batch-core-v1.c','generated_cpu_sha256'),
                             ('batch-watch-v202.c','adapter_sha256'),('pdp6-aap-watch-v202','observer_sha256')])
    require(c['fixture_sha256']==sha(P['FIXTURE']),'producer fixture')
    expected_grid={(b,a,o) for b in (71,72) for a in ('base','pdp6') for o in ('O0','O1','O2','Os')}
    require(len(c['rows'])==16 and {(r['bits'],r['arch'],r['opt']) for r in c['rows']}==expected_grid,'producer grid')
    annotated=Counter()
    for r in c['rows']:
        d=w/'producer-v256'/r['cell'];bits,arch,opt=r['bits'],r['arch'],r['opt']
        require(r['cell']=='%d-%s-%s'%(bits,arch,opt),'producer cell')
        checkfiles(d,r,[('oracle.c','input_sha256'),('oracle.s','assembly_sha256'),('annotated.s','annotated_sha256'),
                        ('oracle.dobj','object_sha256'),('watch.log','watch_sha256'),('watch-negative.log','negative_sha256'),
                        ('guest.dxr','image_sha256'),('guest.map','map_sha256')])
        require(sha(d/'oracle.c')==c['fixture_sha256'],'fixture replay')
        raw='raw72/' if bits==72 else ''
        keys=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
        addr,expected=checked_guest(d,r,[d/'crt.dobj',d/'oracle.dobj'],{n:O['archive'](lib/n) for n in keys})
        trace=(d/'watch.log').read_text();watch_result(trace,addr,expected)
        groups=P['inspect'](trace,addr)
        require(groups==r['groups']==[[[1,0],[0,1]]]*11+[[[0,1]],[[1,0],[0,1],[1,0]],[[1,0],[1,0]]],
                'actual producer requests')
        try:P['inspect']((d/'watch-negative.log').read_text(),addr)
        except ValueError:pass
        else:raise ValueError('lost read accepted')
        text=(d/'annotated.s').read_text()
        names=re.findall(r'; \d+\t([^/\t]+)(?:/(\d+))?\t\[length = ',text)
        require(canonical(names)==r['annotations'],'annotation replay')
        annotated.update(n for n,alt in names)
    require(c['guest_runs']==32 and c['observer_runs']==16 and c['marked_intervals']==224 and c['negative_controls']==16,'producer totals')
    print('PASS 16 C configurations, 224 volatile intervals, 16 lost-read negatives',flush=True)
    ledger=copy.deepcopy(p['semantic_ledger']);by_id={r['id']:r for r in b['proofs']}
    seen=set()
    for g in ledger:
        for q in g['paths']:
            if q['id'] not in by_id:continue
            r=by_id[q['id']]
            require(q['semantic_state']=='open' and q['definition_sha256']==r['definition_sha256']
                    and q['code']==r['code'] and q['alternative']==r['alternative'],'closure path')
            seen.add(q['id'])
            q.update(semantic_state='reviewed-bounded-memory-word-rmw-equivalence',
                     semantic_report=MEM,semantic_report_sha256=reports[MEM],
                     constraints_report=MEM,constraints_report_sha256=reports[MEM],
                     supplementary_producer_report=PROD,supplementary_producer_report_sha256=reports[PROD],
                     producer_scope='bounded C access preservation; not natural B-pattern reachability')
        g['semantic_complete']=all(q['semantic_state']!='open' for q in g['paths'])
    require(seen==set(by_id),'new closures')
    states=Counter(q['semantic_state'] for g in ledger for q in g['paths'])
    require(len(ledger)==283 and states=={'reviewed-bounded-register-word-equivalence':17,
             'reviewed-bounded-memory-word-rmw-equivalence':28,'open':240}
            and sum(g['semantic_complete'] for g in ledger)==45,'ledger totals')
    expected={g['original_id']:g for g in ledger}
    def verify(gs):
        require(len(gs)==283 and len({g['original_id'] for g in gs})==283
                and {g['original_id']:g for g in gs}==expected,'ledger identity')
    verify(ledger)
    bad=copy.deepcopy(ledger)
    g=next(g for g in bad if not g['semantic_complete']);g['semantic_complete']=True
    for gs in (ledger[:-1],ledger+[ledger[0]],bad):
        try:verify(gs)
        except ValueError:pass
        else:raise ValueError('bad ledger accepted')
    d=defs[260,0]
    wrong=dict(d,source=d['source'].replace('(and:SI','(ior:SI',1))
    try:B['proof'](wrong,0,*B['SPEC'][260,0])
    except ValueError:pass
    else:raise ValueError('wrong Boolean operation accepted')
    # A bad trace can keep the final values but must not pass the
    # instruction-level RMW contract.
    trace=w/'boolean-v256'/b['guests'][0]['cell']/'watch.log'
    content=trace.read_text()
    old='WATCH202 %06o 1 1'%B['DATA']
    require(old in content,'RMW negative anchor')
    negative=w/'negative-extra-read-v256.log'
    changed=content.replace(old,('WATCH202 %06o 1 0\n'%B['DATA'])+old,1)
    if negative.exists():require(negative.read_text()==changed,'negative trace drift')
    else:negative.write_text(changed,encoding='ascii')
    try:B['inspect'](negative,b['guests'][0]['intervals'])
    except ValueError:pass
    else:raise ValueError('extra RMW read accepted')
    result=dict(p,checkpoint='v256',schema='gcc-pdp6-semantic-ledger-v256',
                parent_sha256=ANCHOR,private_work=str(w),manifest_sha256=ancestry,
                manifests=reports,report_files={n:f for n,(f,s,h) in REPORTS.items()},
                scripts_sha256=scripts,script_sha256=sha(__file__),retained_source_drift=drift,
                semantic_obligations_closed=45,semantic_current_paths_closed=45,
                static_context_review_required=238,semantic_current_paths_pending=240,
                semantic_ledger=ledger,semantic_ledger_negative_controls=5,
                semantic_bit_truth_checks=17*8+28*4,
                new_static_printer_cases=1120,new_static_positive_checks=14000,
                new_guest_runs=368,new_negative_guest_runs=112,
                new_observer_runs=184,new_marked_intervals=7280,
                natural_volatile_configurations=16,natural_volatile_negative_controls=16,
                natural_volatile_annotations=dict(annotated),
                source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 45/283 obligations; 238 groups / 240 paths open; five additional negative controls')


if __name__=='__main__':main()
