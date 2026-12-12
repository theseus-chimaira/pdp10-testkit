#!/usr/bin/env python3
"""Replay final printer boundaries of the frozen v363 profiles on system v429.

Capture actual selected attributes and inline instruction ranges, rather
than treating maximum default lengths as emitted word counts.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import shlex
import shutil
import subprocess
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-length-rebind-v283.py'))
sha,require=V['sha'],V['require']
ANCHORS={
 'PDP6-GCC-PHASE-G-PRODUCER-LENGTH-20261208-V368.json':'7891d0b51fba5018e3dba92f9b45669dd27634f2bff86d8d93d859628d3b73e0',
 'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json':'b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042',
 'PDP6-GCC-PHASE-G-WIDE-COEFFICIENT-20261209-V443.json':'c6b4ee3fd0fb001e1344bbbe8a2f0b4d68ccdd6e086e02d5d5506b5c3b362bd7',
}
def load(f,h):
    require(sha(f)==h,'anchor '+str(f))
    return json.loads(Path(f).read_text())
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();p=a.prefix.resolve();w=a.work.resolve();w.mkdir()
    prior,sys,cur=[load(M/n,h) for n,h in ANCHORS.items()]
    dep=load(M/'PDP6-GCC-PHASE-G-ABSOLUTE-BYTE-CONTEXT-20261209-V536.json','0f5100d3d709e58312a183c1fedc3d90488efb2ad8eb02b161213c2ea9738493')
    sys['files']=dep['installed_files'];sys['compiler_sha256']=dep['compiler_sha256']
    old=Path(prior['work']);b=Path.home()/'tmp/gcc-phase-g-absolute-byte-v528.YtM5o3MV';cc=p/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    def bind():
        require(sha(cc)==sys['compiler_sha256']==sha(b/'build-v531/gcc/cc1'),'compiler')
        for k,h in sys['files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
        require(sha(b/'source-v531/gcc/final.c')==sha(old/'source-v361/gcc/final.c')=='f4b555f4b74b1824023461796a0b661a81c10a05c6f0bd9d884f864684b67fb9','printer source')
    bind()
    # Reproduce the exact complete cc1 link before modifying a single
    # final printer compilation unit. Production binary is untouched.
    build=b/'build-v531/gcc';source=b/'source-v531/gcc/final.c'
    obs=w/'observer';obs.mkdir()
    t=source.read_text()
    start='\ttemplate = get_insn_template (insn_code_number, insn);'
    end='\t/* Emit information for vtable gc.  */'
    require(t.count(start)==t.count(end)==1,'printer boundaries')
    startfrag=ROOT/'support/gcc/phase-g-final-length-start-v455.inc'
    endfrag=ROOT/'support/gcc/phase-g-final-length-end-v455.inc'
    src=obs/'final.c'
    src.write_text(t.replace(start,startfrag.read_text()+start).replace(end,endfrag.read_text()+end))
    cmds=[shlex.split(l) for l in (b/'build-v531.log').read_text().replace('\\\n',' ').splitlines() if l.startswith('cc ')]
    link=next(c for c in cmds if '-o' in c and c[c.index('-o')+1]=='cc1')
    plain=list(link);plain[plain.index('-o')+1]=str(obs/'plain-cc1')
    link[link.index('-o')+1]=str(obs/'cc1')
    compile=next(c for c in cmds if '-c' in c and c[-1]=='final.o')
    obj=obs/'final.o'
    compile=[str(src) if c.endswith('/final.c') else str(obj) if c=='final.o' else c for c in compile]
    lib=obs/'libbackend.a';shutil.copyfile(build/'libbackend.a',lib)
    link[link.index('libbackend.a')]=str(lib)
    commands=[plain,compile,['ar','r',str(lib),str(obj)],['ranlib',str(lib)],link]
    with (obs/'build.log').open('wb') as f:
        for i,cmd in enumerate(commands):
            subprocess.run(cmd,cwd=build,stdout=f,stderr=subprocess.STDOUT,check=True)
            if i==0:require(sha(obs/'plain-cc1')==sha(cc),'exact plain relink')
    (obs/'commands.json').write_text(json.dumps(commands,indent=2)+'\n')
    hist=load(old/'length-v363.json',prior['reports']['length-v363.json'])
    require(len(hist['rows'])==56 and hist['calls']==119955,'extent')
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
    def run(cmd,d,log,timeout=360):
        with log.open('wb') as f:subprocess.run(list(map(str,cmd)),cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=timeout)
    env.pop('PDP10_PHASE_G_LENGTH_V455',None)
    def task(x):
        kind,n=x['kind'],x['cell'];s=old/'length-v363'/kind/n;d=w/kind/n;d.mkdir(parents=True)
        r=dict(kind=kind,cell=n,status='FAIL')
        try:
            for f,k in [('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('root.dobj','object_sha256'),('trace.log','trace_sha256'),('boundaries.json','boundaries_sha256')]:
                require(sha(s/f)==x[k],'old artifact '+f)
            (d/'oracle.c').write_bytes((s/'oracle.c').read_bytes())
            cmd=json.loads((s/'command.json').read_text())[1:]
            t=(s/'trace.gdb').read_text()
            pre=t[:t.index('\nrun ')+1]
            require(shlex.split(t.split('\nrun ',1)[1])==cmd,'old trace command')
            (d/'trace.gdb').write_text(pre+'run '+shlex.join(cmd)+'\n')
            run([cc,*cmd],d,d/'plain.log',120)
            (d/'oracle.s').rename(d/'plain.s')
            # Disabled observer must also reproduce production assembly.
            run([obs/'cc1',*cmd],d,d/'disabled.log',120)
            require(sha(d/'oracle.s')==sha(d/'plain.s'),'disabled observer assembly')
            with (d/'trace.log').open('wb') as f:
                subprocess.run([obs/'cc1',*cmd],cwd=d,env=dict(env,PDP10_PHASE_G_LENGTH_V455='1'),stdout=f,stderr=subprocess.STDOUT,check=True,timeout=120)
            require(sha(d/'oracle.s')==sha(d/'plain.s'),'observer assembly')
            rows=V['trace'](d);require(rows,'no boundaries')
            # Cross-check independently finished GDB profiles if present.
            gdb=Path(cur['work'])/'length-v449'/kind/n/'boundaries.json'
            gdb_equal=None
            if gdb.is_file():
                gdb_equal=rows==json.loads(gdb.read_text())
                # Historical comparison only: current compiler may differ.
            (d/'boundaries.json').write_text(json.dumps(rows,sort_keys=True)+'\n')
            run([p/'bin/das','-B','-F','-C','-o','root.dobj','oracle.s'],d,d/'as.log',60)
            under=[z for z in rows if z['final_length']<z['emitted']]
            over=[z for z in rows if z['final_length']>z['emitted']]
            r.update(status='PASS_OBSERVED' if not under and not over else 'LENGTH_DELTA',calls=len(rows),under=len(under),over=len(over),under_examples=under[:12],over_examples=over[:12],
                     source_sha256=sha(d/'oracle.c'),assembly_sha256=sha(d/'oracle.s'),object_sha256=sha(d/'root.dobj'),trace_sha256=sha(d/'trace.log'),boundaries_sha256=sha(d/'boundaries.json'),
                     historical_object_identical=sha(d/'root.dobj')==x['object_sha256'],gdb_equal=gdb_equal,
                     lengths=[[list(k),v] for k,v in sorted(Counter((z['code'],z['alternative'],z['length'],z['final_length'],z['emitted'],z['variable']) for z in rows).items())])
        except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
        print(kind,n,r['status'],r.get('calls'),r.get('historical_object_identical'),r.get('error',''),flush=True)
        return r
    rows=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=3) as pool:
        for r in pool.map(task,hist['rows']):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
    bind()
    out=dict(schema='gcc-pdp6-length-replay-v538',observer_sha256=sha(obs/'cc1'),unmodified_relink_sha256=sha(obs/'plain-cc1'),observer_source_sha256=sha(src),parents=dict(ANCHORS,**{'PDP6-GCC-PHASE-G-ABSOLUTE-BYTE-CONTEXT-20261209-V536.json':'0f5100d3d709e58312a183c1fedc3d90488efb2ad8eb02b161213c2ea9738493'}),script_sha256=sha(__file__),compiler_sha256=sha(cc),rows=rows,counts=dict(Counter(r['status'] for r in rows)),calls=sum(r.get('calls',0) for r in rows),under=sum(r.get('under',0) for r in rows),over=sum(r.get('over',0) for r in rows),full_length_complete=False)
    with a.output.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',out['counts'],out['calls'],out['under'],out['over'],flush=True)
    require(out['counts']=={'PASS_OBSERVED':56},'length failures')
if __name__=='__main__':main()
