#!/usr/bin/env python3
"""Join all current V531 producer events to V489 with source-site remap.

Reuse the exact natural-root cost ledger only for identical encoded
objects and frozen linker/runtime/model identities. No new timing
estimates or semantic qualification flags are synthesized.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-current-family-index-v548.py'))
sha,read,require=V['sha'],V['read'],V['require']
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p,w=arg.prefix.resolve(),arg.work.resolve()
    dep,sys,old,closure,prod,origin,v322,v321=[read(M/n,h) for n,h in V['ANCHORS'].items()]
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';ccsha=dep['compiler_sha256']
    def bind():
        require(sha(cc)==ccsha,'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'installed '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
    bind()
    def report(parent,n):
        r=parent['reports'][n];return read(Path(r['path']),r['sha256'])
    a=read(w/'index-v548.json')
    require(a['candidate_cc1_sha256']==ccsha and len(a['rows'])==508,'index')
    require(a['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-current-family-index-v548.py'),'index script')
    hist=[report(prod,'producer-v521'),report(old,'producer-v502')]
    prior=report(dep,'acceptance-v535')
    current=read(w/'producer-v539.json','89bb3732c1e66c0905f90a630fd42adb3a68be95b794195a56dc9d1329542643')
    require(current['candidate_cc1_sha256']==ccsha and current['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-producer-replay-v539.py'),'producer')
    require(current['summary']['cells']==924 and len(current['rows'])==924,'producer extent')
    m0={tuple(a):tuple(b) for a,b in hist[0]['site_maps']}
    require(m0=={tuple(a):tuple(b) for a,b in hist[1]['site_maps']},'prior site mapping')
    m1={tuple(a):tuple(b) for a,b in current['site_maps']}
    require(set(m0)==set(m1),'source site domain')
    remap={m0[k]:m1[k] for k in m0};require(len(remap)==len(m0),'source site injective')
    srcdir=Path(dep['source_patch']['path']).parent
    olddir=Path.home()/'tmp/gcc-phase-g-reload-repair-v483.I8GulIQh'
    site_sources={}
    for (fn,site),(newfn,newsite) in sorted(remap.items()):
        require(fn==newfn,'caller')
        name,line=site.split(':');name1,line1=newsite.split(':');require(name==name1,'site file')
        before=olddir/('source-v489/gcc/config/pdp10/pdp10.c' if name=='pdp10.c' else 'build-v489/gcc/'+name)
        after=srcdir/('source-v531/gcc/config/pdp10/pdp10.c' if name=='pdp10.c' else 'build-v531/gcc/'+name)
        b=before.read_text().splitlines();c=after.read_text().splitlines()
        require(b[int(line)-1]==c[int(line1)-1],'source statement '+site)
        site_sources[newfn,newsite]=dict(old_site=site,new_site=newsite,source_sha256=sha(after),statement=c[int(line1)-1].strip())
    prev={r['cell']:r for x in hist for r in x['rows']}
    require(len(prev)==924,'previous producer extent')
    def events(rows,mapped):
        out=Counter()
        for r in rows:
            x=dict(r);n=x.pop('count')
            if mapped:x['caller'],x['site']=remap[x['caller'],x['site']]
            require((x['caller'],x['site']) in site_sources,'unbound producer site')
            out[json.dumps(x,sort_keys=True)]+=n
        return out
    totals=Counter();changed=[];cells={}
    for r in current['rows']:
        n=r['cell'];q=prev[n];d=w/'producer-v539'/n
        require(r['status']==q['status']=='PASS_OBSERVED','producer result')
        for f,k in [('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('annotated.s','annotation_sha256'),('annotated.dobj','object_sha256'),('trace.log','trace_log_sha256'),('command.json','command_sha256')]:
            require(sha(d/f)==r[k],'current artifact '+f)
        for k in ('source_sha256','object_sha256','assembly_sha256','annotation_counts','annotation_records','late_rows','split_rows'):
            require(r[k]==q[k],'producer delta '+n+' '+k)
        require(events(q['trace_rows'],True)==events(r['trace_rows'],False),'derived delta '+n)
        require((q['scalar_rows'] is None)==(r['scalar_rows'] is None),'scalar domain')
        if r['scalar_rows'] is not None:
            require(events(q['scalar_rows'],True)==events(r['scalar_rows'],False),'scalar delta '+n)
            totals['scalar_profiles']+=1
        totals.update(annotations=r['annotation_records'],derived=sum(z['count'] for z in r['trace_rows']),scalar=sum(z['count'] for z in r['scalar_rows'] or []),late=sum(z[1] for z in r['late_rows']),split=len(r['split_rows']))
        cells[n]=dict(report='producer-v539',cell=n,object_sha256=r['object_sha256'],trace_sha256=r['trace_log_sha256'],annotation_records=r['annotation_records'])
        if r['root_changed']:changed.append(n)
    require(totals=={'annotations':703420,'derived':13568,'scalar':1404,'late':297224,'split':0,'scalar_profiles':376},'producer totals '+str(totals))
    require(len(site_sources)==23 and len(changed)==16,'site extent')
    # Preserve the frozen ordinary linked cost domain; the producer
    # audit proves identical root objects, not physical timing.
    price=report(closure,'price-v511')
    require(len(price['joins'])==68 and prior['natural_root_unjoined_words']==prior['natural_root_unjoined_instances']==0,'prior exact cost joins')
    cp=Path(dep['corpus']['corpus-v534']['path'])
    require(sha(cp)==dep['corpus']['corpus-v534']['sha256'],'current corpus')
    roots={r['cell']:r for r in map(json.loads,cp.read_text().splitlines()) if r['domain']=='natural'}
    require(set(roots)==set(cells),'root domain')
    for n,r in roots.items():require(sha(Path(r['assembly']))==r['new_sha256']==prev[n]['assembly_sha256'],'ordinary assembly identity')
    a.update(schema='gcc-pdp6-current-producer-join-v549',producer_current_rows=cells,producer_profiles=924,producer_current_source_sites=[dict(caller=k[0],site=k[1],**v) for k,v in sorted(site_sources.items())],v531_producer_report=dict(path=str(w/'producer-v539.json'),sha256=sha(w/'producer-v539.json')),v531_producer_counts=dict(totals),v531_producer_delta_cells=0,v531_natural_cost_rebind=dict(scope='identical 924 natural root objects, frozen runtime/tool/model identity; V520 exact encoded word ledger retained; no new model timing',forms=prior['natural_root_cost_forms'],instruction_instances=prior['natural_root_cost_instances'],resident_words=prior['resident_words'],aap_steps=prior['aap_steps'],unjoined_words=0,unjoined_instances=0),remaining_historical_intermediate_producer_profiles=0,full_context_complete=False,qualification_complete=False,release_ready=False,script_sha256=sha(__file__))
    bind()
    with arg.output.open('x') as out:json.dump(a,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 924 producer profiles, zero current deltas,',dict(totals),'sites',len(site_sources),'natural cost forms',prior['natural_root_cost_forms'],flush=True)
if __name__=='__main__':main()
