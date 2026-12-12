#!/usr/bin/env python3
"""Bind final RTL annotation counts to the installed V489 natural corpus.

Keep the ordinary target object identity and intermediate producer
observations distinct. This is a final annotation audit, not a new
guest sweep or an inference about unchanged intermediate RTL.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-producer-delta-v448.py'))
sha,require=V['sha'],V['require']
def load(p,h):
    require(sha(p)==h,'anchor '+str(p));return json.loads(Path(p).read_text())
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','producer','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();p=a.prefix.resolve();w=a.work.resolve();w.mkdir()
    dep=load(M/'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json','fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f')
    sys=load(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    cand=load(M/'PDP6-GCC-PHASE-G-WIDE-COEFFICIENT-20261209-V443.json','c6b4ee3fd0fb001e1344bbbe8a2f0b4d68ccdd6e086e02d5d5506b5c3b362bd7')
    ev=load(M/'PDP6-GCC-PHASE-G-CURRENT-EVIDENCE-20261209-V457.json','65f46933251d3bd965f43c499a1117f846dc8793d7d4033dffd4fd8b524571ce')
    cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';gcc=p/'bin/pdp10-dec-none-gcc'
    def bind():
        require(sha(cc)==dep['compiler_sha256'],'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
    bind()
    inv=load(Path(cand['reports']['inventory']['path']),cand['reports']['inventory']['sha256'])
    names=defaultdict(list)
    for r in inv['definitions']:
        for g in r.get('generated',[]):
            if g['role']=='insn':names[g['name']].append(g)
    for f,h in dep['generated_sha256'].items():require(sha(Path(dep['work'])/'build-v489/gcc'/f)==h==cand['generated_sha256'][f],'generated '+f)
    b=Path(cand['work'])
    old=load(b/'producer-v448.json',ev['reports']['producer-v448']['sha256'])
    oldrows={r['cell']:r for r in old['rows']}
    link=load(b/'link-v450.json',ev['reports']['link-v450']['sha256'])
    roots={r['cell']:r['object_sha256'] for r in link['rows']}
    cur=load(Path(dep['reports']['rebind-v493']['path']),dep['reports']['rebind-v493']['sha256'])
    changes={r['cell']:r['object_sha256'] for r in cur['changed_packed_links']}
    roots.update(changes)
    pr=json.loads(a.producer.read_text())
    require(pr['candidate_cc1_sha256']==sha(cc) and pr['summary']['cells']==16 and pr['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-producer-delta-v502.py'),'producer')
    producer={r['cell']:r for r in pr['rows']};require(set(producer)==set(changes),'changed cell extent')
    cp=Path(dep['corpus']['path']);require(sha(cp)==dep['corpus']['sha256'],'corpus')
    cells=[r for r in map(json.loads,cp.read_text().splitlines()) if r['domain']=='natural']
    require(len(cells)==len(roots)==len(oldrows)==924,'domain')
    pat=V['V']['N']['PAT']
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH','SIMH_PDP6','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    def run(cmd,d,log):
        with log.open('wb') as f:subprocess.run(cmd,cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=120)
    def task(r):
        name=r['cell'];d=w/name;d.mkdir()
        result=dict(cell=name,status='FAIL')
        try:
            src=Path(r['source']);require(sha(src)==r['source_sha256']==oldrows[name]['source_sha256'],'source')
            require(sha(Path(r['assembly']))==r['new_sha256'],'ordinary assembly')
            (d/'oracle.c').write_bytes(src.read_bytes())
            run([gcc,*r['args'],'oracle.c','-o','annotated.s','-dP'],d,d/'compile.log')
            run([p/'bin/das','-B','-F','-C','-o','annotated.dobj','annotated.s'],d,d/'assemble.log')
            require(sha(d/'annotated.dobj')==roots[name],'target object')
            ann=Counter()
            for l in (d/'annotated.s').read_text().splitlines():
                m=pat.search(l)
                if not m:require('[length = ' not in l,'unparsed annotation');continue
                _,n,alt,length=m.groups()
                matches=[g for g in names.get(n,[]) if (alt is None and g['alternatives']<=1) or (alt is not None and g['alternatives']>1 and 1<=int(alt)<=g['alternatives'])]
                require(len(matches)==1,'unresolved annotation '+l)
                ann[matches[0]['code'],0 if alt is None else int(alt)-1,int(length)]+=1
            prev=Counter({tuple(k):v for k,v in oldrows[name]['annotation_counts']})
            if name in producer:require(ann==Counter({tuple(k):v for k,v in producer[name]['annotation_counts']}),'changed producer annotation')
            result.update(status='PASS',object_sha256=roots[name],annotation_sha256=sha(d/'annotated.s'),annotation_records=sum(ann.values()),annotation_counts=[[list(k),v] for k,v in sorted(ann.items())],annotation_delta=V['delta'](prev,ann),object_changed=name in changes)
        except Exception as e:result.update(error=str(e),traceback=traceback.format_exc())
        return result
    rows=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=3) as pool:
        for r in pool.map(task,cells):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if len(rows)%50==0 or r['status']!='PASS':print(len(rows),r['cell'],r['status'],r.get('error',''),flush=True)
    bind()
    ok=[r for r in rows if r['status']=='PASS'];counts=Counter()
    for r in ok:counts.update({tuple(k):v for k,v in r['annotation_counts']})
    report=dict(schema='gcc-pdp6-current-annotations-v506',compiler_sha256=sha(cc),script_sha256=sha(__file__),producer_sha256=sha(a.producer),rows=rows,counts=dict(Counter(r['status'] for r in rows)),annotations=sum(counts.values()),alternatives=len({k[:2] for k in counts}),annotation_delta_cells=sum(any(r['annotation_delta'].values()) for r in ok),full_context_complete=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',report['counts'],report['annotations'],report['alternatives'],report['annotation_delta_cells'],flush=True)
    require(len(ok)==924,'review required')
if __name__=='__main__':main()
