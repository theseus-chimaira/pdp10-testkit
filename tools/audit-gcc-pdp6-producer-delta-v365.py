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
 'PDP6-GCC-PHASE-G-CLEAN-CONTEXT-20261208-V364.json':'32337c783672fbc4c05d3fdf545520fd2c59f9c73eaeb9de27b2f7e1d40d41e5',
 'PDP6-GCC-PHASE-G-NATURAL-PRODUCER-20261208-V346.json':'f808b2ce33370a20db58fb7efcbb9c3775c4e92712a24793d09085f78632f2a4',
 'PDP6-GCC-PHASE-G-DEPLOYMENT-20261208-V333.json':'334b2edfee1483eac858ab8a68c75eed9af8fc0001b4be2eaed1c4eb5f9b5f03',
 'PDP6-GCC-PHASE-G-NATURAL-LINKED-PRICE-20261208-V348.json':'09100713f01779bcf3957eac764445de827ed6cc250bba1d71da006c7bc6f41c',
}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','candidate','work','output'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();prefix,cand,w=(x.resolve() for x in (a.prefix,a.candidate,a.work));w.mkdir()
    def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
    cur,prior,dep,nat=[load(M/n,h) for n,h in ANCHORS.items()];cw=Path(cur['work']);pw=Path(prior['work']);cc=cand/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';gcc=cand/'bin/pdp10-dec-none-gcc';src=cw/'source-v361/gcc/config/pdp10/pdp10.c';oldsrc=ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.c';oldhash='98ce553ab5bf0cece8a2c28720c1b5fbdb9254ec7fa06e5b318e1316a127e847'
    old=load(pw/'result.json',prior['report_sha256']);current=load(cw/'context-v362.json',cur['reports']['context-v362.json']);rows={r['cell']:r for r in current['rows'] if r['domain']=='natural'};meta={r['cell']:r for r in load(Path(nat['work'])/'linked.json',nat['reports']['linked.json'])['rows']};require(len(rows)==len(meta)==len(old['rows'])==924,'extent');require(set(rows)==set(meta)=={r['cell'] for r in old['rows']},'cells')
    inv=load(Path(dep['work'])/'inventory-v333.json',dep['reports']['inventory-v333.json']);names=defaultdict(list)
    for q in inv['definitions']:
        for g in q.get('generated',[]):
            if g['role']=='insn':names[g['name']].append(g)
    require(names,'empty annotation names')
    def bind():
        for k,h in cur['installed_sha256'].items():require(sha(prefix/k)==h and sha(cand/k)==(cur['candidate_cc1_sha256'] if k.endswith('/cc1') else h),'install '+k)
        for k,h in cur['tool_sha256'].items():require(sha(prefix/'bin'/k)==sha(cand/'bin'/k)==h,'tool '+k)
        for k,h in cur['generated_sha256'].items():require(sha(cw/'build-v361/gcc'/k)==h,'generated '+k)
        require(sha(src)==cur['candidate_source_sha256'] and sha(oldsrc)==oldhash,'backend source')
        require(sha(DERIVED)=='b24e1b94e9f1f9083d0a95dd4687016f4819f028c8fa8e77604c9353b144c97f' and sha(SCALAR)=='ce7a81abd9f6b8f5e72c0e5ad5f1a1fee9619f5865032156f54ef807d94b06a2','observers')
    bind();oldlines=oldsrc.read_text().splitlines();newlines=src.read_text().splitlines();sites={};observed={(r['caller'],r['site']) for x in old['rows'] for r in x['trace_rows']+(x['scalar_rows'] or [])}
    for caller,site in sorted(observed):
        if not site.startswith('pdp10.c:'):sites[caller,site]=(caller,site);continue
        n=int(site.split(':')[1]);context=oldlines[n-3:n+2];hits=[i+3 for i in range(len(newlines)-4) if newlines[i:i+5]==context];require(len(hits)==1,'ambiguous old source site '+site);sites[caller,site]=(caller,'pdp10.c:'+str(hits[0]))
    scalar=w/'scalar-v365.gdb.py';t=SCALAR.read_text();require(t.count(str(oldsrc))==1,'scalar source anchor');t=t.replace(str(oldsrc),str(src));scalar.write_text('import builtins\nfrom pathlib import Path\ndef scalar_print(*args, **kw):\n    builtins.print("SCALAR", *args, **kw)\nexec(compile('+repr(t)+', "scalar-v365", "exec"), {"print": scalar_print, "__name__": "scalar_observer"})\n')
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
            run([*args,'-ex','run '+shlex.join(cmd[1:]),cc],d,d/'trace.log');txt=(d/'trace.log').read_text();require('exited normally' in txt and 'TRACE_ERROR' not in txt and 'Python Exception' not in txt and 'Traceback' not in txt,'observer completion');require(sha(d/'oracle.s')==q['assembly_sha256'],'observed assembly');run([gcc,*flags[:-1],'annotated.s','-dP'],d,d/'annotated.log');run([cand/'bin/das','-B','-F','-C','-o','annotated.dobj','annotated.s'],d,d/'assemble.log');require(sha(d/'annotated.dobj')==q['object_sha256'],'annotated object');a=annotation(d/'annotated.s');oldann=Counter({tuple(k):v for k,v in x['annotation_counts']});derived=parse(txt,'',DF);sc=None if x['scalar_rows'] is None else parse(txt,'SCALAR ',SF);splits=[json.loads(l[6:]) for l in txt.splitlines() if l.startswith('SPLIT ')];late=[json.loads(l[5:]) for l in txt.splitlines() if l.startswith('LATE ')];r.update(status='PASS_OBSERVED',source_sha256=sha(d/'oracle.c'),assembly_sha256=sha(d/'oracle.s'),object_sha256=sha(d/'annotated.dobj'),annotation_sha256=sha(d/'annotated.s'),command_sha256=sha(d/'command.json'),trace_log_sha256=sha(d/'trace.log'),trace_rows=derived,scalar_rows=sc,split_rows=splits,late_rows=late,annotation_records=sum(a.values()),annotation_counts=[[list(k),v] for k,v in sorted(a.items())],annotation_delta=delta(oldann,a),derived_delta=delta(mapped(x['trace_rows'],DF),counter(derived,DF)),scalar_delta=None if sc is None else delta(mapped(x['scalar_rows'],SF),counter(sc,SF)),split_identical=splits==x['split_rows'],late_identical=late==x['late_rows'],root_changed=q['object_sha256']!=x['object_sha256'])
        except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
        B['atomic_json'](d/'result.json',r);return r
    # Interleave unchanged and changed examples before the full context sweep.
    order=sorted(old['rows'],key=lambda x:(x['cell'].split('-')[-1],x['cell']));state=dict(state='RUNNING',planned=924,completed=0,passed=0,failed=0,pid=os.getpid());B['atomic_json'](w/'status.json',state);results=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=2) as pool:
        for r in pool.map(task,order):
            results.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush();state.update(completed=len(results),passed=sum(x['status']=='PASS_OBSERVED' for x in results),failed=sum(x['status']=='FAIL' for x in results));B['atomic_json'](w/'status.json',state)
            if len(results)%24==0 or r['status']=='FAIL':print(state,r['cell'],r.get('error',''),flush=True)
    bind();ok=[r for r in results if r['status']=='PASS_OBSERVED'];summary=dict(cells=len(ok),annotations=sum(r['annotation_records'] for r in ok),changed_roots=sum(r['root_changed'] for r in ok),derived_delta_cells=sum(any(r['derived_delta'].values()) for r in ok),scalar_delta_cells=sum(r['scalar_delta'] is not None and any(r['scalar_delta'].values()) for r in ok),annotation_delta_cells=sum(any(r['annotation_delta'].values()) for r in ok),split_delta_cells=sum(not r['split_identical'] for r in ok),late_delta_cells=sum(not r['late_identical'] for r in ok));report=dict(schema='gcc-pdp6-producer-delta-v365',parent_sha256=ANCHORS,script_sha256=sha(__file__),candidate_cc1_sha256=cur['candidate_cc1_sha256'],scalar_wrapper_sha256=sha(scalar),site_maps=[[list(k),list(v)] for k,v in sorted(sites.items())],summary=summary,rows=results,classification_changed=False,full_context_complete=False,guest_runs=0)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    state.update(state='COMPLETE' if len(ok)==924 else 'REVIEW_REQUIRED',report_sha256=sha(a.output),summary=summary);B['atomic_json'](w/'status.json',state);print(state,flush=True)


if __name__=='__main__':main()
