#!/usr/bin/env python3
"""Rebind all natural final RTL and historical producer observers to v322.

Use the actual installed driver command, current generated code table and
exact source-bound observer sites. Distinguish changed counters from a
failed observation. Final annotation lengths are GCC declarations, not
independently measured instruction costs or proof of complete reachability.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import fcntl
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
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-producer-delta-v289.py'))
N=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-natural-witness-v334.py'))
B=runpy.run_path(str(ROOT/'tools/run-gcc-pdp6-phase-g-batch-v335.py'))
sha,require,parse,counter,delta=(V[k] for k in ('sha','require','parse','counter','delta'))
DF,SF,DERIVED,SCALAR=(V[k] for k in ('DF','SF','DERIVED','SCALAR'))
ANCHORS={
 'PDP6-GCC-PHASE-G-RESIDUAL-20261208-V343.json':'44b94dc96b2002282117d8022ab6677fdd3b8b8dfc323a6533c70508490b0548',
 'PDP6-GCC-PHASE-G-DEPLOYMENT-20261208-V333.json':'334b2edfee1483eac858ab8a68c75eed9af8fc0001b4be2eaed1c4eb5f9b5f03',
 'PDP6-GCC-NATURAL-ANNOTATION-REBIND-20261207-V305.json':'0fc52256af89a2b5af7fc60a26f08655b229b41b027aca1b6582617b2d828244',
 'PDP6-GCC-PRODUCER-FLOATING-RUNTIME-REBIND-20261207-V307.json':'389b561518d15298077a2a04bd81bb677c8d91a29f429d97727179423cc0dc8b',
 'PDP6-GCC-INSTALL-CANDIDATE-20261208-V325.json':'328a278236ba5a546cb802e238677745be1e5374557663b6cbdb92534a779b38',
}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('prefix','work'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=2)
    a=p.parse_args();prefix,w=a.prefix.resolve(),a.work.resolve();bin=prefix/'bin';tmp=Path(os.environ.get('TMPDIR') or str(Path.home()/'tmp'));cc=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';gdb=Path(shutil.which('gdb')).resolve()
    with (tmp/'gcc-phase-g-producer-v344.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        state=dict(schema='gcc-pdp6-natural-producer-v344',pid=os.getpid(),state='RUNNING',started=B['now'](),planned=924,completed=0,passed=0,failed=0)
        def save():B['atomic_json'](w/'status.json',state)
        require(not (w/'status.json').exists(),'work already used');save()
        try:
            def load(f,h):require(sha(f)==h,'anchor '+str(f));return json.loads(Path(f).read_text())
            v343,v333,v305,v307,v325=[load(M/n,h) for n,h in ANCHORS.items()]
            def report(parent,n):return load(Path(parent['private_work'])/n,parent['reports'][n])
            inv=load(Path(v333['work'])/'inventory-v333.json',v333['reports']['inventory-v333.json']);oldinv=report(v305,'inventory-v305.json');oldscan=report(v305,'rebind-v305.json');oldtrace=report(v307,'replay-r2-v306.json');baseline=report(v325,'compare-v325.json')
            newbuild=Path(v325['private_work'])/'build-v322/gcc';oldbuild=tmp/'gcc-pdp6-repair-v301.VmYPON0y/build-v301/gcc';src=ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.c';before=Path(v325['private_work'])/'before-v322/pdp10.c';md=src.with_suffix('.md')
            def bind():
                for k,h in v343['tool_sha256'].items():require(sha(bin/k)==h,'tool drift '+k)
                for k,h in v343['installed_sha256'].items():require(sha(prefix/k)==h,'installation drift '+k)
                for k,h in inv['source_sha256'].items():require(sha(ROOT.parent/'pdp10-gcc'/k)==h,'source drift '+k)
                require(sha(cc)==sha(newbuild/'cc1')==inv['cc1_sha256'],'compiler')
                require(sha(before)=='7110152a3f674814c5807cc3d6451f2a1f30ca61dd31d00994af1345a9bca263','prior C source')
                require(sha(oldbuild/'insn-recog.c')=='ee1bae93b7b76b138bed4da7f2530738b2a5ffe8b0a9e57043a97453c2526560','old recognizer')
                require(sha(newbuild/'insn-recog.c')=='d1fef4cde3d6bd4ea2655775c18cd34355760b04be4a3a18c5a5c124945ad283','current recognizer')
                require(sha(gdb)=='06cfa0308098634ea4895fe04f05da432bc5b24480caf02a4f1e2935ca6e4c0a','GDB identity')
                require(sha(DERIVED)=='b24e1b94e9f1f9083d0a95dd4687016f4819f028c8fa8e77604c9353b144c97f' and sha(SCALAR)=='ce7a81abd9f6b8f5e72c0e5ad5f1a1fee9619f5865032156f54ef807d94b06a2','observers')
            bind();require(subprocess.check_output([newbuild/'genrecog','pdp10.md'],cwd=md.parent,stderr=subprocess.DEVNULL)==(newbuild/'insn-recog.c').read_bytes(),'generated recognizer')
            require(subprocess.check_output([newbuild/'genoutput','pdp10.md'],cwd=md.parent)==(newbuild/'insn-output.c').read_bytes(),'generated output')
            require(sha(newbuild/'insn-output.c')==inv['generated_output_sha256'],'output identity')
            files={f:(x.read_text().splitlines(),y.read_text().splitlines()) for f,x,y in [('pdp10.c',before,src),('insn-recog.c',oldbuild/'insn-recog.c',newbuild/'insn-recog.c')]}
            mappings={};sites=[]
            for site in oldtrace['site_maps']:
                caller,s=site['new'];f,n=s.split(':');n=int(n);old,new=files[f];context=old[n-3:n+2];hits=[i+3 for i in range(len(new)-4) if new[i:i+5]==context]
                if len(hits)!=1:
                    require(f=='insn-recog.c' and caller=='peephole2_1','ambiguous site '+s);context=old[n-10:n+12];hits=[j for j in hits if new[j-10:j+12]==context]
                require(len(hits)==1,'site mapping '+s);dest=(caller,f+':'+str(hits[0]));mappings[caller,s]=dest;sites.append(dict(old=[caller,s],new=list(dest),context=context))
            require(len(mappings)==23 and len(set(mappings.values()))==23,'observer site extent')
            oldrows={r['cell']:r for r in oldscan['rows']};prior={r['cell']:r for r in oldtrace['rows']};current={r['cell']:r for r in baseline['rows']};require(len(oldrows)==len(prior)==len(current)==924 and set(oldrows)==set(prior),'cell domain')
            require(sum(r['scalar_rows'] is not None for r in prior.values())==376,'scalar extent')
            def names(i):
                d=defaultdict(list)
                for q in i['definitions']:
                    for g in q.get('generated',[]):
                        if g['role']=='insn':d[g['name']].append(g)
                return d
            oldnames,newnames=names(oldinv),names(inv)
            def annotation(path,table):
                counts=Counter();unresolved=Counter()
                for line in path.read_text().splitlines():
                    match=N['PAT'].search(line)
                    if not match:
                        require('[length = ' not in line,'unparsed annotation');continue
                    _,name,alt,length=match.groups();matches=[g for g in table.get(name,[]) if (alt is None and g['alternatives']<=1) or (alt is not None and g['alternatives']>1 and 1<=int(alt)<=g['alternatives'])]
                    if len(matches)==1:counts[matches[0]['code'],0 if alt is None else int(alt)-1,int(length)]+=1
                    else:unresolved[name,alt or '',int(length)]+=1
                return counts,unresolved
            wrapper=w/'scalar-isolated-v344.gdb.py';wrapper.write_text('import builtins\nfrom pathlib import Path\ndef scalar_print(*args, **kw):\n    builtins.print("SCALAR", *args, **kw)\nexec(compile(Path(%r).read_text(), %r, "exec"), {"print": scalar_print, "__name__": "scalar_observer"})\n'%(str(SCALAR),str(SCALAR)))
            env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=str(tmp))
            for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','CPATH','C_INCLUDE_PATH'):env.pop(k,None)
            def run(args,d,log):
                with log.open('wb') as f:subprocess.run(list(map(str,args)),cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
            def mapped(rows,fields):
                out=Counter()
                for row in rows:
                    z=dict(row);z['caller'],z['site']=mappings[row['caller'],row['site']];out[tuple(z[k] for k in fields[:-1])]+=z['count']
                return out
            def task(cell):
                d=w/cell;d.mkdir();result=dict(cell=cell,status='FAIL')
                try:
                    old=oldrows[cell];q=prior[cell];key=cell if cell in current else cell.replace('-candidate-','-',1);r=current[key];want=r['candidate'];s=Path(v305['private_work'])/'rebind-v305'/cell;oldlog=Path(v307['private_work'])/'replay-r2-v306'/cell/'trace.log'
                    require(want['status']==q['status'].replace('PASS_TRACE','PASS')=='PASS','prior status');require(sha(s/'oracle.c')==old['source_sha256']==r['source_sha256'],'source');require(sha(s/'annotated.s')==old['annotation_sha256'] and sha(oldlog)==q['trace_log_sha256'],'historical artifacts');(d/'oracle.c').write_bytes((s/'oracle.c').read_bytes())
                    flags=['-march='+r['arch'],'-mlong-long-%dbit'%r['bits'],'-'+r['opt'],'-std=c99','-fno-builtin','-fno-common','-ffreestanding','-I'+str(ROOT/'support/gcc'),'-I'+str(ROOT/'support/common'),'-S','oracle.c','-o','oracle.s'];driver=bin/'pdp10-dec-none-gcc'
                    # Ask the live driver for the actual cc1 argv, not a
                    # reconstructed set of target defines or include paths.
                    command=subprocess.check_output([driver,'-###',*flags],cwd=d,env=env,stderr=subprocess.STDOUT,timeout=60).decode();(d/'driver.log').write_text(command);cmds=[shlex.split(l) for l in command.splitlines() if l.startswith(' ') and '/cc1' in l];require(len(cmds)==1 and Path(cmds[0][0]).resolve()==cc.resolve(),'driver cc1 selection');cmd=cmds[0];(d/'command.json').write_text(json.dumps(cmd)+'\n')
                    args=[gdb,'-nx','-batch','-ex','set pagination off','-ex','set confirm off','-ex','source '+str(DERIVED)]
                    if q['scalar_rows'] is not None:args+=['-ex','source '+str(wrapper)]
                    args+=['-ex','run '+shlex.join(cmd[1:]),cc];run(args,d,d/'trace.log');txt=(d/'trace.log').read_text();require('exited normally' in txt and 'TRACE_ERROR' not in txt and 'Python Exception' not in txt,'trace completion');require(sha(d/'oracle.s')==want['assembly_sha256'],'traced assembly delta')
                    run([driver,*flags[:-1],'annotated.s','-dP'],d,d/'annotated.log');run([bin/'das','-B','-F','-C','-o','annotated.dobj','annotated.s'],d,d/'assemble.log');require(sha(d/'annotated.dobj')==want['object_sha256'],'annotated encoding delta')
                    derived=parse(txt,'',DF);scalar=None if q['scalar_rows'] is None else parse(txt,'SCALAR ',SF);splits=[json.loads(l[6:]) for l in txt.splitlines() if l.startswith('SPLIT ')];late=[json.loads(l[5:]) for l in txt.splitlines() if l.startswith('LATE ')];oldann,oldu=annotation(s/'annotated.s',oldnames);ann,unknown=annotation(d/'annotated.s',newnames)
                    result.update(status='PASS_OBSERVED',source_sha256=sha(d/'oracle.c'),command_sha256=sha(d/'command.json'),assembly_sha256=sha(d/'oracle.s'),object_sha256=sha(d/'annotated.dobj'),annotation_sha256=sha(d/'annotated.s'),trace_log_sha256=sha(d/'trace.log'),trace_rows=derived,scalar_rows=scalar,split_rows=splits,late_rows=late,derived_delta=delta(mapped(q['trace_rows'],DF),counter(derived,DF)),scalar_delta=None if scalar is None else delta(mapped(q['scalar_rows'],SF),counter(scalar,SF)),split_identical=q['split_rows']==splits,late_identical=q['late_rows']==late,annotation_records=sum(ann.values()),annotation_counts=[[list(k),n] for k,n in sorted(ann.items())],annotation_delta=delta(oldann,ann),unresolved_annotations=[[list(k),n] for k,n in sorted(unknown.items())],old_unresolved_annotations=[[list(k),n] for k,n in sorted(oldu.items())],root_changed=old['object_sha256']!=want['object_sha256'])
                except Exception as e:result.update(status='FAIL',error=str(e),traceback=traceback.format_exc())
                B['atomic_json'](d/'result.json',result);return result
            rows=[]
            # Begin with a varied set of known cases to expose observer
            # failures early; the complete original cell set is unchanged.
            order=sorted(oldrows);first=[];seen=set()
            for cell in order:
                k=cell if cell in current else cell.replace('-candidate-','-',1);r=current[k];tag=(r['arch'],r['bits'],r['opt'],prior[cell]['scalar_rows'] is not None)
                if tag not in seen:seen.add(tag);first.append(cell)
            order=first+[c for c in order if c not in set(first)]
            with (w/'progress-v344.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
                for r in pool.map(task,order):
                    rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush();state.update(completed=len(rows),passed=sum(q['status']=='PASS_OBSERVED' for q in rows),failed=sum(q['status']=='FAIL' for q in rows));save()
                    if len(rows)%24==0 or r['status']=='FAIL':print(len(rows),r['cell'],r['status'],r.get('error',''),flush=True)
            bind();counts=Counter(r['status'] for r in rows);ok=[r for r in rows if r['status']=='PASS_OBSERVED'];summary=dict(cells=len(rows),scalar_cells=sum(r['scalar_rows'] is not None for r in ok),annotation_records=sum(r['annotation_records'] for r in ok),unresolved_annotations=sum(n for r in ok for _,n in r['unresolved_annotations']),derived_delta_cells=sum(any(r['derived_delta'].values()) for r in ok),scalar_delta_cells=sum(r['scalar_delta'] is not None and any(r['scalar_delta'].values()) for r in ok),late_delta_cells=sum(not r['late_identical'] for r in ok),split_delta_cells=sum(not r['split_identical'] for r in ok),annotation_delta_cells=sum(any(r['annotation_delta'].values()) for r in ok),changed_roots=sum(r['root_changed'] for r in ok))
            out=dict(schema='gcc-pdp6-natural-producer-v344',parent_sha256=ANCHORS,script_sha256=sha(__file__),tool_sha256=v343['tool_sha256'],installed_sha256=v343['installed_sha256'],site_maps=sites,counts=dict(counts),summary=summary,rows=rows,full_context_complete=False,cost_rebind_complete=False,classification_changed=False,guest_runs=0)
            B['atomic_json'](w/'result.json',out);state.update(state='COMPLETE' if counts=={'PASS_OBSERVED':924} and not summary['unresolved_annotations'] else 'REVIEW_REQUIRED',finished=B['now'](),summary=summary,report_sha256=sha(w/'result.json'));save();print('END',state['state'],summary,flush=True)
        except BaseException as e:
            state.update(state='REVIEW_REQUIRED',error=str(e),finished=B['now']());save();raise

if __name__=='__main__':main()
