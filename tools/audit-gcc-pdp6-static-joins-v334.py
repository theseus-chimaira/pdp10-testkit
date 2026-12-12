#!/usr/bin/env python3
"""Join current exact printer replays and natural witnesses to static paths.

Revalidate frozen input provenance and retain only actual current observations.
No semantic, request-order, cost or complete lowering closure is inferred.
"""
import argparse
import ast
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
R=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-static-replay-v334.py'))
N=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-natural-witness-v334.py'))
sha,require,load=R['sha'],R['require'],R['load']
RETIRED={168,169,170,171}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','work','output'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();w=a.work;prefix=a.prefix.resolve()
    parents=[]
    for name,h in R['ANCHORS'].items():require(sha(M/name)==h,'parent '+name);parents.append(load(M/name))
    old,inst=parents;base=Path(old['private_work'])
    for k,h in inst['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
    for k,h in inst['install']['tool_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    def oldreport(name):
        f=base/name;require(sha(f)==old['reports'][name],'old report '+name);return load(f)
    replay=load(w/'replay.json');lower=load(w/'lowering.json');nat=load(w/'natural-r2.json')
    for name,report,script in (('replay',replay,'audit-gcc-pdp6-static-replay-v334.py'),('lowering',lower,'test-gcc-pdp6-lowering-v334.py'),('natural-r2',nat,'audit-gcc-pdp6-natural-witness-v334.py')):
        require(report['script_sha256']==sha(ROOT/'tools'/script),'script identity '+name)
    require(replay['counts']=={'PASS_EXACT':86} and lower['counts']=={'PASS':130} and lower['model_runs']==260 and not nat['missing_paths'],'report extent')
    strict=oldreport('strict-v309.json');tail=oldreport('tail-v309.json');focused=oldreport('focused-r2-v309.json')
    refs={(domain,r['family'],r['profile']):r for domain,report in (('strict',strict),('tail',tail),('focused',focused)) for r in report.get('rows',report.get('profiles',[]))}
    require(len(refs)==86,'prior profile domain')
    index=ROOT/'workdir/phase-g-coverage-v279/artifact-hashes-v279.jsonl';require(sha(index)==strict['artifact_index_sha256'],'original artifact index');frozen={r['path']:r['sha256'] for r in map(json.loads,index.open())}
    small=M/'PDP6-GCC-COVERAGE-SMALL-20261207-V280.json';require(sha(small)==strict['small_manifest_sha256'],'control remap manifest');sm=load(small);f=Path(sm['private_work'])/'small-r2-v280.json';require(sha(f)==sm['reports'][f.name],'control remap report');controls={(r['family'],r['profile']):r for r in load(f)['profiles']}
    p295=M/'PDP6-GCC-STATIC-SOURCE-REBIND-20261207-V295.json';require(sha(p295)=='c1080c0d9f03018dd574a0b00b0712116c675186375f32a66edfc0e94a0bda3b','focused source');v295=load(p295);focused_ref={}
    for family in ('subreg-v265-current','subreg-v266-current'):
        f=Path(v295['private_work'])/(family+'.json');require(sha(f)==v295['reports'][f.name],'focused original report')
        for r in load(f)['profiles']:focused_ref[family,r['profile']]=r
    tail_counts=Counter();seen=defaultdict(Counter);forced=0;rows=[]
    for r in replay['rows']:
        domain,family,profile=(r[k] for k in ('domain','family','profile'));oldr=refs[domain,family,profile];d=w/'replay'/domain/family/profile;script=next(f for f in ('probe.gdb','printer.gdb') if (d/f).exists());require(sha(d/script)==r['script_sha256'] and sha(d/'seed.c')==r['seed_source_sha256'] and sha(d/'seed.s')==r['seed_sha256'] and sha(d/'gdb.log')==r['log_sha256'],'current replay identity')
        prior=base/('focused-v309' if domain=='focused' else domain+'-v309')/family/profile
        require(R['markers'](d/'gdb.log')==R['markers'](prior/'gdb.log') and sha(prior/'gdb.log')==oldr['log_sha256'],'marker identity')
        if domain=='strict':
            path='strict/'+family+'/'+profile+'/'
            require(sha(d/'seed.c')==frozen[path+'seed.c'],'frozen seed')
            if family=='control':
                original=ROOT/'workdir/phase-g-coverage-v279'/path/'printer.gdb';require(sha(original)==frozen[path+'printer.gdb'],'control original');raw=original.read_text();line=next(l for l in raw.splitlines() if l.startswith('cases='));cases=ast.literal_eval(line[6:]);q=controls[family,profile]
                for i,id,prev,nxt in q['remaps']:require(cases[i]['code']==prev and cases[i]['id']==id,'control remap');cases[i]['code']=nxt
                require(raw.replace(line,'cases='+repr(cases),1)==(d/script).read_text(),'control reconstructed probe')
            else:require(sha(d/script)==frozen[path+script],'frozen probe')
        else:require(sha(d/script)==oldr['script_sha256'],'original probe')
        if domain=='focused':
            q=focused_ref[family,profile];require(q['script_sha256']==r['script_sha256'],'focused original probe');require(r['sequence_sha256']=={'seq-%03d.s'%int(i):h for i,h in q['sequences'].items()},'focused sequence hashes')
            for i,c,alt in q['recognized']:require(sha(d/('seq-%03d.s'%i))==q['sequences'][str(i)],'focused sequence');seen[c,alt][domain+':'+family+':'+profile]+=1
        else:
            require(sha(d/'printer.s')==r['printer_sha256']==oldr['printer_sha256'],'printer bytes')
            if r.get('object_identical'):require(sha(d/'probe.dobj')==r['object_sha256']==oldr['object_sha256'],'object bytes')
            for l in R['markers'](d/'gdb.log'):
                z=l.split()
                if z[0] not in ('CASE','PRINT'):continue
                if domain=='strict' and family=='semantic-xor':
                    if int(z[4])!=1:continue
                    code,alt=int(z[3]),0
                elif domain=='strict' and family=='semantic-constraints':
                    if int(z[3])!=1 or int(z[2])<0 or int(z[4])<0:continue
                    code,alt=int(z[2]),int(z[4])
                elif domain=='tail' and family=='carry':
                    if int(z[3])==0:continue
                    code,alt=int(z[2]),int(z[4])
                else:code,alt=int(z[2]),int(z[3])
                if code in RETIRED:
                    require(domain=='strict' and family=='special','retired observation');forced+=1;continue
                seen[code,alt][domain+':'+family+':'+profile]+=1
            if domain=='tail':tail_counts.update(oldr['observations'])
        rows.append(dict(domain=domain,family=family,profile=profile,probe_sha256=r['script_sha256'],seed_sha256=r['seed_source_sha256'],status='EXACT_INPUT_OUTPUT'))
    require(forced==556 and sum(tail_counts.values())==976,'historical bounded counts')
    inv=Path(inst['work'])/'inventory-v333.json';require(sha(inv)==inst['reports'][inv.name],'inventory');names=defaultdict(list);codes={}
    for d in load(inv)['definitions']:
        for g in d.get('generated',[]):
            codes[g['code']]=d
            if g['role']=='insn':names[g['name']].append(g)
    natural_annotations=0;unresolved=Counter()
    for domain,report in (('lowering',lower),('natural-r2',nat)):
        for r in report['rows']:
            d=w/domain/(r['group'] if domain=='lowering' else '')/r['cell'];f=d/('caller-v334.s' if domain=='lowering' else 'annotated.s');require(sha(f)==r['assembly_sha256' if domain=='lowering' else 'annotation_sha256'],'natural annotation');obs,unknown=N['observations'](f,names);natural_annotations+=sum(obs.values())+sum(unknown.values());unresolved.update(unknown)
            if domain=='natural-r2':require(obs==Counter({(c,alt):n for c,alt,n in r['all_observations']}),'natural parsed observations')
            for pair,n in obs.items():seen[pair][domain+':'+r.get('group','')+':'+r['cell']]+=n
    paths=[];statuses=Counter()
    for r in inst['source_rebind']['static_paths']:
        q=dict(r);c=r['code'];d=codes[c];require(d['id']==r['definition'] and d['sha256']==r['definition_sha256'],'source path identity')
        if c in RETIRED:require(d['guard']=='0','retired guard');state='retired_guard'
        elif r['historical_disposition'] in ('split-only','zero-output'):state='source_disposition'
        elif seen[c,r['alternative'] or 0]:state='bounded_current_observation'
        else:state='missing_current_observation'
        q.update(current_observation=state=='bounded_current_observation',observation_disposition=state,observations_v334=dict(seen[c,r['alternative'] or 0]) if state=='bounded_current_observation' else {},qualification_complete=False);statuses[state]+=1;paths.append(q)
    require(len(paths)==450 and len({r['id'] for r in paths})==450,'path extent')
    report=dict(schema='gcc-pdp6-static-joins-v334',script_sha256=sha(__file__),reports={n:sha(w/n) for n in ('replay.json','lowering.json','natural-r2.json')},parent_sha256=R['ANCHORS'],probe_inputs=rows,static_dispositions=dict(statuses),static_paths=paths,natural_annotations=natural_annotations,unresolved_annotations=[[name,alt,n] for (name,alt),n in sorted(unresolved.items())],forced_retired_cases=forced,source_complete=False,cost_rebind_complete=False,all_lowering_roots_qualified=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print(dict(statuses),'natural annotations',natural_annotations,'unresolved',sum(unresolved.values()))
    print('missing paths:',[r['id'] for r in paths if r['observation_disposition']=='missing_current_observation'])

if __name__=='__main__':main()
