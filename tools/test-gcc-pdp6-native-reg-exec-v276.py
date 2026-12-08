#!/usr/bin/env python3
"""Execute native register mask sequences, grouping by operation and width."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy

ROOT=Path(__file__).resolve().parents[1]
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
E=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-signed-storehi-exec-v275.py'))
sha,load,require=T['sha'],T['load'],T['require']
C,L,guest=T['C'],T['L'],T['guest']
WORD,DATA=T['WORD'],T['DATA']

def vectors(c):
    for value in (0,WORD,1<<35,0o525252525252,0o252525252525,
                  1<<(c['n']-1),1<<c['n']):
        before=[(0o123456701234+i*0o10203)&WORD for i in range(15)]
        before[c['b']]=value
        after=list(before)
        after[c['a']]=value&((1<<c['n'])-1)
        mem=[value^WORD,value,0o123456701234,0o765432107654]
        yield dict(before=before,after=after,mem=mem,expected_mem=mem)

def harness(group,negative):
    # The earlier harness emits one complete case sequence. Its local
    # fail_id values are replaced with a unique, monotonically increasing
    # index for the combined group.
    out=['.text','.globl main','main:'];n=0
    for c,seq in group:
        vv=list(vectors(c))
        if negative:vv=vv[:1]
        text=E['harness'](seq,vv,negative).splitlines()
        end=text.index(' setzm fail_id')
        for line in text[3:end]:
            if line.startswith(' movei 0,'):
                n+=1;line=' movei 0,%o'%n
            out.append(line)
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(out)+'\n',n

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','printer','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--cc1-sha256',required=True)
    a=ap.parse_args();a.work.mkdir()
    require(sha(a.prefix/T['LIB'])==a.cc1_sha256,'compiler')
    r=load(a.printer.with_suffix('.json'))
    require(r['cc1_sha256']==a.cc1_sha256 and not r['errors'] and not r['deviations'] and not r['rejected'],'printer')
    tasks=[]
    for q in r['profiles']:
        if not q['profile'].startswith('pdp6-'):continue
        groups={}
        for x in q['results']:
            c=r['rows'][x['index']]
            groups.setdefault((c['code'],c['n']),[]).append(x)
        for key,group in sorted(groups.items()):
            tasks.append((q['profile'],key,group,False))
        key,group=next(iter(groups.items()))
        tasks.append((q['profile'],key,group[:1],True))
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    def execute(t):
        profile,key,xs,negative=t
        name='%s-%d-%d-%s'%(profile,*key,'neg' if negative else 'guest')
        d=a.work/name;d.mkdir()
        group=[]
        for x in xs:
            f=a.printer/profile/('seq-%03d.s'%x['index'])
            require(sha(f)==x['sequence_sha256'],'sequence')
            group.append((r['rows'][x['index']],f.read_text()))
        src=d/'oracle.s';text,n=harness(group,negative);src.write_text(text)
        objs=[]
        for k,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%k);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%k),env);objs.append(obj)
        L['run']([a.prefix/'bin/dlink','--integer-abi='+profile.split('-')[1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs],d/'link.log',env)
        addr,link=C['replay'](objs,{},d,(),False);require(max(addr.values())<DATA,'image extent')
        logs=guest(a.prefix/'bin',d,addr,env,(1,1) if negative else (0,0),False)
        return dict(cell=name,profile=profile,indices=[x['index'] for x in xs],negative=negative,checks=n,
                    source_sha256=sha(src),objects=[sha(o) for o in objs],**link,**logs)
    def collect(t):
        try:return execute(t),None
        except Exception as e:return None,dict(profile=t[0],key=t[1],negative=t[3],error=str(e))
    with ThreadPoolExecutor(max_workers=4) as ex:done=list(ex.map(collect,tasks))
    rows=[r for r,e in done if r];errors=[e for r,e in done if e]
    p=dict(schema='gcc-pdp6-native-reg-exec-v276',cc1_sha256=a.cc1_sha256,script_sha256=sha(__file__),printer_sha256=sha(a.printer.with_suffix('.json')),
           rows=rows,errors=errors,planned_cells=len(tasks),completed_cells=len(rows),positive_checks=2*sum(q['checks'] for q in rows if not q['negative']),
           negative_runs=2*sum(q['negative'] for q in rows),source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(p,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',len(rows),'of',len(tasks),'cells;',len(errors),'errors;',p['positive_checks'],'positive checks')
    if errors:raise SystemExit(1)
if __name__=='__main__':main()
