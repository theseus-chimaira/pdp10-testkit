#!/usr/bin/env python3
"""Replay source-bound producer/observer traces for changed natural objects.

Keep caller/site identity and raw counter deltas. A successful trace is
not an assertion that every new producer path has semantic coverage.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
OLD='a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986'
NEW='2d05e01950dfd183f5dece8cb7818a3982529919353f156981dd3fe91fde5006'
DERIVED=ROOT/'tools/gcc-pdp6-derived-trace-v207.gdb.py'
SCALAR=ROOT/'tools/gcc-pdp6-scalar-trace-v206.gdb.py'
DF=('caller','site','store','sign','width','pos','reg_mode','reg','operand_mode','operand','nested','derived','reconstruct','reload_completed','count')
SF=('branch','mode','address','scalar_flag','in_struct','volatile','metadata','type','precision','align','offset','size','caller','site','reload_completed','count')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


def parse(txt,prefix,fields):
    rows=[dict(zip(fields,json.loads(l[len(prefix)+6:]))) for l in txt.splitlines() if l.startswith(prefix+'TRACE ')]
    done=re.findall(r'^'+prefix+r'TRACE_DONE (\d+) 0$',txt,re.M)
    require(done==[str(sum(t['count'] for t in rows))],'trace completion '+prefix)
    require(all(set(t)==set(fields) for t in rows),'trace fields')
    return rows


def counter(rows,fields):
    return Counter({tuple(r[k] for k in fields[:-1]):r['count'] for r in rows})


def delta(a,b):
    return dict(removed=[[list(k),n] for k,n in sorted((a-b).items())],
                added=[[list(k),n] for k,n in sorted((b-a).items())])


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','scan-work','scan-report','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--scope',choices=('changed','unchanged'),required=True)
    ap.add_argument('--jobs',type=int,default=4)
    a=ap.parse_args()
    a.work.mkdir()
    f=M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json'
    g=M/'PDP6-GCC-NATURAL-GUEST-REBIND-20261207-V288.json'
    require(sha(f)==OLD and sha(g)==NEW,'manifest anchors')
    old=load(f);new=load(g)
    require(sha(a.scan_report)==new['reports']['scan-r2-v288.json'],'scan report')
    scan=load(a.scan_report)
    cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    gdb=Path(shutil.which('gdb')).resolve()
    src=ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.c'
    v287=M/'PDP6-GCC-MEMORY-EXTRACT-LENGTH-20261207-V287.json'
    require(sha(v287)==new['parent_sha256'],'v287')
    bound=load(v287)
    def bind():
        require(sha(cc)==new['cc1_sha256'],'compiler')
        require(sha(src)==bound['source_delta']['pdp10.c']['new'],'backend')
        for path,h in scan['include_sha256'].items():
            require(sha(path)==h,'include identity '+path)
    bind()
    before={}
    for n,h in old['manifests'].items():
        if not (re.fullmatch(r'PDP6-GCC-PROVENANCE-\d{3}-20261207-V261.json',n)
                or n=='PDP6-GCC-SUPPLEMENTARY-PROVENANCE-20261207-V261.json'):
            continue
        require(sha(M/n)==h,'producer manifest '+n)
        r=load(M/n)
        require(r['cc1_sha256']==old['cc1_sha256'],'old compiler')
        require(r['gdb_sha256']==sha(gdb),'gdb')
        require(r['trace_sha256']=={'derived':sha(DERIVED),'scalar':sha(SCALAR)},'observer scripts')
        for x in r['rows']:
            require(x['cell'] not in before,'duplicate cell')
            before[x['cell']]=x
    require(len(before)==924 and sum(r['scalar_rows'] is not None for r in before.values())==376,'observer domain')
    wrapper=a.work/'scalar-isolated-v289.gdb.py'
    wrapper.write_text('import builtins\nfrom pathlib import Path\n'
                       'def scalar_print(*args, **kw):\n    builtins.print("SCALAR", *args, **kw)\n'
                       'exec(compile(Path(%r).read_text(), %r, "exec"), {"print": scalar_print, "__name__": "scalar_observer"})\n'%(str(SCALAR),str(SCALAR)))
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):
        env.pop(k,None)

    def task(r):
        name=r['cell'];d=a.work/name;d.mkdir()
        result=dict(cell=name,status='FAIL')
        try:
            q=before[name];s=a.scan_work/name
            require(sha(s/'oracle.c')==r['source_sha256']==q['input_sha256'],'input')
            require(sha(s/'command.json')==r['command_sha256'],'command')
            require(q['assembly_sha256']==r['old_assembly_sha256'],'old assembly')
            cmd=load(s/'command.json')
            require(Path(cmd[0]).resolve()==cc.resolve(),'compiler selection')
            (d/'oracle.c').write_bytes((s/'oracle.c').read_bytes())
            args=[gdb,'-nx','-batch','-ex','set pagination off','-ex','set confirm off',
                  '-ex','source '+str(DERIVED)]
            if q['scalar_rows'] is not None:
                args+=['-ex','source '+str(wrapper)]
            args+=['-ex','run '+shlex.join(cmd[1:]),cc]
            with (d/'trace.log').open('xb') as log:
                subprocess.run(list(map(str,args)),cwd=d,env=env,stdout=log,
                               stderr=subprocess.STDOUT,check=True,timeout=240)
            txt=(d/'trace.log').read_text()
            require('exited normally' in txt and 'TRACE_ERROR' not in txt
                    and 'Python Exception' not in txt,'trace failure')
            require(sha(d/'oracle.s')==r['assembly_sha256'],'trace changed assembly')
            traces=parse(txt,'',DF)
            splits=[json.loads(l[6:]) for l in txt.splitlines() if l.startswith('SPLIT ')]
            late=[json.loads(l[5:]) for l in txt.splitlines() if l.startswith('LATE ')]
            for t in traces:
                require(t['reload_completed']==1 and not (t['reconstruct'] and t['store'] and t['reg']=='REG:0'),'invalid final output')
            require(all(x[0]>0 and x[3]==0 for x in splits),'early split domain')
            scalar=None
            if q['scalar_rows'] is not None:
                scalar=parse(txt,'SCALAR ',SF)
                for t in scalar:
                    require(t['branch'] in ('flag','frame-narrow','frame-si') and t['address'].split('(')[0]!='MEM' and t['type']!='POINTER_TYPE','excluded scalar operand')
                    if t['branch']=='flag':require(t['scalar_flag']==1,'flag branch')
                    else:
                        require(t['scalar_flag']==0,'fallback flag')
                        if t['branch']=='frame-narrow':require(t['mode'] in ('QImode','HImode') and t['metadata']!='none','narrow fallback')
                        else:require(t['mode']=='SImode' and t['align']<36,'SI fallback')
            result.update(status='PASS_TRACE',trace_rows=traces,split_rows=splits,late_rows=late,
                          scalar_rows=scalar,trace_log_sha256=sha(d/'trace.log'),
                          assembly_sha256=sha(d/'oracle.s'),
                          derived_delta=delta(counter(q['trace_rows'],DF),counter(traces,DF)),
                          scalar_delta=None if scalar is None else delta(counter(q['scalar_rows'],SF),counter(scalar,SF)),
                          split_delta=delta(Counter({tuple(x[:-1]):x[-1] for x in q['split_rows']}),Counter({tuple(x[:-1]):x[-1] for x in splits})),
                          late_delta=delta(Counter({(x[0],):x[1] for x in q['late_rows']}),Counter({(x[0],):x[1] for x in late})))
        except Exception as exc:
            result['error']=str(exc)
        (d/'result.json').write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
        return result

    jobs=[r for r in scan['rows'] if (r['status']=='CHANGED_OBJECT')==(a.scope=='changed')]
    require(len(jobs)==(80 if a.scope=='changed' else 844),'scope')
    results=[]
    with (a.work/'progress-v289.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=a.jobs) as pool:
        for i,r in enumerate(pool.map(task,jobs),1):
            results.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if i%8==0 or r['status']!='PASS_TRACE':print(i,r['cell'],r['status'],r.get('error',''),flush=True)
    bind()
    report=dict(schema='gcc-pdp6-producer-delta-v289',parent_sha256=NEW,old_sha256=OLD,
                cc1_sha256=sha(cc),script_sha256=sha(__file__),scope=a.scope,
                observer_sha256={'derived':sha(DERIVED),'scalar':sha(SCALAR),'wrapper':sha(wrapper)},
                counts=dict(Counter(r['status'] for r in results)),rows=results,
                scalar_cells=sum(r.get('scalar_rows') is not None for r in results),
                source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',report['counts'],'scalar',report['scalar_cells'],flush=True)
    require(all(r['status']=='PASS_TRACE' for r in results),'trace failures retained')


if __name__=='__main__':main()
