#!/usr/bin/env python3
"""Audit the complete frozen matrix from retained guest and observer files.

The initial evaluator treated fixture initialization of the marker as
a begin/end event. Check the exact setup and teardown grammar instead.
No simulator or compiler execution takes place in this audit.
"""
import argparse
import json
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
sha,load,require=T['sha'],T['load'],T['require']
DATA,MARK,SLOT=T['DATA'],T['MARK'],T['SLOT']

def decode(path,group,negative):
    events=[]
    for line in path.read_text().splitlines():
        if line.startswith('WATCH202 '):
            _,a,r,w=line.split();events.append([int(a,8),int(r),int(w)])
    pos=0;actual=[]
    for row in group:
        setup=[[DATA+j,0,1] for j in range(4)]
        require(events[pos:pos+4]==setup,'setup grammar '+str((path,pos)))
        pos+=4
        require(events[pos]==[MARK,1,1],'begin marker');pos+=1
        end=next(j for j in range(pos,len(events)) if events[j][0]==MARK)
        require(events[end]==[MARK,1,1],'end marker')
        actual.append(events[pos:end]);pos=end+1
        if not negative:
            require(events[pos:pos+3]==[[a,1,0] for a in (DATA,DATA+1,SLOT)],'teardown grammar')
            pos+=3
    require(pos==len(events),'event extent')
    return actual

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('work','original','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;old=load(a.original)
    require(sha(T['PARENT'])==T['ANCHOR'] and old['parent_sha256']==T['ANCHOR'],'parent')
    require(old['cc1_sha256']==T['CC'] and old['script_sha256']==sha(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'),'original runner')
    require(old['rows']==T['cases']() and old['planned_guests']==200,'matrix identity')
    rows=old['rows'];results=[];errors=[];names=set()
    for profile in old['profiles']:
        name=profile['profile'];d=w/name
        require(sha(d/'probe.gdb')==profile['script_sha256'] and sha(d/'gdb.log')==profile['log_sha256'],'printer identity')
        require(profile['accepted']==44 and len(profile['rejects'])==4,'strict domain')
        for k,h in profile['sequences'].items():
            i=int(k);seq=(d/('seq-%03d.s'%i)).read_text()
            require(sha(d/('seq-%03d.s'%i))==h,'sequence identity')
            if not name.startswith('pdp6') or not rows[i]['vol']:continue
            vv=list(T['vectors'](rows[i]))
            tasks=[(j//24,vv[j:j+24],False) for j in range(0,len(vv),24)]+[(0,vv[:1],True)]
            for j,group,negative in tasks:
                cell='%s-%03d-%03d-%s'%(name,i,j,'neg' if negative else 'guest')
                require(cell not in names,'duplicate cell');names.add(cell);u=w/cell
                try:
                    src=u/'oracle.s'
                    require(src.read_text()==T['harness'](seq,group,negative),'retained source')
                    objs=[u/('%d.dobj'%z) for z in range(2)]
                    addr,link=T['C']['replay'](objs,{},u,(),False)
                    want=(1,1) if negative else (0,0)
                    logs=T['guest'](None,u,addr,None,want,True)
                    seen=decode(u/'watch.log',group,negative)
                    expected=[r['want'] for r in group]
                    bad=[dict(case=z+1,expected=x,actual=y) for z,(x,y) in enumerate(zip(expected,seen)) if x!=y]
                    # Lost/extra target reads must be distinguishable.
                    require(len(seen)==len(expected),'interval extent')
                    results.append(dict(cell=cell,profile=name,row=i,negative=negative,checks=len(group),request_ok=not bad,request_mismatches=bad,source_sha256=sha(src),objects=[sha(o) for o in objs],watch_sha256=sha(u/'watch.log'),intervals=len(seen),**link,**logs))
                except Exception as e:errors.append(dict(cell=cell,error=str(e)))
    require(len(names)==200 and names=={p.parent.name for p in w.glob('*/watch.log')},'exact retained matrix')
    out=dict(schema='gcc-pdp6-loadhi-context-audit-v263',parent_sha256=T['ANCHOR'],cc1_sha256=T['CC'],script_sha256=sha(__file__),original_sha256=sha(a.original),profiles=old['profiles'],guests=results,errors=errors,planned_guests=len(names),completed_guests=len(results),positive_checks=2*sum(r['checks'] for r in results if not r['negative']),negative_guest_runs=2*sum(r['negative'] for r in results),marked_intervals=sum(r['intervals'] for r in results),request_failures=sum(not r['request_ok'] for r in results),source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(out,f,sort_keys=True,indent=2);f.write('\n')
    print('AUDIT',out['completed_guests'],'cells;',len(errors),'errors;',out['request_failures'],'request failures;',out['positive_checks'],'positive checks;',out['marked_intervals'],'intervals')
    if errors or out['request_failures']:raise SystemExit(1)
if __name__=='__main__':main()
