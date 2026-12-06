#!/usr/bin/env python3
"""Trace accepted scalar MEM branches in the exact current cc1.

Replay the two qualified scalar source matrices, compare emitted
assembly and retain acceptance provenance. Recognition attempts are
not equivalent to selected instructions or executed guest paths.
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
PARENT=M/'PDP6-GCC-SC-ROOT-SCALAR-FINAL-20261206-V206.json'
COMPILER=M/'PDP6-GCC-PACKED-PRICE-FINAL-20261206-V205A.json'
REG=M/'PDP6-GCC-PACKED-PRICE-REGRESSION-20261206-V205A.json'
INPUTS=('PDP6-GCC-SCALAR-FIELDS-REGRESSION-20261205-V175A.json',
        'PDP6-GCC-SCALAR-FRAME-REGRESSION-20261205-V176A.json')
TRACE=ROOT/'tools/gcc-pdp6-derived-trace-v207.gdb.py'
FIELDS=('caller','site','store','sign','width','pos','reg_mode','reg',
        'operand_mode','operand','nested','derived','reconstruct','reload_completed','count')


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','build-gcc','semantic-work','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=6)
    p.add_argument('--audit',action='store_true')
    a=p.parse_args()
    root,prefix,build,w=(x.resolve() for x in (a.git_root,a.prefix,a.build_gcc,a.work))
    if not a.audit:w.mkdir()
    prior=json.loads(PARENT.read_text())
    sources=dict(prior['source_sha256'])
    for k,h in sources.items():require(sha(root/k)==h,'source drift '+k)
    cc1=prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc1)==prior['driver_selection']['cc1']==sha(build/'cc1'),'compiler drift')
    gdb=Path(shutil.which('gdb')).resolve()
    require(sha(gdb)==json.loads((M/'PDP6-GCC-SCALAR-PROVENANCE-FINAL-20261205-V177.json').read_text())['gdb_sha256'],'GDB drift')
    for k,h in prior['tools_sha256'].items():require(sha(prefix/'bin'/k)==h,'tool drift '+k)
    for k,h in prior['generated'].items():require(sha(build/k)==h,'generated drift '+k)
    env=dict(os.environ,PDP10_PREFIX=str(prefix))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH'):env.pop(k,None)
    env['TMPDIR']=os.environ.get('TMPDIR') or str(Path.home()/'tmp')
    compiler=json.loads(COMPILER.read_text())
    require(sha(COMPILER)==prior['parent_sha256'] and sha(REG)==compiler['manifests'][REG.name],'current regression identity')
    current=json.loads(REG.read_text())
    all_rows={tuple(r[k] for k in ('bits','arch','opt','fixture')):r for r in current['rows']}
    # Full main regression, rather than another selected submatrix.
    jobs=all_rows
    ancestry={REG.name:sha(REG),COMPILER.name:sha(COMPILER)}
    require(len(jobs)==844,'main domain')
    include=set()
    for name in ('PDP6-GCC-AC0-PACKED-20261205-V186.json',
                 'PDP6-GCC-PACKED-UNION-REGRESSION-20261205-V192.json',
                 'PDP6-GCC-PACKED-MIXED-GRID-REGRESSION-20261205-V194.json'):
        f=M/name;ancestry[name]=sha(f)
        include.update(tuple(r[k] for k in ('bits','arch','opt','fixture'))
                       for r in json.loads(f.read_text())['rows'])
    require(len(include)==148,'historical include domain')

    def cell(item):
        key,row=item;bits,arch,opt,name=key
        d=w/('%d-%s-%s-%s'%(bits,arch,opt,Path(name).stem))
        original=a.semantic_work/('candidate-'+d.name)/'oracle.c'
        require(sha(original)==row['input_sha256'],'qualified source identity')
        source=original.read_text()
        f=d/'oracle.c';asm=d/'oracle.s';log=d/'trace.log';command=d/'command.json'
        if not a.audit:
            d.mkdir();f.write_text(source,encoding='ascii')
            args=[prefix/'bin/pdp10-dec-none-gcc','-###','-march='+arch,
                  '-mlong-long-%dbit'%bits,'-std=c99','-'+opt,'-fno-builtin',
                  '-fno-common','-ffreestanding','-I',ROOT/'support/gcc',
                  '-I',ROOT/'support/common']
            if key in include:args+=['-I',ROOT/'support/include']
            args+=['-S','oracle.c','-o','oracle.s']
            p=subprocess.run(list(map(str,args)),cwd=d,env=env,capture_output=True,text=True,check=True)
            lines=[shlex.split(s) for s in p.stderr.splitlines() if s.lstrip().startswith('"') or s.lstrip().startswith('"/')]
            cmds=[x for x in lines if x and Path(x[0]).name=='cc1']
            require(len(cmds)==1 and Path(cmds[0][0]).resolve()==cc1.resolve(),'driver command')
            cmd=cmds[0]
            command.write_text(json.dumps(cmd,indent=2)+'\n')
            with log.open('wb') as out:
                subprocess.run([str(gdb),'-nx','-batch','-ex','set pagination off',
                    '-ex','set confirm off','-ex','source '+str(TRACE),
                    '-ex','run '+shlex.join(cmd[1:]),str(cc1)],cwd=d,env=env,
                    stdout=out,stderr=subprocess.STDOUT,check=True,timeout=120)
        require(f.read_text()==source and sha(f)==row['input_sha256'],'input drift '+d.name)
        require(sha(asm)==row['assembly_sha256'],'emitted assembly drift '+d.name)
        txt=log.read_text()
        require('TRACE_ERROR' not in txt,'trace error '+d.name)
        done=re.findall(r'^TRACE_DONE (\d+) 0$',txt,re.M)
        traces=[dict(zip(FIELDS,json.loads(l[6:]))) for l in txt.splitlines() if l.startswith('TRACE ')]
        require(len(done)==1 and int(done[0])==sum(t['count'] for t in traces),'trace completion')
        for t in traces:
            require(t['reload_completed']==1,'non-final output call')
            require(not (t['reconstruct'] and t['store'] and t['reg']=='REG:0'),'AC0 source collision')
        splits=[json.loads(l[6:]) for l in txt.splitlines() if l.startswith('SPLIT ')]
        late=[json.loads(l[5:]) for l in txt.splitlines() if l.startswith('LATE ')]
        require(all(x[0]>0 and x[3]==0 for x in splits),'early split domain')
        return dict(bits=bits,arch=arch,opt=opt,fixture=name,input_sha256=sha(f),
                    assembly_sha256=sha(asm),trace_rows=traces,split_rows=splits,late_rows=late,
                    command_sha256=sha(command),trace_log_sha256=sha(log),acceptances=int(done[0]))
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:
        rows=list(pool.map(cell,sorted(jobs.items())))
    summary=Counter();sites=Counter();reconstruction=Counter();splits=Counter();late=Counter()
    for r in rows:
        for t in r['trace_rows']:
            kind='derived' if t['derived'] else 'nested' if t['nested'] else 'ordinary'
            summary[kind]+=t['count']
            sites[(t['caller'],t['site'],kind)]+=t['count']
            if t['reconstruct']:reconstruction[(t['store'],t['reg'],t['operand'])]+=t['count']
        for pos,dest,source,reload,n in r['split_rows']:splits[(pos,dest,source,reload)]+=n
        for alt,n in r['late_rows']:late[alt]+=n
    require(sum(summary.values())>0,'empty audit')
    for f in (TRACE,Path(__file__)):
        sources[str(f.resolve().relative_to(root))]=sha(f)
    for k,h in sources.items():require(sha(root/k)==h,'publication drift '+k)
    report=dict(schema='gcc-pdp6-derived-provenance-v207',parent_sha256=sha(PARENT),
        input_manifests=ancestry,source_sha256=sources,tools_sha256=prior['tools_sha256'],
        cc1_sha256=sha(cc1),gdb_sha256=sha(gdb),rows=rows,
        compiled_configurations=len(rows),acceptances=sum(summary.values()),
        branches=dict(summary),sites=[list(k)+[v] for k,v in sorted(sites.items())],
        reconstruction_operands=[list(k)+[v] for k,v in sorted(reconstruction.items())],
        early_splits=[list(k)+[v] for k,v in sorted(splits.items())],late_alternatives=dict(late),
        source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print(len(rows),'exact assembly replays;',sum(summary.values()),'acceptances;',dict(summary))
    print(len(sites),'branch/caller sites;',sum(reconstruction.values()),'reconstructions;',sum(splits.values()),'early splits;',dict(late))

if __name__=='__main__':main()
