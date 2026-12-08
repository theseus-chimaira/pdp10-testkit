#!/usr/bin/env python3
"""Replay every historical producer observer on v301 after the repair.

Only map source locations with identical call-site context. Preserve
each original and current counter and all unexpected deltas.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import re
import shlex
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-producer-delta-v289.py'))
sha,load,require,parse,counter,delta=(V[k] for k in ('sha','load','require','parse','counter','delta'))
DF,SF,DERIVED,SCALAR=(V[k] for k in ('DF','SF','DERIVED','SCALAR'))
ANCHORS={
 'PDP6-GCC-ANNOTATION-PRODUCER-20261207-V289.json':'0a2c069e957a2d5f5534da44ee2c7e06190f5b14604b26cb0cafaf2906ecfb2a',
 'PDP6-GCC-PRODUCER-REBIND-20261207-V290.json':'098a7b81e753c1fc69a7c29d7339e7b870339c7f9e7a93d8c448a1b4cdaf4dd0',
 'PDP6-GCC-V300-FAILURE-REPAIR-20261207-V303.json':'30ea36876a291acc59e47ee35ee578a52dec11daace6aa08f3933f43c2451055',
 'PDP6-GCC-NATURAL-ANNOTATION-REBIND-20261207-V305.json':'0fc52256af89a2b5af7fc60a26f08655b229b41b027aca1b6582617b2d828244',
}
# The two generated peephole guards have identical five-line text,
# but differ in their preceding mode tests. Use the longer context.
# One unchanged recog guard has a relocated generated goto label.
def map_sites(before,files):
    sites={(x['caller'],x['site']) for t in before.values()
           for x in t['trace_rows']+(t['scalar_rows'] or [])}
    mappings={};evidence=[]
    for caller,site in sorted(sites):
        file,n=site.split(':');n=int(n)
        old,new=files[file]
        if file=='insn-recog.c' and n==1198:
            # The condition and its actual return code are identical;
            # only the generated control-flow label numbers moved.
            context=old[n-1:n+3]
            require(context==new[n-1:n+3] and 'return 90;' in ''.join(context),'guard context')
            hits=[n]
        else:
            context=old[n-3:n+2]
            hits=[i+3 for i in range(len(new)-4) if new[i:i+5]==context]
            if len(hits)!=1:
                require(file=='insn-recog.c' and caller=='peephole2_1','ambiguous site '+site)
                # Compare the two guards in their original order and
                # preserve the identical return/generator context.
                # Explicit mapping only; no nearest-line heuristic.
                expected={18500:18509,18558:18567}
                dest=expected[n]
                require(dest in hits,'peephole position')
                context=old[n-10:n+12]
                other=new[dest-10:dest+12]
                # Generated labels are renumbered by one in this
                # local block. Verify each token, not just its shape.
                def relabel(line):
                    return re.sub(r'\bL(\d+)\b',
                                  lambda m:'L'+str(int(m[1])+1),line)
                require([relabel(line) for line in context]==other,
                        'peephole extended context')
                hits=[dest]
        require(len(hits)==1,'site mapping '+site)
        mapped=(caller,file+':'+str(hits[0]))
        mappings[caller,site]=mapped
        evidence.append(dict(old=[caller,site],new=list(mapped),context=context))
    return mappings,evidence


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','build','old-build','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=8)
    a=ap.parse_args();a.work.mkdir()
    parents={}
    for n,h in ANCHORS.items():
        require(sha(M/n)==h,'manifest '+n)
        parents[n]=load(M/n)
    p289,p290,p303,p305=parents.values()
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    src=ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.c'
    oldsrc=Path(p303['private_work'])/'before-v301/pdp10.c'
    recog=a.build/'insn-recog.c';oldrecog=a.old_build/'insn-recog.c'
    gdb=Path(shutil.which('gdb')).resolve()
    def bind():
        require(sha(cc)==sha(a.build/'cc1')==p305['cc1_sha256']==p303['cc1_sha256'],'compiler')
        require(sha(src)==p303['source_sha256']['pdp10.c'] and sha(oldsrc)==p303['before_source_sha256']['pdp10.c'],'source')
        require(sha(oldrecog)=='d31361d527ea13bd072fae501a478a9599dc6c8dc78024f89a41bc4ae5b520c5','prior recognizer')
        require(sha(recog)=='ee1bae93b7b76b138bed4da7f2530738b2a5ffe8b0a9e57043a97453c2526560','current recognizer')
        require(sha(gdb)=='06cfa0308098634ea4895fe04f05da432bc5b24480caf02a4f1e2935ca6e4c0a','GDB identity')
        require(sha(DERIVED)=='b24e1b94e9f1f9083d0a95dd4687016f4819f028c8fa8e77604c9353b144c97f' and sha(SCALAR)=='ce7a81abd9f6b8f5e72c0e5ad5f1a1fee9619f5865032156f54ef807d94b06a2','observers')
    bind()
    require(subprocess.check_output([a.build/'genrecog','pdp10.md'],cwd=src.parent,stderr=subprocess.DEVNULL)==recog.read_bytes(),'generated recognizer')
    before={}
    for parent,name in ((p289,'producer-changed-v289.json'),(p290,'producer-unchanged-v290.json')):
        q=Path(parent['private_work'])/name
        require(sha(q)==parent['reports'][name],'prior trace report')
        r=load(q)
        require(r['counts']=={'PASS_TRACE':len(r['rows'])},'prior trace status')
        for t in r['rows']:
            require(t['cell'] not in before,'duplicate trace')
            before[t['cell']]=t
    require(len(before)==924 and sum(x['scalar_rows'] is not None for x in before.values())==376,'observer extent')
    files={n:(x.read_text().split('\n'),y.read_text().split('\n')) for n,x,y in
           [('pdp10.c',oldsrc,src),('insn-recog.c',oldrecog,recog)]}
    mappings,site_evidence=map_sites(before,files)
    require(len(mappings)==23,'site extent')
    sw=Path(p305['private_work']);q=sw/'rebind-v305.json'
    require(sha(q)==p305['reports'][q.name],'current natural report')
    scan=load(q);require(scan['counts']=={'RETAINED_IDENTITY':924},'natural extent')
    wrapper=a.work/'scalar-isolated-v306.gdb.py'
    wrapper.write_text('import builtins\nfrom pathlib import Path\n'
                       'def scalar_print(*args, **kw):\n    builtins.print("SCALAR", *args, **kw)\n'
                       'exec(compile(Path(%r).read_text(), %r, "exec"), {"print": scalar_print, "__name__": "scalar_observer"})\n'%(str(SCALAR),str(SCALAR)))
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):
        env.pop(k,None)

    def mapped(rows,fields):
        out=Counter()
        for row in rows:
            z=dict(row);z['caller'],z['site']=mappings[row['caller'],row['site']]
            out[tuple(z[k] for k in fields[:-1])]+=z['count']
        return out

    def task(r):
        name=r['cell'];d=a.work/name;d.mkdir()
        result=dict(cell=name,status='FAIL')
        try:
            q=before[name];s=sw/'rebind-v305'/name
            require(sha(s/'oracle.c')==r['source_sha256'] and sha(s/'command.json')==r['command_sha256'],'input')
            require(q['assembly_sha256']==r['assembly_sha256'],'prior assembly')
            cmd=load(s/'command.json');require(Path(cmd[0]).resolve()==cc.resolve(),'compiler selection')
            (d/'oracle.c').write_bytes((s/'oracle.c').read_bytes())
            args=[gdb,'-nx','-batch','-ex','set pagination off','-ex','set confirm off','-ex','source '+str(DERIVED)]
            if q['scalar_rows'] is not None:args+=['-ex','source '+str(wrapper)]
            args+=['-ex','run '+shlex.join(cmd[1:]),cc]
            with (d/'trace.log').open('xb') as f:
                subprocess.run(list(map(str,args)),cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
            txt=(d/'trace.log').read_text()
            require('exited normally' in txt and 'TRACE_ERROR' not in txt and 'Python Exception' not in txt,'trace completion')
            require(sha(d/'oracle.s')==r['assembly_sha256'],'trace changed assembly')
            derived=parse(txt,'',DF)
            splits=[json.loads(l[6:]) for l in txt.splitlines() if l.startswith('SPLIT ')]
            late=[json.loads(l[5:]) for l in txt.splitlines() if l.startswith('LATE ')]
            scalar=None if q['scalar_rows'] is None else parse(txt,'SCALAR ',SF)
            result.update(trace_rows=derived,scalar_rows=scalar,split_rows=splits,late_rows=late,
                          assembly_sha256=sha(d/'oracle.s'),trace_log_sha256=sha(d/'trace.log'),
                          derived_delta=delta(mapped(q['trace_rows'],DF),counter(derived,DF)),
                          scalar_delta=None if scalar is None else delta(mapped(q['scalar_rows'],SF),counter(scalar,SF)),
                          split_identical=q['split_rows']==splits,late_identical=q['late_rows']==late)
            require(not any(result['derived_delta'].values()),'derived delta')
            require(scalar is None or not any(result['scalar_delta'].values()),'scalar delta')
            require(result['split_identical'] and result['late_identical'],'split/late delta')
            result['status']='PASS_TRACE'
        except Exception as e:result['error']=str(e)
        (d/'result.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
        return result

    rows=[]
    with (a.work/'progress-v306.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for i,r in enumerate(pool.map(task,scan['rows']),1):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if i%48==0 or r['status']!='PASS_TRACE':print(i,r['cell'],r['status'],r.get('error',''),flush=True)
    bind()
    counts=Counter(r['status'] for r in rows);totals=Counter()
    for r in rows:
        if r['status']!='PASS_TRACE':continue
        totals['derived_events']+=sum(x['count'] for x in r['trace_rows'])
        totals['late_events']+=sum(x[-1] for x in r['late_rows'])
        totals['split_events']+=sum(x[-1] for x in r['split_rows'])
        if r['scalar_rows'] is not None:
            totals['scalar_cells']+=1
            totals['scalar_events']+=sum(x['count'] for x in r['scalar_rows'])
    report=dict(schema='gcc-pdp6-producer-rebind-v306',parent_sha256=list(ANCHORS.values())[-1],
                cc1_sha256=sha(cc),script_sha256=sha(__file__),site_maps=site_evidence,
                counts=dict(counts),totals=dict(totals),rows=rows,
                historical_observer_rebind_complete=counts=={'PASS_TRACE':924},
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('RESULT',dict(counts),dict(totals),flush=True)
    require(counts=={'PASS_TRACE':924},'incomplete rebind')


if __name__=='__main__':main()
