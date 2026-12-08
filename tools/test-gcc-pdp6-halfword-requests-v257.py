#!/usr/bin/env python3
"""Check bounded physical core requests of the new word-memory forms."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-boolean-halfword-v257.py'))
sha,load,require=V['sha'],V['load'],V['require']
C,O,L,guest=V['C'],V['O'],V['L'],V['guest']
DATA=V['DATA'];MARK=DATA+2
OBS=V['B']['OBS']


def inspect(path,wanted):
    groups=[];active=None
    for line in path.read_text().splitlines():
        if not line.startswith('WATCH202 '):continue
        _,a,r,w=line.split();a=int(a,8);r=int(r);w=int(w)
        if a==MARK:
            require(w==1,'marker write')
            if active is None:active=[]
            else:groups.append(active);active=None
        elif active is not None:active.append([a,r,w])
    require(active is None and groups==wanted,'request sequence '+str([(i,x,y) for i,(x,y) in enumerate(zip(groups,wanted)) if x!=y])+str((len(groups),len(wanted))))
    return groups


def groups_for(defs,rows,lines):
    fixtures=[];wanted=[];ids=[]
    for c,seq in zip(rows,lines):
        if c['shape']!='mem':continue
        # Both ordinary and volatile printer witnesses, all direct and
        # indexed address placements. Choose a nontrivial word pair.
        r=list(V['vectors'](c,defs[c['code'],c['alt']],seq))[22]
        fixtures.append(r)
        wanted.append([[DATA,1,0 if c['dest']=='A' else 1]])
        ids.append([c['code'],c['alt'],c['a'],c['x'],c['y'],c['volatile']])
    return fixtures,wanted,ids


def harness(group):
    # Mark only the exact printer instruction in each generated fixture.
    # Require unique instruction occurrences and exact ordering.
    original=V['harness'](group,False).splitlines()
    out=[];pos=0
    for line in original:
        if pos<len(group) and line==group[pos]['seq']:
            out+=[' setom 0%o'%MARK,line,' setzm 0%o'%MARK];pos+=1
        else:out.append(line)
    require(pos==len(group),'marker placement')
    return '\n'.join(out)+'\n'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','printer-work','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir();p=load(V['PARENT'])
    require(sha(V['PARENT'])==V['ANCHOR'],'parent')
    inv=V['M']/'PDP6-GCC-MD-INVENTORY-20261207-V252.json'
    require(sha(inv)==p['manifest_sha256'][inv.name],'inventory')
    defs={(g['code'],alt['index']):d for d in load(inv)['definitions'] for g in d.get('generated',[]) for alt in d.get('alternatives',[]) if (g['code'],alt['index']) in V['SPEC']}
    require(set(defs)==set(V['SPEC']),'definitions')
    cc=a.prefix/V['LIB'];require(sha(cc)==p['cc1_sha256'],'compiler')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    ob=w/'observer';ob.mkdir();exe,model=OBS['observer'](ob)
    original=load(V['M']/'PDP6-GCC-PACKED-TRANSACTIONS-20261206-V202A.json')['observer']
    for k in ('input_sha256','generated_cpu_sha256','adapter_sha256','model_id'):require(model[k]==original[k],'observer identity '+k)
    rows=V['cases'](defs);tasks=[];printer={}
    for bits in (71,72):
        for arch in ('base','pdp6'):
            name='%s-%d'%(arch,bits);d=a.printer_work/name
            printer[name]=sha(d/'printer.s')
            lines=(d/'printer.s').read_text().splitlines()
            require(len(lines)==len(rows),'printer extent')
            group,wanted,ids=groups_for(defs,rows,lines)
            for i in range(0,len(group),90):
                tasks.append((name,i//90,group[i:i+90],wanted[i:i+90],ids[i:i+90]))
    def execute(t):
        name,k,group,wanted,ids=t;d=w/('%s-%03d'%(name,k));d.mkdir()
        src=d/'oracle.s';src.write_text(harness(group))
        objs=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%i);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%i),env);objs.append(obj)
        L['run']([a.prefix/'bin/dlink','--integer-abi='+name.split('-')[1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs],d/'link.log',env)
        addr,link=C['replay'](objs,{},d,(),False);require(max(addr.values())<DATA,'image extent')
        logs=guest(a.prefix/'bin',d,addr,env,(0,0),False)
        trace=d/'watch.log'
        L['run']([exe,d/'batch-v196.txt'],trace,dict(env,WATCH202_S='%o'%DATA,WATCH202_P='%o'%(DATA+16),WATCH202_M='%o'%MARK))
        groups=inspect(trace,wanted)
        # Additional read inside a marked interval must fail, even if
        # the final value and all other request pulses are unchanged.
        text=trace.read_text();line='WATCH202 %06o %d %d'%tuple(wanted[0][0])
        require(line in text,'negative anchor')
        neg=d/'watch-negative.log'
        # Locate the first marker, not an initialization access.
        pos=text.index('WATCH202 %06o '%MARK);pos=text.index(line,pos)
        neg.write_text(text[:pos]+('WATCH202 %06o 1 0\n'%DATA)+text[pos:])
        try:inspect(neg,wanted)
        except ValueError:pass
        else:raise ValueError('extra read accepted')
        print('PASS requests',d.name,len(groups),flush=True)
        return dict(cell=d.name,profile=name,ids=ids,groups=groups,source_sha256=sha(src),
                    objects=[sha(o) for o in objs],watch_sha256=sha(trace),negative_sha256=sha(neg),**link,**logs)
    with ThreadPoolExecutor(max_workers=2) as ex:guests=list(ex.map(execute,tasks))
    report=dict(schema='gcc-pdp6-halfword-requests-v257',parent_sha256=V['ANCHOR'],
                cc1_sha256=sha(cc),script_sha256=sha(__file__),printer_sha256=printer,
                observer=model,guests=guests,guest_runs=2*len(guests),observer_runs=len(guests),
                marked_intervals=sum(len(g['groups']) for g in guests),negative_controls=len(guests),
                source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',report['marked_intervals'],'request intervals',report['guest_runs'],'guest runs')


if __name__=='__main__':main()
