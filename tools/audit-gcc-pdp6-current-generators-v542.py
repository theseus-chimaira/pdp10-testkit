#!/usr/bin/env python3
"""Replay the frozen V492 compiler-only corpus with the V489 emitter observer.

Reuse the exact V432 generated emitter wrapper only after proving the
underlying generated source is identical.  Reproduce the unmodified V489
link first.  Compare observed executable objects to the current ordinary
compilation, never infer RTL reachability from unchanged objects alone.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shlex
import shutil
import subprocess
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-candidate-lowering-v432.py'))
sha,require=V['sha'],V['require']
def read(p,h):
    require(sha(p)==h,'anchor '+str(p));return json.loads(Path(p).read_text())

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=3)
    a=ap.parse_args();p=a.prefix.resolve();w=a.work.resolve();w.mkdir()
    dep=read(M/'PDP6-GCC-PHASE-G-ABSOLUTE-BYTE-CONTEXT-20261209-V536.json','0f5100d3d709e58312a183c1fedc3d90488efb2ad8eb02b161213c2ea9738493')
    sys=read(M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    cand=read(M/'PDP6-GCC-PHASE-G-WIDE-COEFFICIENT-20261209-V443.json','c6b4ee3fd0fb001e1344bbbe8a2f0b4d68ccdd6e086e02d5d5506b5c3b362bd7')
    cc=p/V['LIB']/'cc1' if V['LIB'].name!='cc1' else p/V['LIB']
    gcc=p/'bin/pdp10-dec-none-gcc'
    b=(Path.home()/'tmp/gcc-phase-g-absolute-byte-v528.YtM5o3MV')/'build-v531/gcc';old=Path(cand['work'])
    def bind():
        require(sha(cc)==dep['compiler_sha256']==sha(b/'cc1'),'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
        for k,h in dep['generated_sha256'].items():require(sha(b/k)==h==cand['generated_sha256'][k],'generated '+k)
    bind()
    oldreport=read(Path(cand['reports']['corpus']['path']),cand['reports']['corpus']['sha256'])
    require(sha(b/'insn-emit.c')==sha(old/'build-v429/gcc/insn-emit.c'),'same emitter')
    source=old/'corpus-v432/observer/insn-emit.c'
    require(sha(source)==oldreport['observer_source_sha256'],'prior wrapper')
    obs=w/'observer';obs.mkdir()
    shutil.copyfile(source,obs/'insn-emit.c')
    shutil.copyfile(b/'libbackend.a',obs/'libbackend.a')
    cmds=[shlex.split(l) for l in ((Path.home()/'tmp/gcc-phase-g-absolute-byte-v528.YtM5o3MV')/'build-v531.log').read_text().replace('\\\n',' ').splitlines() if l.startswith('cc ')]
    link=next(c for c in cmds if '-o' in c and c[c.index('-o')+1]=='cc1')
    plain=list(link);plain[plain.index('-o')+1]=str(obs/'plain-cc1')
    link[link.index('-o')+1]=str(obs/'cc1');link[link.index('libbackend.a')]=str(obs/'libbackend.a')
    compile=next(c for c in cmds if '-c' in c and c[-1]=='insn-emit.o')
    compile=[str(obs/'insn-emit.c') if x=='insn-emit.c' else str(obs/'insn-emit.o') if x=='insn-emit.o' else x for x in compile]
    commands=[plain,compile,['ar','r',str(obs/'libbackend.a'),str(obs/'insn-emit.o')],['ranlib',str(obs/'libbackend.a')],link]
    with (obs/'build.log').open('wb') as f:
        for i,cmd in enumerate(commands):
            subprocess.run(cmd,cwd=b,stdout=f,stderr=subprocess.STDOUT,check=True)
            if i==0:require(sha(obs/'plain-cc1')==sha(cc),'exact relink')
    (obs/'commands.json').write_text(json.dumps(commands,indent=2)+'\n')
    print('PASS exact V489 relink and emitter observer',sha(obs/'cc1'),flush=True)
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH','SIMH_PDP6','CPATH','C_INCLUDE_PATH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    driver=[gcc,'-B'+str(obs)+'/']
    require(Path(subprocess.check_output([*driver,'-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==(obs/'cc1').resolve(),'selector')
    cp=Path(dep['corpus']['corpus-v534']['path']);require(sha(cp)==dep['corpus']['corpus-v534']['sha256'],'ordinary corpus')
    jobs=list(map(json.loads,cp.read_text().splitlines()))
    require(len(jobs)==1386 and not any(r['status']=='ERROR' for r in jobs),'domain')
    parent={(r['domain'],r['cell']):r for r in oldreport['rows']}
    require(len(parent)==1386,'prior domain')
    def task(r):
        domain,n=r['domain'],r['cell'];d=w/'audit'/domain/n;d.mkdir(parents=True)
        out=dict(domain=domain,cell=n,status='FAIL')
        try:
            src=Path(r['source']);ref=Path(r['assembly'])
            require(sha(src)==r['source_sha256'] and sha(ref)==r['new_sha256'],'source and ordinary assembly')
            inp=src
            if domain!='floating':
                inp=Path(src.name);(d/inp).write_bytes(src.read_bytes())
            dst=d/ref.name
            with (d/'observer.log').open('wb') as f:
                subprocess.run([*driver,*r['args'],inp,'-o',dst.name],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=120)
            status='EXACT'
            if sha(dst)!=sha(ref):
                require(domain=='lowering' and V['NORMALIZE'](dst.read_text())==V['NORMALIZE'](ref.read_text()),'observer executable assembly')
                objects=[]
                for name,s in (('observer',dst),('ordinary',ref)):
                    f=d/(name+'.dobj');subprocess.run([p/'bin/pdp10-dec-none-as','-c','-o',f,s],cwd=d,env=env,check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=60)
                    objects.append(sha(f))
                require(objects[0]==objects[1],'observer object')
                status='DEBUG_ONLY'
            counts=Counter()
            for line in (d/'observer.log').read_text().splitlines():
                if not line.startswith('LOWER370 '):continue
                m=re.fullmatch(r'LOWER370 (\d+) ([01])',line)
                require(m is not None,'event syntax');counts[tuple(map(int,m.groups()))]+=1
            require(counts,'no generator events')
            prev=Counter({(c,v):k for c,v,k in parent[domain,n]['counts']})
            out.update(status='PASS',compiler_equivalence=status,source_sha256=sha(src),ordinary_assembly_sha256=sha(ref),observed_assembly_sha256=sha(dst),trace_sha256=sha(d/'observer.log'),counts=[[c,v,k] for (c,v),k in sorted(counts.items())],events=sum(counts.values()),events_identical=counts==prev)
        except Exception as e:out.update(error=str(e),traceback=traceback.format_exc())
        return out
    rows=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for r in pool.map(task,jobs):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if len(rows)%100==0 or r['status']!='PASS':print(len(rows),r['cell'],r['status'],r.get('error',''),flush=True)
    bind()
    ok=[r for r in rows if r['status']=='PASS'];total=Counter()
    for r in ok:total.update({(c,v):k for c,v,k in r['counts']})
    original=read(M/'PDP6-GCC-PHASE-G-LOWERING-REACH-20261208-V371.json','56a9964e40e528d0c8b318b6f4a18bc8716df7da40717f3e07178317e79d9fce')
    groups=read(Path(original['work'])/'reach-v371.json',original['reports']['reach-v371.json'])['groups']
    codes={g['code'] for g in groups};require(len(codes)==104 and {c for c,v in total}<=codes,'generator extent')
    report=dict(schema='gcc-pdp6-current-generators-v542',compiler_sha256=sha(cc),script_sha256=sha(__file__),ordinary_corpus_sha256=sha(cp),observer_source_sha256=sha(obs/'insn-emit.c'),observer_sha256=sha(obs/'cc1'),unmodified_relink_sha256=sha(obs/'plain-cc1'),rows=rows,counts=dict(Counter(r['status'] for r in rows)),compiler_counts=dict(Counter(r['compiler_equivalence'] for r in ok)),events=sum(total.values()),event_delta_cells=sum(not r['events_identical'] for r in ok),observed_nonnull=sorted(c for c in codes if total[c,1]),remaining=sorted(c for c in codes if not total[c,1]),full_context_complete=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',report['counts'],report['compiler_counts'],report['events'],report['event_delta_cells'],'observed',len(report['observed_nonnull']),'remaining',report['remaining'],flush=True)
    require(len(ok)==1386,'review required')
if __name__=='__main__':main()
