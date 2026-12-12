#!/usr/bin/env python3
"""Observe current producer and annotation contexts without reclassification.

Even an identical final object can have different intermediate RTL. Replay
existing observers, with the scalar anchor bound to the clean source.
Retain ordinary guest evidence, and explicitly record context deltas.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import shlex
import subprocess
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-natural-producer-v344.py'))
require,parse,counter,delta,DF,SF,DERIVED,SCALAR,B=(V[k] for k in ('require','parse','counter','delta','DF','SF','DERIVED','SCALAR','B'))
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
ANCHORS={
 'PDP6-GCC-PHASE-G-PRODUCER-LENGTH-20261208-V368.json':'7891d0b51fba5018e3dba92f9b45669dd27634f2bff86d8d93d859628d3b73e0',
 'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json':'b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042',
 'PDP6-GCC-PHASE-G-WIDE-COEFFICIENT-20261209-V443.json':'c6b4ee3fd0fb001e1344bbbe8a2f0b4d68ccdd6e086e02d5d5506b5c3b362bd7',
 'PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json':'09100713f01779bcf3957eac764445de827ed6cc250bba1d71da006c7bc6f41c',
}



def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','candidate','work','output'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=3)
    a=p.parse_args();prefix,cand,w=(x.resolve() for x in (a.prefix,a.candidate,a.work));w.mkdir()
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    prior,system,cur,nat=[load(M/n,h) for n,h in ANCHORS.items()]
    cw=Path(prior['work']);pw=cw/'producer-v365'
    dep=load(M/'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json','fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f')
    current_dep=load(M/'PDP6-GCC-PHASE-G-ABSOLUTE-BYTE-CONTEXT-20261209-V536.json','0f5100d3d709e58312a183c1fedc3d90488efb2ad8eb02b161213c2ea9738493')
    system['files']=current_dep['installed_files'];system['compiler_sha256']=current_dep['compiler_sha256']
    build=Path.home()/'tmp/gcc-phase-g-absolute-byte-v528.YtM5o3MV';cc=cand/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';gcc=cand/'bin/pdp10-dec-none-gcc'
    src=build/'source-v531/gcc/config/pdp10/pdp10.c'
    oldsrc=cw/'source-v361/gcc/config/pdp10/pdp10.c'
    old=load(cw/'producer-v365.json',prior['reports']['producer-v365.json'])
    rows={r['cell']:r for r in old['rows']}
    meta={r['cell']:r for r in load(Path(nat['work'])/'linked.json',nat['reports']['linked.json'])['rows']}
    require(len(rows)==len(meta)==924 and set(rows)==set(meta),'extent')
    corpus=Path(dep['corpus']['path']);require(sha(corpus)==dep['corpus']['sha256'],'current corpus')
    natural={r['cell']:r for r in map(json.loads,corpus.read_text().splitlines()) if r['domain']=='natural'}
    changes={n:r for n,r in natural.items() if r['status']=='OBJECT_CHANGED'}
    require(len(changes)==16 and set(changes)<=set(rows),'changed domain')
    current=load(Path(dep['reports']['rebind-v493']['path']),dep['reports']['rebind-v493']['sha256'])
    objects={r['cell']:r['object_sha256'] for r in current['changed_packed_links']}
    require(set(objects)==set(changes),'changed root join')
    v510=load(M/'PDP6-GCC-PHASE-G-CURRENT-CONTEXT-20261209-V510.json','b143c075c1b94ff254ac1d1b9aedd95b5d5cf40372abd2d72920662108e6343d')
    annref=v510['reports']['annotation-v506'];ann=load(Path(annref['path']),annref['sha256'])
    require(ann['counts']=={'PASS':924} and ann['compiler_sha256']==dep['compiler_sha256'],'current annotations')
    expected={r['cell']:r for r in ann['rows']}
    require(set(expected)==set(natural)==set(rows),'current domain')
    require(all(expected[n]['object_sha256']==h for n,h in objects.items()),'changed object identity')
    objects={n:r['object_sha256'] for n,r in expected.items()}
    v429=load(Path(cur['work'])/'producer-v448.json','d36e904d9c09624f48d82fb40bc84db62b28050ef10e8bf1e294e91e3038a1e3')
    historical={r['cell']:r for r in v429['rows']}
    require(set(historical)==set(natural) and v429['summary']['cells']==924,'v429 domain')


    inv=load(Path(cur['reports']['inventory']['path']),cur['reports']['inventory']['sha256']);names=defaultdict(list)
    for q in inv['definitions']:
        for g in q.get('generated',[]):
            if g['role']=='insn':names[g['name']].append(g)
    require(names,'empty annotation names')
    def bind():
        for k,h in system['files'].items():require(sha(prefix/k)==sha(cand/k)==h,'install '+k)
        # KCC has independently advanced to v178; this GCC-only replay
        # never invokes it. All actually used tool binaries must match.
        for k,h in system['tool_sha256'].items():
            if k!='kcc':require(sha(prefix/'bin'/k)==sha(cand/'bin'/k)==h,'tool '+k)
        require(sha(cc)==system['compiler_sha256']==sha(build/'build-v531/gcc/cc1'),'compiler')
        require(sha(src)==current_dep['source_sha256']['gcc/config/pdp10/pdp10.c'],'backend source')
        require(sha(DERIVED)=='b24e1b94e9f1f9083d0a95dd4687016f4819f028c8fa8e77604c9353b144c97f' and sha(SCALAR)=='ce7a81abd9f6b8f5e72c0e5ad5f1a1fee9619f5865032156f54ef807d94b06a2','observers')
    bind();sites={};observed={(r['caller'],r['site']) for x in old['rows'] for r in x['trace_rows']+(x['scalar_rows'] or [])}
    for caller,site in sorted(observed):
        name,n=site.split(':');n=int(n)
        if name=='pdp10.c':before,after=oldsrc,src
        elif name=='insn-recog.c':before,after=cw/'build-v361/gcc'/name,build/'build-v531/gcc'/name
        else:raise ValueError('unknown source '+site)
        oldlines=before.read_text().splitlines();newlines=after.read_text().splitlines()
        # Generated recognizer can contain repeated lines; require a
        # unique unchanged surrounding sequence, with adaptive radius.
        import re
        def normalized(lines):
            if name=='insn-recog.c':
                return [re.sub(r'\bL\d+\b','L#',l) for l in lines]
            return lines
        left,right=normalized(oldlines),normalized(newlines)
        hits=[]
        for radius in (2,4,8,16,32):
            ctx=left[n-1-radius:n+radius]
            hits=[i+radius+1 for i in range(len(right)-len(ctx)+1) if right[i:i+len(ctx)]==ctx]
            if len(hits)==1:break
        if len(hits)!=1 and caller=='peephole2_1' and name=='insn-recog.c':
            oldcall=next(l.strip() for l in oldlines[n-1:n+12] if 'tem = gen_peephole2_' in l)
            target=[i for i,l in enumerate(newlines) if l.strip()==oldcall]
            require(len(target)==1,'generator anchor '+site)
            candidates=[i+1 for i in range(target[0]-10,target[0]) if newlines[i]==oldlines[n-1]]
            require(len(candidates)==1,'predicate anchor '+site)
            hits=candidates
        require(len(hits)==1,'ambiguous old source site '+site)
        sites[caller,site]=(caller,name+':'+str(hits[0]))
    scalar=w/'scalar-v448.gdb.py';t=SCALAR.read_text()
    anchor=str(ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.c')
    require(t.count(anchor)==1,'scalar source anchor')
    t=t.replace(anchor,str(src))
    scalar.write_text('import builtins\nfrom pathlib import Path\ndef scalar_print(*args, **kw):\n    builtins.print("SCALAR", *args, **kw)\nexec(compile('+repr(t)+', "scalar-v448", "exec"), {"print": scalar_print, "__name__": "scalar_observer"})\n')
    env=dict(os.environ,PDP10_PREFIX=str(cand),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    def run(args,d,log):
        with log.open('wb') as f:subprocess.run(list(map(str,args)),cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=360)
    def mapped(rows,fields):
        out=Counter()
        for r in rows:
            q=dict(r);q['caller'],q['site']=sites[q['caller'],q['site']];out[tuple(q[k] for k in fields[:-1])]+=q['count']
        return out
    def annotation(f):
        out=Counter()
        for l in f.read_text().splitlines():
            m=V['N']['PAT'].search(l)
            if not m:require('[length = ' not in l,'unparsed annotation');continue
            _,name,alt,length=m.groups();matches=[g for g in names.get(name,[]) if (alt is None and g['alternatives']<=1) or (alt is not None and g['alternatives']>1 and 1<=int(alt)<=g['alternatives'])];require(len(matches)==1,'unresolved annotation '+l);out[matches[0]['code'],0 if alt is None else int(alt)-1,int(length)]+=1
        return out
    def task(x):
        n=x['cell'];d=w/n;d.mkdir();r=dict(cell=n,status='FAIL')
        try:
            q=rows[n];z=meta[n];s=cw/'context-v362/natural'/n;require(sha(s/'oracle.c')==q['source_sha256']==x['source_sha256'],'source');require(sha(pw/n/'trace.log')==x['trace_log_sha256'] and sha(pw/n/'annotated.s')==x['annotation_sha256'],'prior observer');(d/'oracle.c').write_bytes((s/'oracle.c').read_bytes());flags=['-march='+z['arch'],'-mlong-long-%dbit'%z['bits'],'-'+z['opt'],'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-S','oracle.c','-o','oracle.s'];driver=subprocess.check_output([gcc,'-###',*flags],cwd=d,env=env,stderr=subprocess.STDOUT,text=True,timeout=60);cmds=[shlex.split(l) for l in driver.splitlines() if l.startswith(' ') and '/cc1' in l];require(len(cmds)==1 and Path(cmds[0][0]).resolve()==cc.resolve(),'driver');cmd=cmds[0];(d/'command.json').write_text(json.dumps(cmd)+'\n');args=['gdb','-nx','-batch','-ex','set pagination off','-ex','set confirm off','-ex','source '+str(DERIVED)]
            if x['scalar_rows'] is not None:args+=['-ex','source '+str(scalar)]
            run([*args,'-ex','run '+shlex.join(cmd[1:]),cc],d,d/'trace.log');txt=(d/'trace.log').read_text();require('exited normally' in txt and 'TRACE_ERROR' not in txt and 'Python Exception' not in txt and 'Traceback' not in txt,'observer completion');require(sha(d/'oracle.s')==natural[n]['new_sha256'],'observed assembly');run([gcc,*flags[:-1],'annotated.s','-dP'],d,d/'annotated.log');run([cand/'bin/das','-B','-F','-C','-o','annotated.dobj','annotated.s'],d,d/'assemble.log');require(sha(d/'annotated.dobj')==objects[n],'annotated object');a=annotation(d/'annotated.s');require(a==Counter({tuple(k):v for k,v in expected[n]['annotation_counts']}),'current annotation counts');oldann=Counter();
            for k,v in x['annotation_counts']:
                c,alt,length=k;require(c!=187 or alt in (1,2),'retired DIV observed');oldann[c,alt-1 if c==187 else alt,length]+=v;derived=parse(txt,'',DF);sc=None if x['scalar_rows'] is None else parse(txt,'SCALAR ',SF);splits=[json.loads(l[6:]) for l in txt.splitlines() if l.startswith('SPLIT ')];late=[json.loads(l[5:]) for l in txt.splitlines() if l.startswith('LATE ')];r.update(status='PASS_OBSERVED',source_sha256=sha(d/'oracle.c'),assembly_sha256=sha(d/'oracle.s'),object_sha256=sha(d/'annotated.dobj'),annotation_sha256=sha(d/'annotated.s'),command_sha256=sha(d/'command.json'),trace_log_sha256=sha(d/'trace.log'),trace_rows=derived,scalar_rows=sc,split_rows=splits,late_rows=late,annotation_records=sum(a.values()),annotation_counts=[[list(k),v] for k,v in sorted(a.items())],annotation_delta=delta(oldann,a),derived_delta=delta(mapped(x['trace_rows'],DF),counter(derived,DF)),scalar_delta=None if sc is None else delta(mapped(x['scalar_rows'],SF),counter(sc,SF)),split_identical=splits==x['split_rows'],late_identical=late==x['late_rows'],root_changed=objects[n]!=x['object_sha256'])
            previous=historical[n]
            r['v429_derived_delta']=delta(counter(previous['trace_rows'],DF),counter(derived,DF))
            r['v429_scalar_delta']=None if sc is None else delta(counter(previous['scalar_rows'],SF),counter(sc,SF))
            r['v429_split_identical']=splits==previous['split_rows']
            r['v429_late_identical']=late==previous['late_rows']
        except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
        B['atomic_json'](d/'result.json',r);return r
    # Interleave unchanged and changed examples before the full context sweep.
    order=sorted([x for x in old['rows'] ],key=lambda x:(x['cell'].split('-')[-1],x['cell']));state=dict(state='RUNNING',planned=924,completed=0,passed=0,failed=0,pid=os.getpid());B['atomic_json'](w/'status.json',state);results=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for r in pool.map(task,order):
            results.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush();state.update(completed=len(results),passed=sum(x['status']=='PASS_OBSERVED' for x in results),failed=sum(x['status']=='FAIL' for x in results));B['atomic_json'](w/'status.json',state)
            if len(results)%24==0 or r['status']=='FAIL':print(state,r['cell'],r.get('error',''),flush=True)
    bind();ok=[r for r in results if r['status']=='PASS_OBSERVED'];summary=dict(cells=len(ok),annotations=sum(r['annotation_records'] for r in ok),changed_roots=sum(r['root_changed'] for r in ok),derived_delta_cells=sum(any(r['derived_delta'].values()) for r in ok),scalar_delta_cells=sum(r['scalar_delta'] is not None and any(r['scalar_delta'].values()) for r in ok),annotation_delta_cells=sum(any(r['annotation_delta'].values()) for r in ok),split_delta_cells=sum(not r['split_identical'] for r in ok),late_delta_cells=sum(not r['late_identical'] for r in ok));summary.update(v429_derived_delta_cells=sum(any(r['v429_derived_delta'].values()) for r in ok),v429_scalar_delta_cells=sum(r['v429_scalar_delta'] is not None and any(r['v429_scalar_delta'].values()) for r in ok),v429_split_delta_cells=sum(not r['v429_split_identical'] for r in ok),v429_late_delta_cells=sum(not r['v429_late_identical'] for r in ok));report=dict(schema='gcc-pdp6-producer-replay-v539',parent_sha256=dict(ANCHORS,**{'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json':'fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f'}),script_sha256=sha(__file__),candidate_cc1_sha256=system['compiler_sha256'],scalar_wrapper_sha256=sha(scalar),site_maps=[[list(k),list(v)] for k,v in sorted(sites.items())],summary=summary,rows=results,classification_changed=False,full_context_complete=False,guest_runs=0)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    state.update(state='COMPLETE' if len(ok)==924 else 'REVIEW_REQUIRED',report_sha256=sha(a.output),summary=summary);B['atomic_json'](w/'status.json',state);print(state,flush=True)


if __name__=='__main__':main()
