#!/usr/bin/env python3
"""Bind fresh narrow-memory printer and guest results to original G2 roots."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT='ff61441e0c74eed65d719a1082c19e5930b5206e44feef8cc1abf8649901c704'
BASE='58bbaf9d6f84129c8e7b9ce0414471fcd946331973f5c2528f6e043d9513cb28'
SPECS=(
    (274,'LOADHI-LENGTH','new-v274','loadhi-length-v274','loadhi-length-v274'),
    (274,'LOADHI-LENGTH','native-address-v274','loadhi-native-address-v274','loadhi-native-address-length-v274'),
    (275,'SIGNED-STOREHI','new-v275','signed-storehi-length-v275','signed-storehi-length-v275'),
    (276,'NATIVE-REG','new-v276','native-reg-length-v276','native-reg-length-v276'),
    (277,'BYTE-MEMORY','new-v277','byte-memory-length-v277','byte-memory-length-v277'),
)
EXEC=(
    (275,'signed-storehi-exec-v297','signed-storehi-length-v275'),
    (276,'native-reg-exec-v276','native-reg-length-v276'),
    (277,'byte-memory-exec-v277','byte-memory-length-v277'),
)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args()
    p=M/'PDP6-GCC-STATIC-TAIL-REBIND-20261207-V296.json'
    b=M/'PDP6-GCC-BYTE-MEMORY-BOUNDED-20261207-V277.json'
    require(sha(p)==PARENT and sha(b)==BASE,'parent')
    parent=load(p);base=load(b)
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc)==parent['cc1_sha256'],'compiler')
    prior=M/'PDP6-GCC-STATIC-SOURCE-REBIND-20261207-V295.json'
    require(sha(prior)==parent['parent_sha256'],'source parent')
    q=load(prior);source=Path(q['private_work'])/'source-v295.json'
    require(sha(source)==q['reports'][source.name],'source obligations')
    obligations=[r for r in load(source)['obligations'] if r['kind'].startswith('dynamic')]
    require(len(obligations)==121,'original dynamic domain')
    manifests={277:base}
    for v,tag in ((276,'NATIVE-REG'),(275,'SIGNED-STOREHI'),(274,'LOADHI-LENGTH')):
        p=M/('PDP6-GCC-%s-BOUNDED-20261207-V%d.json'%(tag,v))
        require(sha(p)==manifests[v+1]['parent_sha256'],'historical lineage '+str(v))
        manifests[v]=load(p)
    counts=Counter();rejected=0;reports={};joins={}
    for v,tag,oldname,newname,scriptname in SPECS:
        old=Path(manifests[v]['private_work'])/oldname
        oldreport=old.with_suffix('.json')
        require(sha(oldreport)==manifests[v]['report_sha256'][oldreport.name],'old report')
        x=load(oldreport)
        d=a.work/(newname+'-v297');n=d.with_suffix('.json');y=load(n)
        require(y['cc1_sha256']==sha(cc) and not y['errors'] and not y['deviations'],'current report')
        require(y['script_sha256']==x['script_sha256']==sha(ROOT/'tools'/('test-gcc-pdp6-'+scriptname+'.py')),'script identity')
        require(x['rows']==y['rows'] and x['cases']==y['cases'] and x['rejected']==y['rejected'],'matrix extent')
        xp={r['profile']:r for r in x['profiles']};yp={r['profile']:r for r in y['profiles']}
        require(len(xp)==len(yp)==4 and set(xp)==set(yp),'profiles')
        for k,r in yp.items():
            z=xp[k]
            for f,h in (('probe.gdb','script_sha256'),('seed.s','seed_sha256')):
                require(sha(d/k/f)==r[h]==z[h]==sha(old/k/f),'profile input')
            require(sha(d/k/'gdb.log')==r['log_sha256'],'current log')
            require(r['results']==z['results'] and r['rejected']==z['rejected'],'sequence and rejection identity')
            for item in r['results']:
                f='seq-%03d.s'%item['index']
                require(sha(d/k/f)==item['sequence_sha256']==sha(old/k/f),'printed sequence')
                require(item['length']==item['emitted'],'length')
                counts[item['code']]+=1
            rejected+=len(r['rejected'])
        reports[n.name]=sha(n)
        for k in {r['code'] for p in y['profiles'] for r in p['results']}:
            joins.setdefault(k,[]).append(n.name)
    require(sum(counts.values())==2256 and rejected==64,'aggregate')
    fresh=Counter()
    for v,name,printer in EXEC:
        n=a.work/(name+'-run-v297.json');d=n.with_suffix('');r=load(n)
        old=Path(manifests[v]['private_work'])/('exec-v%d.json'%v)
        require(sha(old)==manifests[v]['report_sha256'][old.name],'old execution')
        o=load(old)
        require(r['cc1_sha256']==sha(cc) and r['printer_sha256']==reports[printer+'-v297.json'],'current execution identity')
        require(r['script_sha256']==sha(ROOT/'tools'/('test-gcc-pdp6-'+name+'.py')),'execution script')
        require(not r['errors'] and r['completed_cells']==r['planned_cells']==o['completed_cells'],'guest extent')
        require(r['positive_checks']==o['positive_checks'] and r['negative_runs']==o['negative_runs'],'guest check counts')
        oldrows={t['cell']:t for t in o['rows']}
        for t in r['rows']:
            z=oldrows[t['cell']]
            for f,h in (('oracle.s','source_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):
                require(sha(d/t['cell']/f)==t[h],'current guest artifact')
                if h not in ('aap_log_sha256','simh_log_sha256'):
                    require(t[h]==z[h],'guest image/source delta')
            require([sha(d/t['cell']/('%d.dobj'%i)) for i in range(len(t['objects']))]==t['objects']==z['objects'],'guest objects')
        reports[n.name]=sha(n)
        fresh.update(groups=r['completed_cells'],runs=2*r['completed_cells'],
                     positive_checks=r['positive_checks'],negative_runs=r['negative_runs'])
    require(fresh=={'groups':52,'runs':104,'positive_checks':3576,'negative_runs':20},'execution totals')
    residual={r['current_code']:r for r in base['bounded_dynamic_reviews']}
    require(set(residual)==set(counts),'13 historical roots')
    for r in obligations:
        if r['kind']=='dynamic-residual':
            code=r['current_codes'][0]
            require(code in residual and residual[code]['original_id']==r['old_id'],'root identity')
            r.update(current_bounded_printer_rebind=True,printer_observations=counts[code],
                     current_reports=joins[code],residual=residual[code]['residual'])
        else:r.update(current_bounded_printer_rebind=False)
        require(not r['qualification_complete'],'no implicit closure')
    result=dict(schema='gcc-pdp6-dynamic-rebind-v297',parent_sha256=PARENT,
                cc1_sha256=sha(cc),script_sha256=sha(__file__),source_obligations_sha256=sha(source),
                reports=reports,obligations=obligations,counts=dict(counts),
                strict_cases=2256,rejected_cases=64,root_rebind_count=13,
                original_unreviewed_roots=108,fresh_execution=dict(fresh),
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 13 roots, 2256 exact sequences, 64 rejects, 104 fresh model outcomes')


if __name__=='__main__':main()
