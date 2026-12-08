#!/usr/bin/env python3
"""Classify every v300 FAIL record and bind fresh repair evidence."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT/'workdir/phase-g-coverage-v300'
CC_HASH='61203e355aae2fe34b1d137d675de0dc5370b1d20ac2b24f9f9d448330ba1c3d'
ORIGINAL='dce3ec4d76faeee014eb896f778ca162a6551ea4c94b02417afbb1b2e2dc3d9d'
REPORTS={
    'replay-r3-v301.json':'04898433517839dd44fe76521ed8830e7b0269da9bcb590617300f5b1a035bd2',
    'context-v302.json':'55b129cca0bc2020e4a88b6bf2b46553c9e893d2592e6ef21fe4c98fc82f4486',
    'scalar-range-v303.json':'01011d4a2ea332cd2b6ddcfccb995d53f207920cd4e1e438f2120d2e52acfe5e',
    'archive-v301/archive-v301.json':'3e656c53ef14ae74415211cb1fb395af45441818492c5b75d83f1edf62c784f9',
}
WORD=(1<<36)-1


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
    require(sha(OLD/'results-v300.jsonl')==ORIGINAL,'original record identity')
    old=[json.loads(l) for l in (OLD/'results-v300.jsonl').read_text().splitlines()]
    require(len(old)==637 and Counter(x['status'] for x in old)=={'PASS':411,'FAIL':132,'BLOCKED':94},'extent')
    for n,h in REPORTS.items():require(sha(a.work/n)==h,'report '+n)
    r=load(a.work/'replay-r3-v301.json');c=load(a.work/'context-v302.json');s=load(a.work/'scalar-range-v303.json')
    ar=load(a.work/'archive-v301/archive-v301.json')
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';require(sha(cc)==r['cc1_sha256']==c['cc1_sha256']==s['cc1_sha256']==CC_HASH,'compiler')
    require(r['counts']=={'PASS':291} and c['counts']=={'PASS':110} and s['passed']==8,'repair outcomes')
    for rep,script in ((r,'test-gcc-pdp6-repair-v301.py'),(c,'test-gcc-pdp6-repair-context-v302.py'),(s,'test-gcc-pdp6-scalar-range-repair-v303.py')):
        require(sha(ROOT/'tools'/script)==rep['script_sha256'] and rep['original_results_sha256']==ORIGINAL,'script/input binding')
    V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
    O,C=V['O'],V['C']
    arcs={};lib=cc.parent
    for bits in (71,72):
        for arch in ('base','pdp6'):
            key=('pdp6/' if arch=='pdp6' else '')+('raw72/' if bits==72 else '')+'libgcc.a'
            arcs[key]=O['archive'](lib/key)
            if bits==71:require(sha(lib/key)==ar[arch]['new_sha256'],'archive identity')
    verified=0;links={}
    for x in r['results']:
        d=a.work/'replay-r3-v301'/x['id']
        if x['phase']=='printer':
            require(sha(d/'gdb.log')==x['log_sha256'],'printer log')
            continue
        require(sha(d/('oracle.s' if x['phase']=='range' else 'oracle.c'))==x['source_sha256'],'guest source')
        if x['phase']=='natural':require(sha(d/'oracle.s')==x['assembly_sha256'],'compiled output')
        objs=[d/('obj-%d-v300.dobj'%i) for i in range(len(x['objects']))]
        require([sha(p) for p in objs]==x['objects'],'object bytes')
        key='pdp6/'+('raw72/' if x['bits']==72 else '')+'libgcc.a'
        _,link=C['replay'](objs,{key:arcs[key]},d,(),False)
        require(link['image_sha256']==x['image_sha256'] and link['map_sha256']==x['map_sha256'],'independent linked image')
        require(len(x['models'])==2 and all(m['status']=='PASS' and m['stopped'] and m['actual']==m['expected'] and sha(d/(m['emulator']+'.log'))==m['log_sha256'] for m in x['models']),'guest results')
        links[x['id']]=link;verified+=1
    for rows,folder in ((c['rows'],'context-v302'),(s['rows'],'scalar-range-v303')):
        for x in rows:
            d=a.work/folder/(x['id'] if folder=='context-v302' else '%d-%s'%(x['bits'],x['id']))
            for n,k in (('oracle.s','source_sha256'),('guest.dxr','image_sha256'),('guest.map','map_sha256'),('aap.log','aap_log_sha256'),('simh.log','simh_log_sha256')):
                require(sha(d/n)==x[k],'artifact '+str(d/n))
            require([sha(d/('%d.dobj'%i)) for i in range(len(x['objects']))]==x['objects'],'context objects')
            verified+=1
    require(verified==406,'fresh guest groups')
    replay={x['id']:x for x in r['results']};context={x['id']:x for x in c['rows']};scalar={(x['bits'],x['id']):x for x in s['rows']}
    historical={x['id']:x for x in old};joins=[]
    imul=[x for x in old if x['phase']=='direct-scalar' and x['status']=='FAIL' and x['row']['code'] in (168,169,170,171)]
    require(len(imul)==8,'IMUL extent')
    ilog=(a.work/'replay-r3-v301/imul-rejection/gdb.log').read_text().splitlines()
    require({int(l.split()[1]) for l in ilog if l.startswith('REJECT ')}==set(range(8)),'IMUL exact rejects')
    for x in old:
        if x['status']!='FAIL':continue
        ident=x['id'];phase=x['phase'];code=x.get('row',{}).get('code')
        if phase=='direct-range' or phase=='natural-range' or (phase=='isolated-natural' and 'unsigned-wrap' in ident):
            require(replay[ident]['status']=='PASS','range replay')
            reason='repaired_unsigned_range';proof=[ident]
        elif phase=='direct-scalar' and code in (20,21):
            require(all(scalar[bits,ident]['status']=='PASS' for bits in (71,72)),'scalar range')
            reason='repaired_unsigned_range';proof=['%d-%s'%(bits,ident) for bits in (71,72)]
        elif phase=='direct-scalar' and code in (168,169,170,171):
            reason='removed_invalid_modular_imul_fold'
            proof=['imul-rejection:%d'%imul.index(x),'multiply-71-O2','multiply-72-O2']
        elif phase in ('targeted-producer','producer-archive-control','isolated-natural'):
            k=x.get('original',ident)
            require(replay[k]['status']=='PASS' and ('wide' in ident),'division replay')
            reason='repaired_native71_public_divider_result';proof=[k]
        elif phase=='direct-scalar' and code in (232,233,234,245,246,247,248):
            # Every old vector, including the failing ones, has an
            # out-of-domain mathematical count. Recheck with legal counts.
            for v in x['vectors']:
                ops=x['row']['ops'];kind,n=ops['2']
                raw=v['initial_registers'][n] if kind=='reg' else v['initial_memory'][str(n)] if kind=='mem' else n
                raw+=ops.get('3',['const',0])[1]
                count=(-raw if code in (233,234,247,248) else raw)&WORD
                require(count>=36,'defined count was present')
            proof=['count-%d-%s'%(bits,ident) for bits in (71,72)]
            require(all(context[k]['status']=='PASS' for k in proof),'legal count replay')
            reason='outside_qualified_shift_rotate_count_domain'
        elif phase=='timing-request':
            k=ident.replace('requests-','requests-r2-')
            require(historical[k]['status']=='PASS' and historical[k]['mismatches']==0,'corrected timing oracle')
            reason='corrected_historical_timing_harness';proof=[k]
        else:raise ValueError('unclassified '+ident)
        joins.append(dict(id=ident,phase=phase,code=code,classification=reason,evidence=proof))
    totals=Counter(x['classification'] for x in joins)
    require(len(joins)==132 and totals=={'repaired_unsigned_range':96,'removed_invalid_modular_imul_fold':8,'repaired_native71_public_divider_result':7,'outside_qualified_shift_rotate_count_domain':19,'corrected_historical_timing_harness':2},str(totals))
    result=dict(schema='gcc-pdp6-repair-final-v303',cc1_sha256=CC_HASH,script_sha256=sha(__file__),original_results_sha256=ORIGINAL,
                original_failed_blocks=132,original_blocked_attempts=94,original_run_complete=False,classification=dict(totals),failure_joins=joins,
                fresh_guest_groups=406,fresh_model_runs=812,range_vectors=2180,context_checks=c['positive_checks'],scalar_range_checks=2*sum(x['checks'] for x in s['rows']),
                exact_image_replays=406,links=links,reports=REPORTS,source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS',verified,'linked images,',len(joins),'failure joins',dict(totals))


if __name__=='__main__':main()
