#!/usr/bin/env python3
"""Bounded qualification queue for all 197 still-open semantic groups.

Use the existing classification and anchored independent oracles. Rebind
current encodings to historical vectors and guest sources, and exercise
matched machine contexts. Never turn a printer observation into a semantic
PASS. Keep the missing context/RTL/producer/request obligations explicit.
No compiler, source or installed executable is modified by this batch.
"""
import argparse
import ast
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import fcntl
import json
import os
from pathlib import Path
import runpy
import subprocess
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
R=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-semantic-reprint-v261.py'))
G=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
B=runpy.run_path(str(ROOT/'tools/run-gcc-pdp6-phase-g-batch-v335.py'))
O,C,sha,require=G['O'],G['C'],R['sha'],R['require']
# The historical reports provide independent numeric and timing oracles.
# Directories are fixed, not selected by the latest timestamp.
MACHINE=(
 ('count','COUNT-CONTEXT',235,'gcc-count-context-v235.A0t2fklJ','run-r3-v235'),
 ('logic','LOGIC-CONTEXT',238,'gcc-logic-context-v238.CVliF9Lf','run-r2-v238'),
 ('movement','MOVE-ARITH',239,'gcc-move-arith-v239.CPmDseUt','run-r2-v239'),
 ('special','SPECIAL-CONTEXT',242,'gcc-special-context-v242.EXatGdUV','run-r5-v242'),
 ('scalar','SCALAR-MASK',243,'gcc-scalar-mask-v243.YUFE57ZX','run-r2-v243'),
 ('floating','FP-CONTEXT',244,'gcc-fp-context-v244.0B5Tps5W','run-r3-v244'),
 ('control','CONTROL-STACK',245,'gcc-control-stack-v245.22PGTyEw','run-r2-v245'),
)
SEQUENCES=(('compare','COMPARE-SEQUENCE',246,'gcc-compare-sequence-v246.VWVOUAiO','run-r4-v246'),('minmax','MINMAX-SEQUENCE',247,'gcc-minmax-v247.6IWra9td','run-v247'))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();bin=prefix/'bin';tmp=Path(os.environ.get('TMPDIR') or str(Path.home()/'tmp'));lock=tmp/'gcc-phase-g-semantic-v342.lock'
    with lock.open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        state=dict(schema='gcc-pdp6-semantic-remaining-v342',pid=os.getpid(),state='RUNNING',started=B['now'](),groups=197,stages={n:'PENDING' for n in ('preflight',*[s[0] for s in MACHINE],*[s[0] for s in SEQUENCES],'existing-sequences','group-review','final')},reports={})
        def save():B['atomic_json'](w/'status.json',state)
        def stage(name,fn,critical=False):
            state['stages'][name]='RUNNING';save();print('RUN',name,flush=True)
            try:
                result=fn();f=w/(name+'.json');B['atomic_json'](f,result);state['reports'][name]=sha(f);state['stages'][name]='PASS';save();print('PASS',name,flush=True);return result
            except Exception as e:
                state['stages'][name]='REVIEW_REQUIRED';state.setdefault('errors',{})[name]=str(e);save();traceback.print_exc();print('REVIEW_REQUIRED',name,str(e),flush=True)
                if critical:raise
                return None
        def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
        require(not (w/'status.json').exists(),'work already used');save()
        try:
            live=load(M/'PDP6-GCC-PHASE-G-NARROW-20261208-V341.json','cd04e2d190f152d16f73d4084e9c1fee919971f683f2a17f4cef22bd83a5a2fe')
            v261=load(M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json','a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986')
            v333=load(M/'PDP6-GCC-PHASE-G-DEPLOYMENT-20261208-V333.json','334b2edfee1483eac858ab8a68c75eed9af8fc0001b4be2eaed1c4eb5f9b5f03')
            v334=load(M/'PDP6-GCC-PHASE-G-STATIC-20261208-V334.json','49d7eaa72011fd8f1144a2745a8f5f06b8eeded7e60ebaf1231bc82b0cd020a5')
            anchors=dict(v261['manifest_sha256'],**v261['manifests'])
            # Older context reports were retained through intermediate
            # checkpoint manifests, not flattened into v261's index.
            for name in ('PDP6-GCC-LOGIC-CONTEXT-FINAL-20261206-V238.json','PDP6-GCC-MOVE-ARITH-FINAL-20261206-V239.json'):
                parent=load(M/name,anchors[name]);anchors.update(parent.get('manifests',{}))
            parent=load(M/'PDP6-GCC-LOGIC-CONTEXT-FINAL-20261206-V238.json',anchors['PDP6-GCC-LOGIC-CONTEXT-FINAL-20261206-V238.json'])
            for name in ('PDP6-GCC-REBIND-FINAL-20261206-V237.json','PDP6-GCC-INDEX-REPAIR-FINAL-20261206-V236.json','PDP6-GCC-COUNT-CONTEXT-FINAL-20261206-V235.json'):
                parent=load(M/name,parent['parent_sha256']);anchors.update(parent.get('manifests',{}))
            sw=Path(v334['work']);current=load(sw/'replay.json',v334['reports']['replay.json']);joins=load(sw/'joins.json',v334['reports']['joins.json']);inv=load(Path(v333['work'])/'inventory-v333.json',v333['reports']['inventory-v333.json'])
            def bind():
                for k,h in live['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
                for k,h in live['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
                for k,h in inv['source_sha256'].items():require(sha(ROOT.parent/'pdp10-gcc'/k)==h,'backend source drift '+k)
            def historical(tag,ver):
                name='PDP6-GCC-%s-202612%02d-V%d.json'%(tag,6 if ver<250 else 7,ver);return load(M/name,anchors[name])
            env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=str(tmp))
            for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH','SIMH_PDP6','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
            def run(cmd,log,stdin=None,stdout=None):
                with log.open('wb') as err:
                    if stdout is None:subprocess.run(cmd,env=env,stdout=err,stderr=subprocess.STDOUT,check=True,timeout=300)
                    else:
                        with stdin.open('rb') as i,stdout.open('wb') as out:subprocess.run(cmd,env=env,stdin=i,stdout=out,stderr=err,check=True,timeout=600)
            selected=[r for r in v261['semantic_ledger'] if r['original_id'] not in live['bounded_original_groups']]
            source={r['id'].removeprefix('semantic:'):r for r in v333['source_rebind']['obligations'] if r['kind']=='semantic'};defs={d['id']:d for d in inv['definitions']};bydef=defaultdict(list)
            for r in joins['static_paths']:bydef[r['definition']].append(r)
            profiles={(r['family'],r['profile']):r for r in current['rows'] if r['domain']=='strict'};verified={};queue=[];wanted=set();byid=defaultdict(set)
            def preflight():
                bind();require(len(selected)==len(source)==197 and {g['original_id'] for g in selected}==set(source),'original group identity');require(sum(len(g['paths']) for g in selected)==199,'original path extent')
                for g in selected:
                    s=source[g['original_id']];d=defs[s['current_id']];require(s['current_sha256']==d['sha256'] and s['current_codes']==[x['code'] for x in d.get('generated',[])],'source mapping '+g['original_id']);alts={t['alternative'] for t in g['paths']};rows=[r for r in bydef[d['id']] if r['alternative'] in alts or s['state']=='successor'];require(rows,'no current paths '+g['original_id'])
                    for r in rows:
                        require(r['definition_sha256']==d['sha256'] and r['observation_disposition'] in ('bounded_current_observation','retired_guard','source_disposition'),'unmapped observation');wanted.add(r['id']);byid[r['id']].add(g['original_id'])
                    queue.append(dict(original_id=g['original_id'],original_code=g['original_code'],current_definition=d['id'],current_sha256=d['sha256'],current_codes=s['current_codes'],source_state=s['state'],paths=[dict(id=r['id'],code=r['code'],alternative=r['alternative'],disposition=r['observation_disposition'],observations=r['observations_v334']) for r in rows],original_obligations=s['original_obligations']))
                require(len(queue)==197 and len(wanted)>=197,'current queue extent');print('197 original groups;',sum(len(x['paths']) for x in queue),'current path instances;',len(wanted),'distinct current paths',flush=True)
                # Verify each actual encoded profile used by a pending group.
                for g in queue:
                    for row in g['paths']:
                        for k in row['observations']:
                            z=k.split(':');
                            if z[0]!='strict':continue
                            fam,n=z[1:];key=(fam,n)
                            if key in verified:continue
                            r=profiles[key];d=sw/'replay/strict'/fam/n;script=next((d/f for f in ('probe.gdb','printer.gdb') if (d/f).exists()),None);require(script is not None and sha(script)==r['script_sha256'] and sha(d/'gdb.log')==r['log_sha256'] and sha(d/'printer.s')==r['printer_sha256'],'current printer '+k)
                            if r.get('object_identical'):require(sha(d/'probe.dobj')==r['object_sha256'],'current object '+k)
                            verified[key]=dict(profile=n,family=fam,script_sha256=r['script_sha256'],object_sha256=r.get('object_sha256'),printer_sha256=r['printer_sha256'])
                bind();return dict(groups=queue,verified_profiles=list(verified.values()),current_paths=len(wanted),original_paths=199,tool_sha256=live['tool_sha256'])
            pf=stage('preflight',preflight,True)
            evidence=defaultdict(list)
            def record(path,kind,**info):
                if path in wanted:evidence[path].append(dict(kind=kind,**info))
            def profile_match(fam,ref):
                matched=[];unmatched=[]
                for r in ref['profiles']:
                    n=r['profile'];q=profiles.get((fam,n));oldscript=r.get('gdb_script_sha256',r.get('script_sha256'))
                    if q and q.get('object_sha256')==r.get('object_sha256') and q.get('object_identical') and (q['script_sha256']==oldscript or fam=='control'):
                        d=sw/'replay/strict'/fam/n;require(sha(d/'probe.dobj')==r['object_sha256'],'current encoded profile '+fam+'/'+n);matched.append(n)
                    else:unmatched.append(n)
                return matched,unmatched
            def machine(spec):
                fam,tag,ver,folder,sub=spec;bind();ref=historical(tag,ver);origin=tmp/folder/sub;out=w/fam;out.mkdir();matched,unmatched=profile_match(fam,ref)
                for n,h in ref.get('source_sha256',{}).items():
                    if not n.startswith('pdp10-gcc/'):require(sha(ROOT.parent/n)==h,'oracle/model source drift '+n)
                # Exact compiled profiles are the primary join. Logic has
                # changed pool words; join individual unchanged concrete
                # case records and their actual encoded words instead.
                accepted=defaultdict(set)
                if fam=='logic':
                    for pr in ref['profiles']:
                        n=pr['profile'];old=origin/n;d=sw/'replay/strict'/fam/n;oldobj=O['object_data'](O['words'](old/'probe.dobj'));newobj=O['object_data'](O['words'](d/'probe.dobj'));require(sha(old/'probe.dobj')==pr['object_sha256'] and sha(old/'printer.gdb')==pr['gdb_script_sha256'],'historical logic input')
                        def cases(f):return ast.literal_eval(next(l.split('=',1)[1] for l in f.read_text().splitlines() if l.startswith('cases=')))
                        prev,cur=cases(old/'printer.gdb'),cases(d/'printer.gdb');relold={r[3]:r for r in oldobj['relocs']};relnew={r[3]:r for r in newobj['relocs']}
                        # Require the same case index and full operand
                        # record, actual word, and exact relocation/literal.
                        for i,c in enumerate(prev):
                            if i>=len(cur) or c!=cur[i] or c['id'] not in wanted:continue
                            if oldobj['text'][i]!=newobj['text'][i]:continue
                            ro,rn=relold.get(i),relnew.get(i)
                            if ro!=rn:continue
                            if ro is not None and oldobj['text'][ro[-1]]!=newobj['text'][rn[-1]]:continue
                            accepted[n,c['id']].add(i)
                selected_ids=defaultdict(set);path_ids=defaultdict(lambda:defaultdict(set));gaps=[]
                for r in ref['paths']:
                    # Control peephole numeric codes were remapped, but
                    # definition/alternative identity is stable.
                    id=r['id']
                    if id not in wanted or r['code'] in (168,169,170,171):continue
                    seq=defaultdict(int)
                    for c in r['cases']:
                        n=c['profile'];seq[n]+=1
                        if n not in matched:
                            if fam!='logic':continue
                            # Historical logic samples are in profile order;
                            # there are eight vectors for each emitted word.
                            offset=sum(p['cases'] for p in ref['profiles'][:next(i for i,p in enumerate(ref['profiles']) if p['profile']==n)])
                            idx=c['first']//8-offset
                            if idx not in accepted[n,id]:continue
                        k=c.get('sample_family',next(iter(ref.get('reports',{'main':None}))))
                        ids=set(range(c['first'],c['last']+1)) if 'first' in c else {c['case']};path_ids[id][k].update(ids);selected_ids[k].update(ids)
                    if not path_ids[id]:gaps.append(id)
                if not selected_ids:return dict(family=fam,matched_profiles=matched,unmatched_profiles=unmatched,paths=[],gaps=gaps,fresh_samples=0,qualification_complete=False)
                samples=[];done=set()
                for k,ids in sorted(selected_ids.items()):
                    r=ref.get('reports',{}).get(k,ref);candidate=origin/k if (origin/k/'vectors.tsv').exists() else origin
                    for name,field in (('vectors.tsv','vectors_sha256'),('samples.tsv','samples_sha256'),('probe','probe_sha256')):require(sha(candidate/name)==r[field],'historical oracle artifact '+fam+'/'+k+'/'+name)
                    d=out/k;d.mkdir();vectors=[l for l in (candidate/'vectors.tsv').read_text().splitlines(True) if int(l.split()[0]) in ids];require(len(vectors)==len(ids),'vector extent '+fam+'/'+k)
                    old=(candidate/'samples.tsv').read_text().splitlines(True);header=old[0].rstrip('\n').split('\t');col=header.index('parameter');expected=[old[0]]+[l for l in old[1:] if int(l.split('\t')[col]) in ids];require(len(expected)==len(ids)+1,'sample extent');(d/'vectors.tsv').write_text(''.join(vectors));(d/'expected.tsv').write_text(''.join(expected));run([candidate/'probe'],d/'probe.log',d/'vectors.tsv',d/'samples.tsv');require(sha(d/'samples.tsv')==sha(d/'expected.tsv'),'independent result/timing delta '+fam+'/'+k)
                    # Reproduce the original FP predictor when present.
                    if 'predictor_sha256' in r:
                        require(sha(candidate/'predict')==r['predictor_sha256'],'FP predictor');run([candidate/'predict'],d/'predict.log',d/'vectors.tsv',d/'predicted.tsv');require(sha(d/'predicted.tsv')==sha(d/'samples.tsv'),'FP predictor delta')
                    samples.append(dict(kind=k,count=len(ids),vectors_sha256=sha(d/'vectors.tsv'),samples_sha256=sha(d/'samples.tsv'),expected_sha256=sha(d/'expected.tsv'),probe_sha256=r['probe_sha256']));done.add(k);print('PASS machine',fam,k,len(ids),flush=True)
                paths=[]
                for id,kinds in sorted(path_ids.items()):
                    if not kinds:continue
                    require(set(kinds)<=done,'incomplete context samples');n=sum(len(ids) for ids in kinds.values());row=dict(id=id,samples=n,scope=ref['scope'],sample_ids={k:sorted(v) for k,v in kinds.items()});paths.append(row);record(id,'bounded-machine-replay',family=fam,samples=n)
                bind();return dict(family=fam,matched_profiles=matched,unmatched_profiles=unmatched,paths=paths,gaps=gaps,samples=samples,fresh_samples=sum(r['count'] for r in samples),qualification_complete=False)
            def sequences(spec):
                fam,tag,ver,folder,sub=spec;bind();ref=historical(tag,ver);origin=tmp/folder/sub;d=w/fam;d.mkdir();matched,unmatched=profile_match(fam,ref);require(len(matched)==4 and not unmatched,'sequence printer identity')
                def cell(r):
                    n=r['cell'];s=origin/n;t=d/n;t.mkdir();roots=[s/('%d.dobj'%i) for i in range(len(r['objects']))];require([sha(f) for f in roots]==r['objects'] and sha(s/'oracle.s')==r['source_sha256'],'guest roots '+n);require(sha(s/'guest.dxr')==r['image_sha256'] and sha(s/'guest.map')==r['map_sha256'],'historical image')
                    run([bin/'dlink','--integer-abi='+r['profile'].split('-')[-1],'-b','1000','-o',t/'guest.dxr','-M',t/'guest.map',*roots],t/'link.log');addr,link=C['replay'](roots,{},t,(),False);require(link['image_sha256']==r['image_sha256'] and link['map_sha256']==r['map_sha256'] and not link['selected'],'sequence image delta '+n);G['verify_logs'](s,addr,('aap.log','simh.log'),r['expected'],[r['aap_log_sha256'],r['simh_log_sha256']]);return dict(cell=n,status='IDENTICAL',expected=r['expected'],checks=r['checks'],**link)
                with ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(cell,ref['guests']))
                ids=[r['id'] for r in ref['paths'] if r['id'] in wanted]
                for id in ids:record(id,'bounded-independent-sequence',family=fam,report_sha256=anchors['PDP6-GCC-%s-20261206-V%d.json'%(tag,ver)])
                bind();return dict(paths=ids,guests=rows,retained_model_runs=2*len(rows),retained_negative_runs=2*sum(r['expected']!=[0,0] for r in rows),positive_checks=2*sum(r['checks'] for r in rows if r['expected']==[0,0]),qualification_complete=False)
            origin=tmp/'gcc-phase-g-semantic-v342.sBJfZGia'
            prior_state=load(origin/'status.json','b2ffddcb39d944e7af6929e2f728b42863dc2887b9bf1d9028a6c260a1246a68')
            require(prior_state['state']=='REVIEW_REQUIRED' and set(prior_state['errors'])=={'count','logic','movement'},'prior failure scope')
            require(load(origin/'preflight.json',prior_state['reports']['preflight'])==pf,'prior queue identity')
            oldreview=load(origin/'group-review.json',prior_state['reports']['group-review'])
            def retain(name):
                bind();require(prior_state['stages'][name]=='PASS','prior stage not passed');r=load(origin/(name+'.json'),prior_state['reports'][name]);d=origin/name
                for sample in r.get('samples',[]):
                    for f,key in (('vectors.tsv','vectors_sha256'),('samples.tsv','samples_sha256'),('expected.tsv','expected_sha256')):require(sha(d/sample['kind']/f)==sample[key],'prior machine artifact')
                for g in r.get('guests',[]):require(sha(d/g['cell']/'guest.dxr')==g['image_sha256'] and sha(d/g['cell']/'guest.map')==g['map_sha256'],'prior sequence image')
                for g in oldreview['groups']:
                    for path in g['paths']:
                        for e in path['evidence']:
                            is_existing=e['kind'] in ('existing-bounded-result-oracle','existing-bounded-pointer-oracle')
                            if (name=='existing-sequences' and is_existing) or (not is_existing and e.get('family')==name):
                                if e not in evidence[path['id']]:evidence[path['id']].append(e)
                r['retained_from']=str(origin);r['retained_report_sha256']=prior_state['reports'][name];return r
            results={}
            for spec in MACHINE:
                name=spec[0];results[name]=stage(name,lambda spec=spec:machine(spec)) if name in prior_state['errors'] else stage(name,lambda name=name:retain(name))
            for spec in SEQUENCES:
                name=spec[0];results[name]=stage(name,lambda name=name:retain(name))
            def existing():
                bind();v340=load(M/'PDP6-GCC-PHASE-G-SEMANTIC-20261208-V340.json','8442058e6e6b4eb4a41fa0491d07ec7666b411c3db700ea46396fdd780513d51');r=load(Path(v340['work'])/'rebind.json',v340['reports']['rebind.json']);require(r['tool_sha256']==live['tool_sha256'],'retained semantic tool identity')
                pending={(p['code'],p['alternative']):p['id'] for g in queue for p in g['paths']};matches=[]
                for p in r['paths']:
                    key=p['code'],p['alternative'];id=pending.get(key)
                    if id:
                        require(any(d['sha256']==p['definition_sha256'] and key[0] in [t['code'] for t in d.get('generated',[])] for d in defs.values()),'prior semantic definition');record(id,'existing-bounded-result-oracle',family=p['family'],report_sha256=v340['reports']['rebind.json']);matches.append(id)
                # The v338/v339 successor reports already bind the exact
                # static tail and focused guests to installed DLINK v126.
                # Match original per-code/alternative pointer records; do
                # not attribute unrelated whole-guest outcomes to a path.
                v339=load(M/'PDP6-GCC-PHASE-G-HOST-HALFWORD-20261208-V339.json','92e0b10708bd682d667b3f0acebac0ff9e95c610d86d1f259d34cb8bacf2e152');require(v339['tool_sha256']==live['tool_sha256'],'v339 tool binding');ptr=historical('POINTER-SEQUENCES',254);oldguest=load(sw/'guests.json',v334['reports']['guests.json']);bound={x['cell']:x for x in oldguest['rows'] if x['domain']=='tail' and x['family']=='pointer'};require(len(bound)==len(ptr['guests'])==200,'pointer retained domain');mapped=defaultdict(int)
                for x in ptr['guests']:
                    q=bound[x['cell']];require(q['image_sha256']==x['image_sha256'] and q['map_sha256']==x['map_sha256'] and q['expected']==x['expected'],'pointer proof identity');id=pending.get((x['code'],x['alt']));
                    if id and x['expected']==[0,0]:mapped[id]+=x['checks']
                for id,n in mapped.items():record(id,'existing-bounded-pointer-oracle',checks=n,report_sha256=v334['reports']['guests.json'])
                return dict(paths=sorted(set(matches)|set(mapped)),qualification_complete=False)
            results['existing-sequences']=stage('existing-sequences',lambda:retain('existing-sequences'))
            def review():
                bind();out=[]
                for g in queue:
                    q=dict(g);path_rows=[]
                    for p in g['paths']:
                        r=dict(p);proof=evidence.get(p['id'],[]);r['evidence']=proof
                        if p['disposition']=='retired_guard':
                            require(defs[g['current_definition']]['guard']=='0','retired guard');r['state']='RETIRED_GUARD';r['remaining']=['natural reachability exclusion and guard ledger acceptance']
                        elif proof:r['state']='BOUNDED_ORACLE_REBOUND';r['remaining']=['complete RTL operand/overlap/metadata domain','natural producer and ordered request joins','per-context cost acceptance']
                        else:r['state']='ORACLE_OR_CONTEXT_MISSING';r['remaining']=g['original_obligations']
                        r['qualification_complete']=False;path_rows.append(r)
                    q['paths']=path_rows;q['state']='BOUNDED_EVIDENCE_AVAILABLE' if all(p['state']!='ORACLE_OR_CONTEXT_MISSING' for p in path_rows) else 'REVIEW_REQUIRED';q['qualification_complete']=False;out.append(q)
                require(len(out)==197 and len({g['original_id'] for g in out})==197,'group review extent');return dict(groups=out,counts=dict(Counter(g['state'] for g in out)),path_counts=dict(Counter(p['state'] for g in out for p in g['paths'])),classification_changed=False,full_context_complete=False)
            r=stage('group-review',review,True)
            def final():
                bind();return dict(groups=197,original_paths=199,current_path_instances=sum(len(g['paths']) for g in queue),counts=r['counts'],path_counts=r['path_counts'],fresh_machine_samples=sum(x.get('fresh_samples',0) for x in results.values() if x),retained_model_runs=sum(x.get('retained_model_runs',0) for x in results.values() if x),new_model_runs=0,full_semantic_groups_closed=0,classification_changed=False,full_context_complete=False,tool_sha256=live['tool_sha256'],installed_sha256=live['installed_sha256'],script_sha256=sha(__file__))
            final=stage('final',final,True);state.update(state='REVIEW_REQUIRED' if state.get('errors') else 'BATCH_COMPLETE',finished=B['now'](),summary=final);save();print('END',state['state'],final['counts'],flush=True)
        except BaseException as e:
            state.update(state='REVIEW_REQUIRED',error=str(e),finished=B['now']());save();raise

if __name__=='__main__':main()
