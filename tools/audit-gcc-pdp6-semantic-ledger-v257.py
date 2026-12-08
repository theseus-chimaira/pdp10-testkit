#!/usr/bin/env python3
"""Close bounded Boolean/halfword word semantics and retained raw72 XOR.

Replay source-derived proofs, printer/guest inputs, independently linked
images and exact request traces. The old XOR repair is a reused witness,
not another new simulator execution. General lowering/timing stay open.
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
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-boolean-halfword-v257.py'))
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-halfword-requests-v257.py'))
A=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-semantic-ledger-v256.py'))
X=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-xordisi-overlap-v252.py'))
Y=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-xordisi-target-v252.py'))
sha,load,require=V['sha'],V['load'],V['require']
checkfiles,checked_guest,watch_result,canonical=(A[k] for k in ('checkfiles','checked_guest','watch_result','canonical'))
PARENT,ANCHOR,LIB=V['PARENT'],V['ANCHOR'],V['LIB']
MEM='PDP6-GCC-BOOLEAN-HALFWORD-20261207-V257.json'
REQ='PDP6-GCC-HALFWORD-REQUESTS-20261207-V257.json'
XOR='PDP6-GCC-XORDISI-OVERLAP-20261207-V252.json'
TARGET='PDP6-GCC-XORDISI-TARGET-20261207-V252.json'
REPORTS={
    MEM:('halfword-v257.json','test-gcc-pdp6-boolean-halfword-v257.py',
         '3da6bba5682c0c2aa7d10abab8ca3ba97cfb15e9a9b9af40420bf22af58938ed'),
    REQ:('requests-v257.json','test-gcc-pdp6-halfword-requests-v257.py',
         '3d561dbb43f50978ff9eb855a4c3227339fb2470bfa58cbeed82a131d7c2429b')}


def xor_rebind(p,inv,prefix):
    """Replicated 36-bit mask has disjoint halves, no cross-word carry."""
    r=load(M/XOR);q=load(M/TARGET)
    for n,z,s in ((XOR,r,'test-gcc-pdp6-xordisi-overlap-v252.py'),
                  (TARGET,q,'audit-gcc-pdp6-xordisi-target-v252.py')):
        require(sha(M/n)==p['manifest_sha256'][n] and z['cc1_sha256']==p['cc1_sha256']
                and z['script_sha256']==sha(ROOT/'tools'/s),'retained XOR report '+n)
    d=next(d for d in inv['definitions'] if any(g['code']==274 for g in d.get('generated',[])))
    expected=V['MD']['parse']('''
    (define_insn "xordisi3"
      [(set (match_operand:DI 0 "register_operand" "=&r")
            (xor:DI (match_operand:DI 1 "register_operand" "0")
              (plus:DI (ashift:DI
                (zero_extend:DI (match_operand:SI 2 "register_operand" "r"))
                (const_int 36)) (zero_extend:DI (match_dup 2)))))]
      "!TARGET_71BIT"
      "xor %0,%2\\;xor %Z0,%2"
      [(set_attr "length" "2")])
    ''')
    require(V['MD']['parse'](d['source'])==expected,'raw72 exact RTL, constraints and template')
    # 2^36*m+m places m in the two disjoint word fields, 0<=m<2^36.
    # With earlyclobber the same original mask is consumed twice.
    # The independent bit table covers both output words.
    checks=[]
    for word in ('high','low'):
        for a in (0,1):
            for m in (0,1):
                checks.append([word,a,m,a^m])
    w=prefix.parent/'overlap-v252';current=0;rejected=0;accepted=0
    for z in r['profiles']:
        name=z['profile'];tag,arch,bits=name.split('-')
        u=w/name
        checkfiles(u,z,[('printer.s','printer_sha256'),('probe.gdb','script_sha256'),('seed.s','seed_sha256')])
        log=(u/'gdb.log').read_text()
        observed=[list(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
        require(observed==z['observed'] and 'DONE 6\n' in log and 'exited normally' in log
                and (u/'probe.gdb').read_text()==X['script'](arch,int(bits))
                and sha(u/'plain.s')==sha(u/'seed.s'),'retained strict XOR')
        words=[]
        for (ac,mask),(ra,rm,code,ok) in zip(X['PLACEMENTS'],observed):
            require((ac,mask)==(ra,rm),'XOR placement')
            if tag=='new':
                current+=1
                valid=bits=='72' and mask not in (ac,ac+1)
                require(bool(ok)==valid and (code==274)==(bits=='72'),'XOR guard/overlap')
                accepted+=int(valid);rejected+=int(not valid)
            if ok:words.extend(X['V']['ins'](0o430,reg,mask) for reg in (ac,ac+1))
        if words:
            require(sha(u/'probe.dobj')==z['object_sha256'],'XOR printer object')
            obj=X['O']['object_data'](X['O']['words'](u/'probe.dobj'))
            require(list(obj['text'])==words and not obj['relocs'] and not obj['data'] and not obj['bss'],'XOR words')
        else:require(not z['object_sha256'] and not (u/'printer.s').read_text(),'excluded XOR')
    require((current,accepted,rejected)==(24,4,20),'retained current controls')
    for g in r['guests']:
        u=w/g['cell'];objs=[u/('%d.dobj'%i) for i in range(2)]
        require(sha(u/'oracle.s')==g['source_sha256'] and [sha(o) for o in objs]==g['objects'],'XOR guest inputs')
        checked_guest(u,g,objs,{})
    target=prefix.parent/'target-r2-v252'
    require(sha(target/'xor-shift-v252.c')==q['source_sha256'] and
            (target/'xor-shift-v252.c').read_text()==Y['SOURCE'] and
            q['regression_sha256']==sha(M/XOR),'XOR target identity')
    count=0
    for z in q['rows']:
        s=target/('new-%s-%s.s'%(z['arch'],z['opt']));old=target/('old-%s-%s.s'%(z['arch'],z['opt']))
        require(sha(s)==sha(old)==z['assembly_sha256'],'XOR natural artifact')
        matches=re.findall(r'^\s*xor ([0-7]+),([0-7]+)\s*;[^\n]*\bxordisi3\b[^\n]*\n\s*xor ([0-7]+),([0-7]+)',s.read_text(),re.M)
        require(len(matches)==z['occurrences']==2,'XOR target occurrences')
        for ac,m,lo,m2 in matches:
            require(int(lo,8)==int(ac,8)+1 and m==m2 and int(m,8) not in (int(ac,8),int(lo,8)),'natural disjoint mask')
        count+=len(matches)
    require(count==12 and len(q['rows'])==6,'XOR natural grid')
    return dict(id=d['alternatives'][0]['id'],code=274,alternative=0,
                definition_sha256=d['sha256'],truth_table=checks,
                current_strict_cases=current,accepted=accepted,rejected=rejected,
                retained_guest_runs=24,retained_natural_occurrences=count,
                overlap_report=XOR,overlap_sha256=sha(M/XOR),
                target_report=TARGET,target_sha256=sha(M/TARGET))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();w=a.work
    require(sha(PARENT)==ANCHOR,'v256 anchor');p=load(PARENT)
    ancestry=dict(p['manifest_sha256'],**p['manifests'])
    for n,h in ancestry.items():require(sha(M/n)==h,'ancestry '+n)
    ancestry[PARENT.name]=ANCHOR
    require(p['static_candidate_coverage_complete'] and p['static_context_review_required']==238
            and p['semantic_current_paths_pending']==240 and p['semantic_obligations_closed']==45,'parent scope')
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
        require(sha(w/f)==h,'report '+n);r=load(w/f)
        require(r['parent_sha256']==ANCHOR and r['cc1_sha256']==p['cc1_sha256']
                and r['script_sha256']==sha(ROOT/'tools'/s)
                and not r['source_complete'] and not r['deployment_ready'],'report '+n)
        reports[n]=h;scripts['tools/'+s]=r['script_sha256'];data[n]=r
    b,c=data[MEM],data[REQ]
    inv=load(M/'PDP6-GCC-MD-INVENTORY-20261207-V252.json')
    require(inv['cc1_sha256']==p['cc1_sha256'],'inventory')
    defs={(g['code'],alt['index']):d for d in inv['definitions']
          for g in d.get('generated',[]) for alt in d.get('alternatives',[])
          if (g['code'],alt['index']) in V['SPEC']}
    require(set(defs)==set(V['SPEC']),'definition domain')
    proofs={(r['code'],r['alternative']):r for r in b['proofs']}
    require(len(proofs)==len(b['proofs'])==30 and set(proofs)==set(defs),'proof set')
    for (code,alt),d in defs.items():
        r=proofs[code,alt];want=canonical(V['prove'](d,code,alt))
        require(r['id']==d['alternatives'][alt]['id'] and r['definition_sha256']==d['sha256']
                and want=={k:r[k] for k in want},'proof replay')
    require(sum(r['checks'] for r in b['proofs'])==2814,'bit totals')
    rows=V['cases'](defs)
    require(len(rows)==274 and canonical(rows)==b['rows'],'printer domain')
    require(len(b['profiles'])==4 and {r['profile'] for r in b['profiles']}==A['PROFILES'],'profile domain')
    words=[V['I']['V']['ins'](r['op'],r['a'],r['y'],r['x']) for r in rows]
    guest_tasks={};request_tasks={}
    for r in b['profiles']:
        name=r['profile'];d=w/'halfword-r4-v257'/name;arch,bits=name.split('-')
        checkfiles(d,r,[('printer.s','printer_sha256'),('probe.dobj','object_sha256'),
                         ('probe.gdb','script_sha256'),('seed.s','seed_sha256'),('gdb.log','log_sha256')])
        require((d/'probe.gdb').read_text()==V['script'](arch,int(bits),rows),'printer script')
        log=(d/'gdb.log').read_text()
        actual=[tuple(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
        require(actual==[(i,x['code'],x['alt'],1) for i,x in enumerate(rows)]
                and r['printer_cases']==274 and 'DONE 274\n' in log and 'exited normally' in log
                and sha(d/'plain.s')==sha(d/'seed.s'),'strict printer replay '+name)
        obj=V['O']['object_data'](V['O']['words'](d/'probe.dobj'))
        require(list(obj['text'])==words and not obj['relocs'] and not obj['data'] and not obj['bss'],'word replay')
        lines=(d/'printer.s').read_text().splitlines();require(len(lines)==274,'printer extent')
        require(c['printer_sha256'][name]==r['printer_sha256'],'observer printer identity')
        group,want,ids=T['groups_for'](defs,rows,lines)
        require(len(group)==len(want)==len(ids)==172,'request extent')
        for i in range(0,len(group),90):
            request_tasks['%s-%03d'%(name,i//90)]=(name,group[i:i+90],want[i:i+90],ids[i:i+90])
        if arch!='pdp6':continue
        for code,alt in sorted(defs):
            group=[f for x,seq in zip(rows,lines) if (x['code'],x['alt'])==(code,alt)
                   and (x['shape']!='mem' or x['volatile']==1)
                   for f in V['vectors'](x,defs[code,alt],seq)]
            for i in range(0,len(group),100):
                guest_tasks['%s-%d-%d-guest-%03d'%(name,code,alt,i//100)]=(name,code,alt,group[i:i+100],False)
            guest_tasks['%s-%d-%d-neg-000'%(name,code,alt)]=(name,code,alt,group[:1],True)
    require(len(b['guests'])==len(guest_tasks)==224
            and {r['cell'] for r in b['guests']}==set(guest_tasks),'guest domain')
    for r in b['guests']:
        d=w/'halfword-r4-v257'/r['cell'];name,code,alt,group,negative=guest_tasks[r['cell']]
        require((r['profile'],r['code'],r['alternative'],r['negative'],r['checks'])==
                (name,code,alt,negative,len(group)),'guest identity')
        require((d/'oracle.s').read_text()==V['harness'](group,negative)
                and sha(d/'oracle.s')==r['source_sha256'],'guest oracle')
        objs=[d/('%d.dobj'%i) for i in range(2)]
        require([sha(o) for o in objs]==r['objects'],'guest objects')
        checkfiles(d,r,[('guest.dxr','image_sha256'),('guest.map','map_sha256')])
        addr,expected=checked_guest(d,r,objs,{})
        require(expected==((1,1) if negative else (0,0)),'guest expectation')
    require(b['guest_runs']==448 and b['positive_checks']==27072
            and sum(r['negative'] for r in b['guests'])==60,'guest totals')
    print('PASS 30 word proofs, 1096 strict prints and 448 guest outcomes',flush=True)
    ob=w/'requests-v257'/'observer';model=c['observer']
    orig=load(M/'PDP6-GCC-PACKED-TRANSACTIONS-20261206-V202A.json')['observer']
    for k in ('input_sha256','generated_cpu_sha256','adapter_sha256','model_id'):
        require(model[k]==orig[k],'observer identity '+k)
    for n,h in model['input_sha256'].items():require(sha(ROOT.parent/n)==h,'observer source '+n)
    checkfiles(ob,model,[('apr-batch-core-v1.c','generated_cpu_sha256'),
                         ('batch-watch-v202.c','adapter_sha256'),('pdp6-aap-watch-v202','observer_sha256')])
    require(len(c['guests'])==len(request_tasks)==8 and {r['cell'] for r in c['guests']}==set(request_tasks),'request set')
    request_counts=Counter()
    for r in c['guests']:
        d=w/'requests-v257'/r['cell'];name,group,want,ids=request_tasks[r['cell']]
        require(r['profile']==name and r['ids']==ids and r['groups']==want,'request cases')
        require((d/'oracle.s').read_text()==T['harness'](group) and sha(d/'oracle.s')==r['source_sha256'],'request oracle')
        objs=[d/('%d.dobj'%i) for i in range(2)]
        require([sha(o) for o in objs]==r['objects'],'request objects')
        checkfiles(d,r,[('guest.dxr','image_sha256'),('guest.map','map_sha256'),
                         ('watch.log','watch_sha256'),('watch-negative.log','negative_sha256')])
        addr,expected=checked_guest(d,r,objs,{})
        watch_result((d/'watch.log').read_text(),addr,expected)
        groups=T['inspect'](d/'watch.log',want)
        request_counts.update(tuple(g[0][1:]) for g in groups)
        try:T['inspect'](d/'watch-negative.log',want)
        except ValueError:pass
        else:raise ValueError('extra read accepted')
    require(request_counts=={(1,0):320,(1,1):368}
            and c['marked_intervals']==688 and c['guest_runs']==16
            and c['observer_runs']==c['negative_controls']==8,'request totals')
    print('PASS 688 marked requests, 16 guest outcomes and eight extra-read controls',flush=True)
    xor=xor_rebind(p,inv,prefix)
    print('PASS retained v252 XOR repair and 12 natural disjoint pairs',flush=True)
    ledger=copy.deepcopy(p['semantic_ledger']);by_id={r['id']:r for r in b['proofs']}
    by_id[xor['id']]=xor;seen=set();memory_ids={defs[code,alt]['alternatives'][alt]['id']
            for code,alt in defs if any(x['code']==code and x['alt']==alt and x['shape']=='mem' for x in rows)}
    for g in ledger:
        for q in g['paths']:
            if q['id'] not in by_id:continue
            r=by_id[q['id']]
            require(q['semantic_state']=='open' and q['definition_sha256']==r['definition_sha256']
                    and q['code']==r['code'] and q['alternative']==r['alternative'],'closure path')
            seen.add(q['id'])
            if q['code']==274:
                q.update(semantic_state='reviewed-bounded-raw72-xor-sequence',
                         semantic_report=XOR,semantic_report_sha256=xor['overlap_sha256'],
                         constraints_report=XOR,constraints_report_sha256=xor['overlap_sha256'],
                         supplementary_producer_report=TARGET,supplementary_producer_report_sha256=xor['target_sha256'])
            else:
                q.update(semantic_state='reviewed-bounded-boolean-halfword-word-equivalence',
                         semantic_report=MEM,semantic_report_sha256=reports[MEM],
                         constraints_report=MEM,constraints_report_sha256=reports[MEM])
                if q['id'] in memory_ids:
                    q.update(supplementary_requests_report=REQ,supplementary_requests_report_sha256=reports[REQ])
        g['semantic_complete']=all(q['semantic_state']!='open' for q in g['paths'])
    require(seen==set(by_id),'new closures')
    states=Counter(q['semantic_state'] for g in ledger for q in g['paths'])
    require(len(ledger)==283 and states=={'reviewed-bounded-register-word-equivalence':17,
             'reviewed-bounded-memory-word-rmw-equivalence':28,
             'reviewed-bounded-boolean-halfword-word-equivalence':30,
             'reviewed-bounded-raw72-xor-sequence':1,'open':209}
            and sum(g['semantic_complete'] for g in ledger)==76,'ledger totals')
    require(not any(254<=q['code']<=307 and q['semantic_state']=='open' for g in ledger for q in g['paths']),'Boolean domain remains open')
    expected={g['original_id']:g for g in ledger}
    def verify(gs):
        require(len(gs)==283 and len({g['original_id'] for g in gs})==283
                and {g['original_id']:g for g in gs}==expected,'ledger identity')
    verify(ledger)
    bad=copy.deepcopy(ledger)
    next(g for g in bad if not g['semantic_complete'])['semantic_complete']=True
    for gs in (ledger[:-1],ledger+[ledger[0]],bad):
        try:verify(gs)
        except ValueError:pass
        else:raise ValueError('bad ledger accepted')
    for code,alt,old,new in ((65,1,'ashiftrt:SI','lshiftrt:SI'),(55,0,'(const_int 0)','(const_int 18)')):
        d=defs[code,alt];wrong=dict(d,source=d['source'].replace(old,new,1))
        try:V['prove'](wrong,code,alt)
        except ValueError:pass
        else:raise ValueError('wrong halfword operation accepted')
    result=dict(p,checkpoint='v257',schema='gcc-pdp6-semantic-ledger-v257',
                parent_sha256=ANCHOR,private_work=str(w),manifest_sha256=ancestry,
                manifests=reports,report_files={n:f for n,(f,s,h) in REPORTS.items()},
                scripts_sha256=scripts,script_sha256=sha(__file__),retained_source_drift=drift,
                semantic_obligations_closed=76,semantic_current_paths_closed=76,
                static_context_review_required=207,semantic_current_paths_pending=209,
                semantic_ledger=ledger,semantic_ledger_negative_controls=5,
                semantic_bit_truth_checks=p['semantic_bit_truth_checks']+2814+8,
                new_static_printer_cases=1096,new_static_positive_checks=27072,
                new_guest_runs=464,new_negative_guest_runs=120,
                new_observer_runs=8,new_marked_intervals=688,
                new_request_positive_checks=1376,request_negative_controls=8,
                request_counts={'read_only':320,'read_write':368},
                retained_raw72_xor_proof=xor,boolean_obligation_domain_complete=True,
                source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 76/283 obligations; 207 groups / 209 paths open; five additional negatives')


if __name__=='__main__':main()
