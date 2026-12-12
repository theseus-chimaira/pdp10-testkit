#!/usr/bin/env python3
"""Join actual linked v429 natural instruction forms to bounded price evidence.

Use exact trace assembler identity and compare the ordinary assembler
object. Literal words, data and executable words are distinguished by
the assembler trace, not by guessing from their opcode bit fields.
"""
import argparse
from collections import Counter,defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-natural-delta-v354.py'))
O,F,T,LIB,require,run=(V[k] for k in ('O','F','T','LIB','require','run'))
ANCHORS={
 'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json':'b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042',
 'PDP6-GCC-PHASE-G-WIDE-COEFFICIENT-20261209-V443.json':'c6b4ee3fd0fb001e1344bbbe8a2f0b4d68ccdd6e086e02d5d5506b5c3b362bd7',
 'PDP6-GCC-PHASE-G-RUNTIME-FORMS-20261208-V345.json':'24cb346b968a3acdadb681fda9da79891c56e62c8803f292f778a9291301a085',
 'PDP6-GCC-IMAGE-FORMS-20261207-V261.json':'2ad25249f29c05abe54aff65fccb2a2838b5dcaf1473f043095a472b19504445',
 'PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json':'09100713f01779bcf3957eac764445de827ed6cc250bba1d71da006c7bc6f41c',
 'PDP6-GCC-PHASE-G-RUNTIME-LINKED-PRICE-20261208-V347.json':'68494d03e71e11af80cf9e895ba58e832853ad341394992a0c47cb634e68eb09',
 'PDP6-GCC-PHASE-G-DELTA-PRICE-20261208-V356.json':'4b44ba3a230e2123abbcb8cb08c33e86200f8fcd28a7733a0bfb942a1d64b385',
 'PDP6-GCC-PHASE-G-POINTER-SELECTION-20261208-V360.json':'0cf0c1b69599c60e23374669164f2f36763bb1fa445722f3c1062ad0eeb4f950',
}
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p,h):
    require(sha(p)==h,'anchor '+str(p));return json.loads(Path(p).read_text())
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();p=a.prefix.resolve();w=a.work.resolve();w.mkdir()
    sys,cur,rt,forms,nat,price,delta,sel=[load(M/n,h) for n,h in ANCHORS.items()]
    dep=load(M/'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json','fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f')
    evidence=load(M/'PDP6-GCC-PHASE-G-CURRENT-EVIDENCE-20261209-V457.json','65f46933251d3bd965f43c499a1117f846dc8793d7d4033dffd4fd8b524571ce')
    sys['files']=dep['installed_files'];sys['compiler_sha256']=dep['compiler_sha256']
    cc=p/LIB/'cc1';b=Path(cur['work']);trace=Path(rt['work'])/'audit/das-trace-v345'
    def bind():
        require(sha(cc)==sys['compiler_sha256'],'compiler')
        for k,h in sys['files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
        require(sha(trace)==rt['trace_binary_sha256'],'trace binary')
    bind()
    q=load(Path(dep['reports']['rebind-v493']['path']),dep['reports']['rebind-v493']['sha256'])
    require(q['compiler_sha256']==sha(cc) and q['counts']=={'EXACT_ASSEMBLY':1374,'EXACT_OBJECT':12},'link report')
    linkdir=Path(dep['work'])/'linked-v493'
    changed=q['changed_packed_links'];require(len(changed)==16,'changed extent')
    cp=Path(dep['corpus']['path']);require(sha(cp)==dep['corpus']['sha256'],'current corpus')
    roots={r['cell']:r for r in map(json.loads,cp.read_text().splitlines()) if r['status']=='OBJECT_CHANGED'}
    require(set(roots)=={r['cell'] for r in changed},'changed roots')
    prior=load(b/'forms-v453.json',evidence['reports']['forms-v453']['sha256'])
    gap=load(b/'word-gap-v454.json',evidence['reports']['word-gap-v454']['sha256'])
    oldlinks=load(b/'link-v450.json',evidence['reports']['link-v450']['sha256'])
    dp=load(Path(delta['work'])/'price.json',delta['report_sha256'])
    sp=load(Path(sel['price_work'])/'price.json',sel['reports']['price.json'])
    known=defaultdict(list);exact=defaultdict(list)
    for x in forms['forms']:
        if x['status']!='pending-new-form':
            known[tuple(x['form'])].append(dict(manifest='v261',status=x['status'],policy=x.get('policy'),family=x.get('family')))
    for m,rs in [('v348',nat['form_joins']),('v347',price['form_joins'])]:
        for x in rs:known[tuple(x['form'])].append(dict(manifest=m,kind=x['kind']))
    for m,rs in [('v356',dp['joins']),('v360',sp['joins'])]:
        for x in rs:exact[tuple(x['form']),int(x['word'],8)].append(dict(manifest=m,first=x['first'],last=x['last']))
    for x in gap['joins']:exact[tuple(x['form']),int(x['word'],8)].append(dict(manifest='v454',first=x['first'],last=x['last']))
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    start=len(O['object_data'](O['words'](linkdir/'crt.dobj'))['text'])
    def task(x):
        n=x['cell'];d=w/n;d.mkdir()
        src=Path(roots[n]['assembly'])
        require(sha(src)==roots[n]['new_sha256'],'current assembly '+n)
        run([trace,'-B','-F','-C','-o',d/'root.dobj',src],d/'trace.log',d,env)
        require(sha(d/'root.dobj')==sha(src.parent/'new.dobj')==x['object_sha256'],'root '+n)
        o=O['object_data'](O['words'](d/'root.dobj'))
        kinds,rewrites=T['trace'](d/'trace.log',o['text']+o['data'])
        require('I' not in kinds[len(o['text']):],'instruction in data')
        image=linkdir/n/'guest.dxr';require(sha(image)==x['image_sha256'],'image')
        words=O['words'](image)
        linked=words[3+start:3+start+len(o['text'])]
        counts=F['form_counts'](o,kinds[:len(o['text'])],linked,True)
        rel={off for sec,typ,target,off,sym,add in o['relocs'] if sec==1}
        missing=Counter();matched=Counter();exact_words=Counter()
        for i,(word,kind) in enumerate(zip(linked,kinds)):
            if kind!='I':continue
            f=F['form'](word,i in rel,True)
            if f in known:matched[f]+=1
            elif (f,word) in exact:matched[f]+=1;exact_words[f,word]+=1
            else:missing[f,word]+=1
        require(sum(counts.values())==sum(matched.values())+sum(missing.values()),'classification extent')
        return dict(cell=n,status='PASS' if not missing else 'REVIEW_REQUIRED',object_sha256=x['object_sha256'],image_sha256=x['image_sha256'],trace_sha256=sha(d/'trace.log'),instructions=sum(counts.values()),forms=F['pairs'](counts),missing=[[list(f),'%012o'%word,k] for (f,word),k in sorted(missing.items())],exact_matches=[[list(f),'%012o'%word,k] for (f,word),k in sorted(exact_words.items())],text_noninstruction=len(o['text'])-sum(counts.values()))
    rows=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=3) as pool:
        for r in pool.map(task,changed):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if len(rows)%50==0 or r['status']!='PASS':print(len(rows),r['cell'],r['status'],len(r['missing']),flush=True)
    bind();counts=Counter();missing=Counter();ex=Counter()
    for r in rows:
        counts.update({tuple(f):n for f,n in r['forms']})
        missing.update({(tuple(f),word):n for f,word,n in r['missing']})
        ex.update({(tuple(f),word):n for f,word,n in r['exact_matches']})
    current={r['cell']:r for r in rows}
    previous={r['cell']:r for r in prior['rows']}
    require(len(previous)==924 and set(current)<=set(previous),'natural extent')
    totals=Counter();unjoined=Counter()
    for name,r in previous.items():
        z=current.get(name,r)
        totals.update({tuple(f):n for f,n in z['forms']})
        for f,word,n in z['missing']:
            if (tuple(f),int(word,8)) not in exact:unjoined[tuple(f),word]+=n
    oldlink={r['cell']:r for r in oldlinks['rows']};newlink={r['cell']:r for r in changed}
    merged=[newlink.get(n,r) for n,r in oldlink.items()]
    words=sum(sum(r['image_words']) for r in merged);steps=sum(r['steps'] for r in merged)
    oldwords=sum(sum(r['image_words']) for r in oldlink.values());oldsteps=sum(r['steps'] for r in oldlink.values())
    result=dict(schema='gcc-pdp6-natural-forms-v508',parents=ANCHORS,compiler_sha256=sha(cc),link_report_sha256=dep['reports']['rebind-v493']['sha256'],merged_forms=F['pairs'](totals),merged_instructions=sum(totals.values()),merged_missing=[[list(f),word,n] for (f,word),n in sorted(unjoined.items())],resident_words=words,aap_steps=steps,delta_words=words-oldwords,delta_steps=steps-oldsteps,script_sha256=sha(__file__),rows=rows,counts=dict(Counter(r['status'] for r in rows)),forms=F['pairs'](counts),instructions=sum(counts.values()),form_joins=[dict(form=list(f),instances=n,evidence=known.get(f,[])) for f,n in sorted(counts.items()) if f in known],exact_matches=[dict(form=list(f),word=word,instances=n,evidence=exact[f,int(word,8)]) for (f,word),n in sorted(ex.items())],missing=[dict(form=list(f),word=word,instances=n) for (f,word),n in sorted(missing.items())],full_cost_complete=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',result['counts'],len(counts),'forms',sum(counts.values()),'instructions',len(missing),'unjoined exact words',flush=True)
if __name__=='__main__':main()
