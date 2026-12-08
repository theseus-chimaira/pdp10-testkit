#!/usr/bin/env python3
"""Rebind natural producer traces to the v258 compiler and v226 images.

Each original main-grid translation is observed once. The historical
scalar subgrid additionally uses the unchanged scalar observer in an
isolated Python namespace so its counters cannot replace derived ones.
The frozen V8 host sources, not concurrent native work, are the subject.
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
PARENT=M/'PDP6-GCC-NARROW-REPAIR-FINAL-20261207-V260.json'
DERIVED=ROOT/'tools/gcc-pdp6-derived-trace-v207.gdb.py'
SCALAR=ROOT/'tools/gcc-pdp6-scalar-trace-v206.gdb.py'


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','build-gcc','frame-work','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=3);p.add_argument('--start',type=int,default=0);p.add_argument('--stop',type=int,default=844);p.add_argument('--audit',action='store_true');a=p.parse_args();w=a.work
    if not a.audit:w.mkdir()
    prior=load(PARENT);require(sha(PARENT)=='fa48be6caec9792cd0c385b646be8e76c80c53571bae16d51327ade7c6a46055','parent identity')
    ancestry={}
    def bound(final,name):
        f=M/final;q=M/name;require(sha(q)==load(f)['manifests'][name],'manifest '+name);ancestry[final]=sha(f);ancestry[name]=sha(q);return load(q)
    for n,h in prior['manifests'].items():require(sha(M/n)==h,'parent evidence '+n)
    old=bound('PDP6-GCC-DERIVED-PROVENANCE-FINAL-20261206-V207.json','PDP6-GCC-DERIVED-PROVENANCE-20261206-V207.json')
    scalar=bound('PDP6-GCC-SC-ROOT-SCALAR-FINAL-20261206-V206.json','PDP6-GCC-SCALAR-PROVENANCE-20261206-V206.json')
    scan=bound('PDP6-GCC-FRAME-REPAIR-FINAL-20261206-V220B.json','PDP6-GCC-FRAME-REPAIR-SCAN-20261206-V220B.json')
    p227=M/'PDP6-GCC-FLOATING-JOIN-FINAL-20261206-V227.json';require(sha(p227)=='5a345c697a1e63c2a11addd21d6e7ddf3476f6dfec6c65808725e74da7941ce7','v227 lineage')
    p226=M/'PDP6-GCC-RUNTIME-REBIND-FINAL-20261206-V226.json';require(sha(p226)==load(p227)['parent_sha256'],'v226 lineage');runtime=load(p226)
    for n,h in runtime['manifests'].items():require(sha(M/n)==h,'v226 report '+n);ancestry[n]=h
    ancestry[p227.name]=sha(p227);ancestry[p226.name]=sha(p226)
    natpath=M/'PDP6-GCC-NARROW-NATURAL-20261207-V260.json';require(sha(natpath)==prior['manifests'][natpath.name],'natural anchor');natural=load(natpath);require(natural['identical']==912 and natural['changed']==12 and natural['cc1_sha256']==prior['cc1_sha256'],'current natural identity')
    current={x['cell']:x for x in natural['rows']};require(len(current)==924,'current domain')
    v249=M/'PDP6-GCC-REBIND-PARTIAL-20261207-V249.json'
    require(sha(v249)=='678f463a4b7c86f22fd43e0877a75d0836fad46b4f8749cea5bb05f366a35206','v249 anchor')
    q=load(v249);require(q['parent_sha256']==prior['manifest_sha256']['PDP6-GCC-CARRY-REPAIR-FINAL-20261207-V248.json'],'v249 ancestry')
    for n,h in q['manifests'].items():require(sha(M/n)==h,'v249 report '+n)
    image=load(M/'PDP6-GCC-IMAGE-FORMS-20261207-V253.json')
    require(image['cc1_sha256']=='07e94c59a8589bc089b6f218e5aec012ddb28127d85f7c92cdc98d0600fe3864','current image compiler')
    compare={x['cell']:x['assembly_sha256'] for x in image['natural']}
    require(compare=={n:x['old_assembly_sha256'] for n,x in current.items()},'current image domain')
    ancestry[v249.name]=sha(v249)

    lib=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2';cc1=lib/'cc1';bin=a.prefix/'bin';gdb=Path(shutil.which('gdb')).resolve()
    def check():
        drift={}
        for n,h in prior['source_sha256'].items():
            c=sha(ROOT.parent/n)
            if c==h:continue
            d=prior['retained_source_drift'][n];require(d['retained_sha256']==h,'retained source '+n)
            if 'snapshot' in d:require(sha(Path(d['snapshot']))==h,'snapshot '+n)
            else:
                repo,rel=n.split('/',1)
                blob=subprocess.check_output(['git','-C',str(ROOT.parent/repo),'show',d['commit']+':'+rel]);require(hashlib.sha256(blob).hexdigest()==h,'committed source '+n)
            drift[n]=dict(d,current_sha256=c)
        require(sha(cc1)==sha(a.build_gcc/'cc1')==prior['driver_selection']['cc1'],'cc1 identity')
        require(sha(gdb)==old['gdb_sha256']==scalar['gdb_sha256'],'GDB identity')
        for n,h in prior['tools_sha256'].items():
            if n!='kcc':require(sha(bin/n)==h,'tool '+n)
        for n,h in prior['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
        for n,h in prior['generated'].items():require(sha(a.build_gcc/n)==h,'generated '+n)
        return drift
    drift=check()
    key=lambda r:tuple(r[k] for k in ('bits','arch','opt','fixture'))
    prev={key(r):r for r in old['rows']};sref={key(r):r for r in scalar['rows']};jobs={key(r):r for r in scan['natural_rows'] if r['cell'].startswith('main-')};require(len(prev)==len(jobs)==844 and set(prev)==set(jobs) and len(sref)==296 and set(sref)<=set(jobs),'natural domain')
    include=set()
    for n in ('PDP6-GCC-AC0-PACKED-20261205-V186.json','PDP6-GCC-PACKED-UNION-REGRESSION-20261205-V192.json','PDP6-GCC-PACKED-MIXED-GRID-REGRESSION-20261205-V194.json'):
        f=M/n;ancestry[n]=sha(f);include.update(key(r) for r in load(f)['rows'])
    require(len(include)==148,'include domain')
    # exec each observer in its own namespace. Prefix only the scalar
    # print output, leaving the observer logic and source anchors intact.
    wrapper=w/'scalar-isolated-v261.gdb.py'
    wrapper_text='import builtins\nfrom pathlib import Path\n' + 'def scalar_print(*args, **kw):\n    builtins.print("SCALAR", *args, **kw)\n' + 'exec(compile(Path(%r).read_text(), %r, "exec"), {"print": scalar_print, "__name__": "scalar_observer"})\n'%(str(SCALAR),str(SCALAR))
    if not a.audit:wrapper.write_text(wrapper_text,encoding='ascii')
    require(wrapper.read_text()==wrapper_text,'isolated observer identity')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(n,None)
    df=('caller','site','store','sign','width','pos','reg_mode','reg','operand_mode','operand','nested','derived','reconstruct','reload_completed','count')
    sf=('branch','mode','address','scalar_flag','in_struct','volatile','metadata','type','precision','align','offset','size','caller','site','reload_completed','count')
    def parse(txt,prefix,fields):
        found=[dict(zip(fields,json.loads(l[len(prefix)+6:]))) for l in txt.splitlines() if l.startswith(prefix+'TRACE ')]
        done=re.findall(r'^'+prefix+r'TRACE_DONE (\d+) 0$',txt,re.M);require(done==[str(sum(t['count'] for t in found))],'trace completion '+prefix);return found
    def cell(item):
        k,r=item;bits,arch,opt,name=k;d=w/r['cell'];src=a.frame_work/'natural-scan-r3-v220b'/r['cell']/'oracle.c';f=d/'oracle.c';asm=d/'oracle.s';log=d/'trace.log';cmdfile=d/'command.json';require(sha(src)==r['source_sha256']==prev[k]['input_sha256'],'input identity')
        require(sha(a.frame_work/'natural-scan-r3-v220b'/r['cell']/'oracle.s')==r['assembly_sha256']==current[r['cell']]['old_assembly_sha256'] and current[r['cell']]['source_sha256']==r['source_sha256'],'current assembly identity')
        if not a.audit:
            d.mkdir();f.write_bytes(src.read_bytes());args=[bin/'pdp10-dec-none-gcc','-###','-march='+arch,'-mlong-long-%dbit'%bits,'-std=c99','-'+opt,'-fno-builtin','-fno-common','-ffreestanding','-I',ROOT/'support/gcc','-I',ROOT/'support/common']
            if k in include:args+=['-I',ROOT/'support/include']
            args+=['-S','oracle.c','-o','oracle.s'];p=subprocess.run(list(map(str,args)),cwd=d,env=env,capture_output=True,text=True,check=True);lines=[shlex.split(s) for s in p.stderr.splitlines() if s.lstrip().startswith('"')];cmds=[x for x in lines if x and Path(x[0]).name=='cc1'];require(len(cmds)==1 and Path(cmds[0][0]).resolve()==cc1.resolve(),'driver command');cmd=cmds[0];cmdfile.write_text(json.dumps(cmd,indent=2)+'\n')
            run=[str(gdb),'-nx','-batch','-ex','set pagination off','-ex','set confirm off','-ex','source '+str(DERIVED)]
            if k in sref:run+=['-ex','source '+str(wrapper)]
            with log.open('wb') as out:subprocess.run([*run,'-ex','run '+shlex.join(cmd[1:]),str(cc1)],cwd=d,env=env,stdout=out,stderr=subprocess.STDOUT,check=True,timeout=120)
        require(sha(f)==r['source_sha256'] and sha(asm)==current[r['cell']]['assembly_sha256'],'current emitted assembly '+r['cell']);txt=log.read_text();require('TRACE_ERROR' not in txt and 'Python Exception' not in txt,'trace error '+r['cell'])
        traces=parse(txt,'',df);splits=[json.loads(l[6:]) for l in txt.splitlines() if l.startswith('SPLIT ')];late=[json.loads(l[5:]) for l in txt.splitlines() if l.startswith('LATE ')]
        for t in traces:require(t['reload_completed']==1 and not (t['reconstruct'] and t['store'] and t['reg']=='REG:0'),'invalid final output '+r['cell'])
        require(all(x[0]>0 and x[3]==0 for x in splits),'early split domain')
        st=None
        if k in sref:
            st=parse(txt,'SCALAR ',sf)
            for t in st:
                require(t['branch'] in ('flag','frame-narrow','frame-si') and t['address'].split('(')[0]!='MEM' and t['type']!='POINTER_TYPE','excluded scalar operand')
                if t['branch']=='flag':require(t['scalar_flag']==1,'flag branch')
                else:
                    require(t['scalar_flag']==0,'fallback flag')
                    if t['branch']=='frame-narrow':require(t['mode'] in ('QImode','HImode') and t['metadata']!='none','narrow fallback')
                    else:require(t['mode']=='SImode' and t['align']<36,'SI fallback')
        print('PASS',r['cell'],flush=True)
        return dict(cell=r['cell'],bits=bits,arch=arch,opt=opt,fixture=name,input_sha256=sha(f),assembly_sha256=sha(asm),trace_rows=traces,split_rows=splits,late_rows=late,scalar_rows=st,command_sha256=sha(cmdfile),trace_log_sha256=sha(log),identical_assembly=current[r['cell']]['identical'])
    require(0<=a.start<a.stop<=844,'chunk bounds')
    selected=sorted(jobs.items())[a.start:a.stop]
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:rows=list(ex.map(cell,selected))
    require(len(rows)==a.stop-a.start,'chunk completion')
    branches=Counter();sites=Counter();recon=Counter();split=Counter();late=Counter();sb=Counter();ss=Counter();fallback=Counter()
    for r in rows:
        for t in r['trace_rows']:
            kind='derived' if t['derived'] else 'nested' if t['nested'] else 'ordinary';branches[kind]+=t['count'];sites[t['caller'],t['site'],kind]+=t['count']
            if t['reconstruct']:recon[t['store'],t['reg'],t['operand']]+=t['count']
        for pos,dest,src,reload,n in r['split_rows']:split[pos,dest,src,reload]+=n
        for alt,n in r['late_rows']:late[alt]+=n
        for t in r['scalar_rows'] or []:
            sb[t['branch']]+=t['count'];ss[t['caller'],t['site'],t['branch']]+=t['count']
            if t['branch']!='flag':fallback[tuple(t[k] for k in sf[:-1])]+=t['count']
    require(len(rows)==len(selected),'observer domain');require(check()==drift,'live sources changed during run')
    pairs=lambda c:[list(k)+[v] for k,v in sorted(c.items())]
    result=dict(schema='gcc-pdp6-provenance-v261',parent_sha256=sha(PARENT),manifest_sha256=ancestry,retained_source_drift=drift,cc1_sha256=sha(cc1),gdb_sha256=sha(gdb),script_sha256=sha(Path(__file__)),wrapper_sha256=sha(wrapper),trace_sha256={'derived':sha(DERIVED),'scalar':sha(SCALAR)},rows=rows,chunk=[a.start,a.stop],compiled_configurations=len(rows),scalar_configurations=sum(r['scalar_rows'] is not None for r in rows),branches=dict(branches),sites=pairs(sites),reconstruction_operands=pairs(recon),early_splits=pairs(split),late_alternatives=dict(late),scalar_branches=dict(sb),scalar_sites=pairs(ss),frame_shapes=pairs(fallback),new_guest_runs=0,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',len(rows),'natural translations;',result['scalar_configurations'],'scalar observer cells;',dict(branches),dict(sb),flush=True)


if __name__=='__main__':main()
