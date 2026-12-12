#!/usr/bin/env python3
"""Replay the complete v309 strict, tail, and focused printer observations.

Keep the original probe inputs and wrapper intact. Check exact old output
identities against the anchored reports, then run current cc1 and DAS.
Differences are review obligations, never silently accepted.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
M = ROOT / 'manifests'
ANCHORS = {
    'PDP6-GCC-CONTEXT-REBIND-20261208-V309.json': 'c232c80a72d7d97d32d4be7ea49977e3da91e7d8a2bc3e78d53429b9e91210fd',
    'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json': 'b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042',
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load(p):
    return json.loads(Path(p).read_text())


def markers(p):
    return [l for l in p.read_text().splitlines() if l.startswith(
        ('CASE ', 'PRINT ', 'METADATA ', 'REJECT ', 'DONE ', 'PRINT_DONE ',
         'LABEL ', 'SIMPLIFY '))]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ('prefix', 'work', 'output'):
        ap.add_argument('--' + key, type=Path, required=True)
    ap.add_argument('--jobs', type=int, default=2)
    a = ap.parse_args(); prefix = a.prefix.resolve(); work = a.work.resolve(); work.mkdir()
    parents = []
    for name, h in ANCHORS.items():
        require(sha(M/name) == h, 'parent ' + name); parents.append(load(M/name))
    old, installed = parents; base = Path(old['private_work'])
    dep=M/'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json'
    require(sha(dep)=='fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f','current compiler anchor')
    current=load(dep);installed['files']=current['installed_files'];installed['compiler_sha256']=current['compiler_sha256']
    cc = prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'; das = prefix/'bin/das'
    for k,h in installed['files'].items():
        require(sha(prefix/k)==h, 'installed drift '+k)
    require(sha(cc)==installed['compiler_sha256'], 'compiler')
    require(sha(das)==installed['tool_sha256']['das'], 'assembler')
    for k,h in installed['tool_sha256'].items():
        if k!='kcc':require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    gdb = Path(shutil.which('gdb')).resolve(); identities = {str(f):sha(f) for f in (cc,das,gdb)}
    jobs = []
    for domain, report, folder in (('strict','strict-v309.json','strict-v309'), ('tail','tail-v309.json','tail-v309'), ('focused','focused-r2-v309.json','focused-v309')):
        f=base/report; require(sha(f)==old['reports'][report], 'old report '+report); hist=load(f)
        require(hist['cc1_sha256']==old['cc1_sha256'],'old compiler')
        for r in hist.get('rows',hist.get('profiles',[])):
            require(r['status'] in ('PASS','PASS_EXACT'),'prior result')
            jobs.append((domain,base/folder/r['family']/r['profile'],r))
    require(Counter(j[0] for j in jobs)=={'strict':64,'tail':14,'focused':8},'profile extent')
    # Only the six profiles supplying the nine residual paths are needed.
    wanted={('tail','carry','new-base-71'),('tail','carry','new-pdp6-72'),
            ('tail','div','new-base'),('tail','div','new-pdp6'),
            ('focused','subreg-v265-current','pdp6-71'),('focused','subreg-v265-current','pdp6-72')}
    jobs=[j for j in jobs if (j[0],j[2]['family'],j[2]['profile']) in wanted]
    require(len(jobs)==6,'residual profiles')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','DAS_SCRATCH','SIMH_PDP6'):env.pop(k,None)

    def task(j):
        domain,s,r=j; d=work/domain/r['family']/r['profile'];d.mkdir(parents=True)
        out=dict(domain=domain,family=r['family'],profile=r['profile'],status='FAIL')
        try:
            require(sha(s/'gdb.log')==r['log_sha256'],'old log')
            script=next(f for f in ('probe.gdb','printer.gdb') if (s/f).exists())
            if 'script_sha256' in r:require(sha(s/script)==r['script_sha256'],'old probe script')
            if 'seed_sha256' in r:require(sha(s/'seed.s')==r['seed_sha256'],'old seed')
            for f in (script,'seed.c'):shutil.copyfile(s/f,d/f)
            with (d/'gdb.log').open('xb') as log:
                subprocess.run([gdb,'-nx','-batch','-x',script,cc],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=600)
            raw=(d/'gdb.log').read_text();require('exited normally' in raw and 'Python Exception' not in raw and 'Traceback' not in raw,'probe completion')
            before,after=markers(s/'gdb.log'),markers(d/'gdb.log');require(len(before)==len(after),'marker extent')
            out.update(log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/script),seed_source_sha256=sha(d/'seed.c'),seed_sha256=sha(d/'seed.s'),seed_identical=sha(d/'seed.s')==sha(s/'seed.s'),marker_deltas=[[i,x,y] for i,(x,y) in enumerate(zip(before,after)) if x!=y],markers_identical=before==after,cases=r.get('cases',r.get('accepted')),rejected=r.get('rejected',0))
            if domain=='focused':
                seqs=sorted(s.glob('seq-*.s'));require(len(seqs)==r['cases'],'old sequence extent');require({f.name for f in seqs}=={f.name for f in d.glob('seq-*.s')},'new sequence extent')
                out['sequence_deltas']=[f.name for f in seqs if sha(f)!=sha(d/f.name)];out['sequence_sha256']={f.name:sha(d/f.name) for f in seqs}
            else:
                require(sha(s/'printer.s')==r['printer_sha256'],'old printer')
                out['printer_sha256']=sha(d/'printer.s');out['printer_identical']=sha(d/'printer.s')==r['printer_sha256']
                if 'object_sha256' in r:
                    require(sha(s/'probe.dobj')==r['object_sha256'],'old object')
                    raw=(s/'wrapped.s').read_bytes();payload=(s/'printer.s').read_bytes();require(raw.count(payload)==1,'wrapper payload')
                    (d/'wrapped.s').write_bytes(raw.replace(payload,(d/'printer.s').read_bytes(),1))
                    with (d/'assemble.log').open('xb') as log:
                        subprocess.run([das,'-c','-o',d/'probe.dobj',d/'wrapped.s'],cwd=d,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=120)
                    out['object_sha256']=sha(d/'probe.dobj');out['object_identical']=out['object_sha256']==r['object_sha256']
            out['status']='PASS_EXACT' if out['seed_identical'] and out['markers_identical'] and out.get('printer_identical',True) and out.get('object_identical',True) and not out.get('sequence_deltas') else 'DELTA_REVIEW'
        except Exception as e:out['error']=str(e)
        (d/'result.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
        return out

    rows=[]
    with (work/'progress-v496.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for r in pool.map(task,jobs):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            print(len(rows),r['domain'],r['family'],r['profile'],r['status'],r.get('error',''),flush=True)
    for f,h in identities.items():require(sha(f)==h,'tool drift '+f)
    counts=Counter(r['status'] for r in rows)
    report=dict(schema='gcc-pdp6-static-replay-v496',parent_sha256=dict(ANCHORS,**{dep.name:sha(dep)}),compiler_sha256=sha(cc),script_sha256=sha(__file__),tool_sha256=identities,counts=dict(counts),rows=rows,forced_retired_cases=old['forced_retired_cases'],source_complete=False,cost_rebind_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print(dict(counts),flush=True);require(counts=={'PASS_EXACT':6},'review required')


if __name__=='__main__':main()
