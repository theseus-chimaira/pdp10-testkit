#!/usr/bin/env python3
"""Join runtime instruction provenance to actual relocated words.

Use the exact v345 member trace and the v126-qualified runtime links.
Independently replay extraction and relocation. A link fixture at base
zero is relocatable, not an observation of an executed AC operand.
Only fixed-base images contribute linked forms. No timing is inferred.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
F=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-floating-rebind-v219.py'))
R=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-core-deployment-v333.py'))
D=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-runtime-deps-v166.py'))
O,T,sha,require=F['O'],F['T'],F['sha'],F['require']
ANCHORS={
 'PDP6-GCC-PHASE-G-NATURAL-PRODUCER-20261208-V346.json':'f808b2ce33370a20db58fb7efcbb9c3775c4e92712a24793d09085f78632f2a4',
 'PDP6-GCC-PHASE-G-RUNTIME-FORMS-20261208-V345.json':'24cb346b968a3acdadb681fda9da79891c56e62c8803f292f778a9291301a085',
 'PDP6-GCC-PHASE-G-DEPLOYMENT-20261208-V333.json':'334b2edfee1483eac858ab8a68c75eed9af8fc0001b4be2eaed1c4eb5f9b5f03',
 'PDP6-GCC-IMAGE-FORMS-20261207-V261.json':'2ad25249f29c05abe54aff65fccb2a2838b5dcaf1473f043095a472b19504445',
}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();w.mkdir();bin=prefix/'bin';lib=prefix/'lib/gcc-lib/pdp10-dec-none/3.2'
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    live,rt,v333,old=[load(M/n,h) for n,h in ANCHORS.items()]
    def bind():
        for k,h in live['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
        for k,h in live['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
    bind();require(rt['tool_sha256']==live['tool_sha256'],'runtime tool binding')
    archives={k:O['archive'](lib/k) for k,h in v333['installed_archive_sha256'].items()};require(all(archives[k]['sha256']==h for k,h in v333['installed_archive_sha256'].items()),'archives')
    traces={};known={tuple(r['form']):r for r in old['forms']};unmatched={tuple(f) for f,n in rt['unmatched_normalized_forms']}
    for r in rt['rows']:
        d=Path(r['artifact']);o=O['object_data'](O['words'](d/'trace.dobj'));require(sha(d/'trace.dobj')==r['object_sha256'] and sha(d/'trace.log')==r['trace_sha256'],'trace identity');require(o==archives[r['archive']]['members'][r['offset']],'archive body');k,rew=T['trace'](d/'trace.log',o['text']+o['data']);require(rew==r['rewrites'],'trace rewrites');traces[r['archive'],r['offset']]=k[:len(o['text'])]
    require(len(traces)==263 and len(unmatched)==22,'trace extent')
    ext=load(Path.home()/'tmp/dlink-install-v126.tFnrz8/install.json','3317ef089b415c759fe136c2e8ad7638599093910071de56237d58033c91870a');require(ext['new']==live['tool_sha256']['dlink'],'linker identity');work=Path.home()/'tmp/dlink-rebind-v126.KHmnNW';ref=load(work/'rebind.json',ext['rebind_sha256']);wd=work/'rebind';deps=load(Path(v333['work'])/'deps.json',v333['reports']['deps.json']);calls=load(Path(v333['work'])/'rebind.json',v333['reports']['rebind.json']);v330,v331,v332=[load(M/n,h) for n,h in R['PARENTS'].items()]
    def words_for(obj):return {off for sec,typ,target,off,sym,add in obj['relocs'] if sec==1}
    def classify(loaded,image,skip):
        pos=0;forms=Counter();joins=Counter();covered=set();locations={}
        for i,(key,obj) in enumerate(loaded):
            size=len(obj['text']);part=image[pos:pos+size];require(len(part)==size,'text extent')
            if i>=skip:
                k=traces[key];rels=words_for(obj);covered.add(key)
                for j,kind in enumerate(k):
                    if kind!='I':continue
                    u=F['form'](obj['text'][j],j in rels,False);f=F['form'](part[j],j in rels,True);forms[f]+=1
                    if u in unmatched:joins[u,f]+=1
                    if f not in known:locations.setdefault(f,[key[0],key[1],j,'%012o'%part[j]])
            pos+=size
        return forms,joins,covered,locations,pos
    def aggregate(rows):
        total=Counter();joins=Counter();covered=set();examples={}
        for row,forms,j,c,l in rows:
            total.update(forms);joins.update(j);covered.update(c)
            for k,v in l.items():examples.setdefault(k,[row['cell'],*v])
        return dict(rows=[x[0] for x in rows],members=len(covered),forms=F['pairs'](total),unmatched_linked_forms=F['pairs'](Counter({f:n for f,n in total.items() if f not in known})),unmatched_unlinked_joins=[[list(u),list(f),n] for (u,f),n in sorted(joins.items())],unmatched_examples=[[list(k),v] for k,v in sorted(examples.items())])
    # Member extraction fixtures cover all archive members, including
    # ones which have only static evidence. Independently validate both
    # load bases; only fixed base 020 contributes concrete linked forms.
    deprefs={(r['archive'],r['offset'],r['arch']):r for r in ref['dependency_profiles']}
    def depjob(r):
        k,off,arch,bits=(r[x] for x in ('archive','old_offset','arch','bits'));q=deprefs[k,off,arch];prior=Path(v331['work'])/'members/cases'/k/('%06o'%off)/arch;root=prior/'root.dobj';require(sha(root)==r['root_sha256'],'dependency root');obj=O['object_data'](O['words'](root));providers=D['profile'](k,arch,bits);external=k.endswith('libp10stdio-daimos-v1.a');d=wd/'deps'/k/('%06o'%off)/arch;forms=Counter();joins=Counter();covered=set();loc={}
        for c,h in zip(r['cells'],q['cells']):
            b=c['base'];f=d/('image-%o.dxr'%b);mp=f.with_suffix('.map');require(sha(f)==c['image_sha256']==h['image_sha256'] and sha(mp)==c['map_sha256']==h['map_sha256'],'dependency image identity');words,addr,loaded,edges,rel=D['oracle'](obj,providers,archives,b,external);require(list(O['words'](f))==words and addr=={s:int(v,8) for s,v in (l.split() for l in mp.read_text().splitlines())},'dependency replay');require([[a,o] for a,o,_ in loaded[1:]]==c['loaded'],'dependency provider');require(edges==c['extractions'] and rel==c['symbol_relocations'],'dependency edges')
            if b:
                forms,joins,covered,loc,pos=classify([((a,o),x) for a,o,x in loaded],words[3:],1);require(pos==words[2]>>18,'dependency text extent')
        return dict(cell=k+'/%06o/'%off+arch,links=2,forms=F['pairs'](forms)),forms,joins,covered,loc
    with ThreadPoolExecutor(max_workers=4) as pool:deprows=list(pool.map(depjob,deps['profiles']))
    dep=aggregate(deprows);require(len(deprows)==306 and dep['members']==263,'dependency coverage');print('PASS 612 independently reconstructed dependency links; 263 member instances',flush=True)
    # Executed caller image domain. Do not assign provenance to the
    # caller's own TEXT: only the selected runtime archive members.
    history={};V=R['V']
    for group,n,folder,count,h in V['DOMAINS']:
        m=load(M/('PDP6-GCC-RUNTIME-'+n+'.json'),h);base=Path.home()/'tmp'/folder;crt,abort=base/'crt.dobj',base/'abort.dobj';require(sha(crt)==m['crt_sha256'] and sha(abort)==m['abort_fixture_sha256'],'caller roots')
        for x in m['rows']:
            bits,arch,opt,tag=(x[k] for k in ('bits','arch','opt','tag'));cell='%d-%s-%s-%s'%(bits,arch,opt,tag);raw='raw72/' if bits==72 else '';target=x['tested'][0]['archive'];keys=list(dict.fromkeys([target]+(['freestanding/libp10stdio-v2.a'] if tag=='console' else [])+[raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a']));history[group,cell]=(crt,abort,keys)
    jobs=[];current={(r['group'],r['cell']):r for r in calls['rows']};bound={r['cell']:r for r in ref['rows'] if r['domain']=='runtime'}
    for r in v330['g4']['rows']:
        group,cell=r['domain'],r['cell'];crt,abort,keys=history[group,cell];src=Path(v330['work'])/'g4-callers-r2'/group/cell;jobs.append((group,cell,[crt,src/'oracle.dobj',abort],keys))
    for r in v331['remaining']['rows']:
        group,cell=r['group'],r['cell'];base=Path(v331['work'])/'remaining-r2';jobs.append((group,cell,[base/(group+'-crt.dobj'),base/group/cell/'oracle.dobj'],r['providers']))
    def caller(j):
        group,cell,roots,keys=j;n=group+'/'+cell;r=bound[n];q=current[group,cell];require([sha(f) for f in roots]==r['object_sha256'] and sha(roots[1])==q['object_sha256'],'caller root identity');d=wd/'runtime'/n;require(sha(d/'guest.dxr')==r['image_sha256']==q['image_sha256'] and sha(d/'guest.map')==r['map_sha256']==q['map_sha256'],'caller image identity');obj=[O['object_data'](O['words'](f)) for f in roots];loaded,sel,defs=O['resolve'](obj,{k:archives[k] for k in keys});require([list(x) for x in sel]==r['selected']==q['selected'],'caller extraction');tw,dw,bw,addr,image=O['replay_image'](loaded,defs,0o1000);words=list(O['words'](d/'guest.dxr'));require(words[3:3+tw+dw]==image and words[1]>>18==tw+dw and words[1]&0o777777==bw and words[2]>>18==tw,'caller image replay');require(addr=={s:int(v,8) for s,v in (l.split() for l in (d/'guest.map').read_text().splitlines())},'caller map replay');require(O['replay_entry'](loaded,addr,0o1000,tw+dw)==0o1000,'entry');forms,joins,covered,loc,pos=classify([(None,o) for o in obj]+list(zip(sel,loaded[len(obj):])),image,len(obj));require(pos==tw,'caller text extent');return dict(cell=n,image_sha256=r['image_sha256'],map_sha256=r['map_sha256'],selected=r['selected'],forms=F['pairs'](forms)),forms,joins,covered,loc
    require(len(jobs)==len(bound)==646,'caller extent')
    with ThreadPoolExecutor(max_workers=4) as pool:callerrows=list(pool.map(caller,jobs))
    callers=aggregate(callerrows);print('PASS 646 exact runtime caller images; selected member forms only',flush=True)
    bind();out=dict(schema='gcc-pdp6-runtime-linked-v347',script_sha256=sha(Path(__file__)),parent_sha256=ANCHORS,tool_sha256=live['tool_sha256'],installed_sha256=live['installed_sha256'],dependency=dep,callers=callers,counts=dict(dependency_links=612,caller_links=646,archive_members=dep['members'],caller_members=callers['members'],dependency_linked_forms=len(dep['forms']),caller_linked_forms=len(callers['forms']),dependency_new_forms=len(dep['unmatched_linked_forms']),caller_new_forms=len(callers['unmatched_linked_forms']),original_unlinked_forms=22),full_cost_complete=False,classification_changed=False,guest_runs=0)
    with a.output.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',out['counts'],flush=True)

if __name__=='__main__':main()
