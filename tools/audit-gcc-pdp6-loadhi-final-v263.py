#!/usr/bin/env python3
"""Consolidate the bounded loadhi access review without executing guests.

Keep the unchanged v261 qualified compiler and the private v262
candidate distinct. No full historical rebind or semantic closure.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
A=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-loadhi-context-v263.py'))
T=A['T'];sha,load,require=T['sha'],T['load'],T['require']
ANCHOR='22d42fec36e0d625a3bdf9328f643688c20895ac0843e2e7f522bd5ce7e680bb'
REPORTS={
 'context-v263.json':None,
 'context-r2-v263.json':'711d66376f7809bb772f4139a0787a30abf9f2a4704aeb78f3e3e0f6e22dd8fa',
 'context-audit-v263.json':'44a3e987fed1901d609219940a4aea15c3ef2210a08e6f82bef17574e13fe300',
 'stack-v263.json':'92a6fb90899fc1510136e2b37cfd8cb1fb2e1122088da71df0b7f683b6ffe62e',
 'stack-r2-v263.json':'d0c73fa1f16c3656194a3bbf7159a2a9e53bc1dfea02e3f25c9f43b0ceabaf27'}
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('work','audit-work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;d=a.audit_work;d.mkdir()
    require(sha(T['PARENT'])==T['ANCHOR'] and sha(w/'partial-v262.json')==ANCHOR,'ancestry')
    old=load(w/'partial-v262.json');p=load(T['PARENT'])
    for n,h in p['manifest_sha256'].items():require(sha(ROOT/'manifests'/n)==h,'ancestry '+n)
    for n,h in p['manifests'].items():require(sha(ROOT/'manifests'/n)==h,'parent report '+n)
    for n,h in old['report_sha256'].items():require(sha(w/n)==h,'v262 report '+n)
    for n,h in old['scripts_sha256'].items():require(sha(ROOT/n)==h,'v262 script '+n)
    prefix=Path(old['candidate_prefix']);cc=prefix/T['LIB']
    require(sha(cc)==old['candidate_cc1_sha256']==T['CC'] and sha(w/'build-r3-v262/gcc/cc1')==T['CC'],'frozen candidate')
    require(sha(ROOT.parent/old['changed_source'])==old['candidate_source_sha256'] and sha(w/'before-v262-pdp10.c')==old['old_source_sha256']==p['source_sha256'][old['changed_source']],'source identity')
    for n,h in p['generated'].items():require(sha(w/'build-r3-v262/gcc'/n)==h,'generated '+n)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(prefix/'bin'/n)==h,'tool '+n)
    reports={n:sha(w/n) for n in REPORTS}
    for n,h in REPORTS.items():
        if h:require(reports[n]==h,'report '+n)
    raw=load(w/'context-r2-v263.json');checked=load(w/'context-audit-v263.json')
    require(checked['original_sha256']==reports['context-r2-v263.json'] and checked['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-loadhi-context-v263.py'),'audit binding')
    require(checked['profiles']==raw['profiles'] and len(checked['guests'])==200 and not checked['errors'] and checked['request_failures']==0,'context closure')
    observer=raw['observer'];exe=w/'context-r2-v263/observer/pdp6-aap-watch-v202'
    require(sha(exe)==observer['observer_sha256'],'observer identity')
    hist=load(ROOT/'manifests/PDP6-GCC-BOOLEAN-MEMORY-20261207-V256.json')['observer']
    for k in ('input_sha256','generated_cpu_sha256','adapter_sha256','model_id'):require(observer[k]==hist[k],'historical observer '+k)
    for n,h in observer['input_sha256'].items():require(sha(ROOT.parent/n)==h,'observer input '+n)
    files=lambda u,g: all(sha(u/f)==g[k] for f,k in [('oracle.s','source_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('watch.log','watch_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')])
    for g in checked['guests']:
        u=w/'context-r2-v263'/g['cell']
        require(files(u,g) and [sha(u/('%d.dobj'%i)) for i in range(2)]==g['objects'],'context files '+g['cell'])
    # Replay only the audit parser using retained bytes. Check that the
    # exact ordered access contract detects removed/extra reads and a
    # malformed marker; this does not execute the simulator.
    g=next(x for x in checked['guests'] if not x['negative'])
    u=w/'context-r2-v263'/g['cell'];row=raw['rows'][g['row']]
    group=list(T['vectors'](row))[:g['checks']]
    original=(u/'watch.log').read_text().splitlines()
    begin=next(i for i,l in enumerate(original) if l=='WATCH202 %06o 1 1'%T['MARK'])
    read=next(i for i in range(begin+1,len(original)) if original[i].startswith('WATCH202 ') and original[i].endswith(' 1 0'))
    expected=[r['want'] for r in group]
    require(A['decode'](u/'watch.log',group,False)==expected,'retained oracle')
    for tag,lines in (('lost-read',original[:read]+original[read+1:]),
                      ('extra-read',original[:read]+[original[read]]+original[read:]),
                      ('bad-marker',original[:begin]+['WATCH202 %06o 0 1'%T['MARK']]+original[begin+1:])):
        q=d/(tag+'.log');q.write_text('\n'.join(lines)+'\n')
        try:actual=A['decode'](q,group,False)
        except Exception:continue
        require(actual!=expected,'negative accepted '+tag)
    stack=[];invalid=[];peaks=Counter();strict=0
    for report,folder,script,valid_offsets in (
        ('stack-v263.json','stack-v263','test-gcc-pdp6-loadhi-stack-v263.py',{-3,3}),
        ('stack-r2-v263.json','stack-r2-v263','test-gcc-pdp6-loadhi-stack-r2-v263.py',{-1})):
        r=load(w/report);S=runpy.run_path(str(ROOT/'tools'/script))
        require(r['parent_sha256']==T['ANCHOR'] and r['cc1_sha256']==T['CC'] and r['script_sha256']==sha(ROOT/'tools'/script),'stack report')
        require(not r['errors'] and len(r['guests'])==r['planned_guests']==r['completed_guests'] and r['observer_sha256']==sha(exe),'stack extent')
        require(r['rows']==S['cases'](),'stack row domain')
        for pr in r['profiles']:
            f=w/folder/pr['profile']
            require(sha(f/'probe.gdb')==pr['script_sha256'] and sha(f/'gdb.log')==pr['log_sha256'] and not pr['rejects'],'stack printer')
            for k,h in pr['sequences'].items():
                require(sha(f/('seq-%03d.s'%int(k)))==h,'stack printer bytes')
                if r['rows'][int(k)]['disp'] in valid_offsets:strict+=1
        for g in r['guests']:
            c=r['rows'][g['row']];u=w/folder/g['cell'];off=c['disp']
            require(files(u,g) and [sha(u/('%d.dobj'%i)) for i in range(2)]==g['objects'],'stack files '+g['cell'])
            if off not in valid_offsets:
                require(off==0 and g['status']!='pass','invalid test scope')
                invalid.append(dict(report=report,cell=g['cell'],status=g['status'],reason='PLUS(SP,0) folded to register-held pointer, not a pointer slot'))
                continue
            require(g['status']=='pass','valid stack failure')
            i=int(g['cell'].split('-')[3]);vv=list(S['vectors'](c));group=vv[:1] if g['negative'] else vv[i*24:i*24+24]
            seq=(w/folder/g['profile']/('seq-%03d.s'%g['row'])).read_text()
            require((u/'oracle.s').read_text()==S['harness'](seq,group,g['negative']),'stack source')
            addr,link=T['C']['replay']([u/'0.dobj',u/'1.dobj'],{},u,(),False)
            require(all(g[k]==v for k,v in link.items()),'stack image replay')
            T['guest'](None,u,addr,None,tuple(g['expected']),True)
            req=S['inspect'](u/'watch.log',group,g['negative'])
            require(req==g['requests'],'stack requests')
            for z in req:peaks[(z['size'],z['peak'],tuple(z['writes']),z['stack_requests'])]+=1
            stack.append(dict(report=report,displacement=off,**g))
    require(len(stack)==72 and len(invalid)==24 and strict==96,'stack domain')
    guests=checked['guests']+stack
    positive=2*sum(g['checks'] for g in guests if not g['negative'])
    negative=2*sum(g['negative'] for g in guests)
    intervals=sum(g['checks'] for g in guests)
    require((positive,negative,intervals)==(7144,136,3640),'final counts')
    scripts={str(q.relative_to(ROOT)):sha(q) for q in sorted((ROOT/'tools').glob('*loadhi*v263.py'))}
    require(len(scripts)==8,'script domain')
    result=dict(schema='gcc-pdp6-loadhi-bounded-review-v263',parent_sha256=T['ANCHOR'],
                partial_v262_sha256=ANCHOR,cc1_sha256=T['CC'],qualified_compiler_sha256=p['cc1_sha256'],
                candidate_source_sha256=old['candidate_source_sha256'],candidate_prefix=str(prefix),private_work=str(w),
                script_sha256=sha(__file__),scripts_sha256=scripts,report_sha256=reports,
                strict_accepted=176+strict,strict_rejected=16,strict_out_of_domain=32,
                valid_guest_cells=len(guests),valid_guest_runs=2*len(guests),positive_checks=positive,
                negative_guest_runs=negative,marked_intervals=intervals,invalid_guest_cells=invalid,
                stack_access_counts=[dict(size=k[0],peak=k[1],writes=list(k[2]),requests=k[3],intervals=v) for k,v in sorted(peaks.items())],
                trace_negative_controls=3,constant_logical_pointer_pending=True,
                movhi_subreg_producer_pending=True,dependency_scoped_rebind_pending=True,
                new_semantic_closures=0,qualification_complete=False,source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',len(guests),'valid guest cells;',positive,'positive checks;',intervals,'request intervals; 24 invalid synthetic cells excluded')
if __name__=='__main__':main()
