#!/usr/bin/env python3
"""Execute a bounded subset of actual v275 printer sequences on both models."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy

ROOT=Path.home()/'git/pdp10-testkit'
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
sha,load,require=T['sha'],T['load'],T['require']
C,L,guest=T['C'],T['L'],T['guest']
WORD,HALF,DATA,SLOT,MARK=T['WORD'],T['HALF'],T['DATA'],T['SLOT'],T['MARK']
CC='813f410f4bb1635e8df4d8e49634d71f19a8bc4e07f946e3cf2409d26a49be6b'

def vectors(c):
    # The native signed HI test uses exactly 18 defined bits.
    # A logical store uses the existing 16-bit stream representation.
    for value,source in ((0,0),(WORD,WORD),(0o400001777776,0o525252),
                         (0o377777400000,0o252525)):
        for size,start in ((18,0),(18,18)) if c['code']!=80 else ((18,0),(18,18),(16,2),(16,20),(1,0),(1,1),(1,20),(1,21),(1,35)):
            before=[(0o123456701234+i*0o10203)&WORD for i in range(15)]
            a,p=c['a'],c['p']
            before[a]=source
            ptr=((36-start-size)<<30)|(size<<24)|DATA
            if c['shape']=='reg':
                before[p]=ptr
            else:
                before[p]=SLOT-1
            mem=[value,value^WORD,0,ptr if c['shape']=='slot' else 0]
            after=list(before);want=list(mem)
            n=16 if size==1 else size
            shift=72-start-n
            both=(mem[0]<<36)|mem[1]
            if c['code']==80:
                mask=((1<<n)-1)<<shift
                both=(both&~mask)|((before[a]&((1<<n)-1))<<shift)
                want[0]=both>>36;want[1]=both&WORD
            else:
                z=(both>>shift)&HALF
                after[a]=z if z<1<<17 else z|(WORD^HALF)
            yield dict(before=before,after=after,mem=mem,expected_mem=want)

def harness(seq,rows,negative):
    # Use the same literal and label handling as the original load oracle;
    # stores must compare the updated target words, not the initial image.
    import re
    lit=T['V']['I']['V']['literal']
    out=['.text','.globl main','main:']
    labels=re.findall(r'^([%A-Za-z.$][\w.$]*):',seq,re.M)
    for n,r in enumerate(rows,1):
        s=seq
        for label in labels:
            s=re.sub(r'(?<![\w.$])'+re.escape(label)+r'(?![\w.$])','T%d%s'%(n,label.lstrip('%')),s)
        out+=[' move 0,17',' movem 0,saved_sp',' movei 0,%o'%n,' movem 0,fail_id']
        for j,z in enumerate(r['mem']):out+=[' move 0,'+lit(z),' movem 0,0%o'%(DATA+j)]
        out+=[' move %o,%s'%(j,lit(z)) for j,z in enumerate(r['before'])]
        out+=[s]
        for j,z in enumerate(r['after']):
            if negative and n==1 and j==1:z^=1
            out+=[' came %o,%s'%(j,lit(z)),' jrst failed']
        out+=[' came 17,saved_sp',' jrst failed']
        for j,z in enumerate(r['expected_mem']):
            out+=[' move 0,0%o'%(DATA+j),' came 0,'+lit(z),' jrst failed']
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(out)+'\n'

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','printer','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    require(sha(a.prefix/T['LIB'])==CC,'compiler')
    r=load(a.printer.with_suffix('.json'))
    require(r['cc1_sha256']==CC and not r['errors'] and not r['deviations'],'printer')
    tasks=[]
    for q in r['profiles']:
        if not q['profile'].startswith('pdp6-'):continue
        for x in q['results']:
            c=r['rows'][x['index']]
            # Cover disjoint and tied registers and a disjoint slot.
            if not c['vol']:continue
            if (c['shape']=='reg' and (c['a'],c['p']) in ((1,4),(4,4),(0,4),(4,0),(0,0),(14,14))) or (c['shape']=='slot' and (c['a'],c['p'])==(1,14)):
                tasks.append((q['profile'],x,c,False))
                if c['shape']=='reg' and (c['a'],c['p'])==(1,4):
                    tasks.append((q['profile'],x,c,True))
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    def execute(t):
        profile,x,c,negative=t;name='%s-%03d-%s'%(profile,x['index'],'neg' if negative else 'guest')
        d=a.work/name;d.mkdir()
        f=a.printer/profile/('seq-%03d.s'%x['index'])
        require(sha(f)==x['sequence_sha256'],'sequence')
        vv=list(vectors(c))
        if negative:vv=vv[:1]
        src=d/'oracle.s';src.write_text(harness(f.read_text(),vv,negative))
        objs=[]
        for k,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%k);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%k),env);objs.append(obj)
        L['run']([a.prefix/'bin/dlink','--integer-abi='+profile.split('-')[1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs],d/'link.log',env)
        addr,link=C['replay'](objs,{},d,(),False)
        want=(1,1) if negative else (0,0)
        logs=guest(a.prefix/'bin',d,addr,env,want,False)
        return dict(cell=name,profile=profile,row=x['index'],negative=negative,checks=len(vv),
                    source_sha256=sha(src),sequence_sha256=sha(f),objects=[sha(o) for o in objs],**link,**logs)
    def collect(t):
        try:return execute(t),None
        except Exception as e:return None,dict(profile=t[0],row=t[1]['index'],negative=t[3],error=str(e))
    with ThreadPoolExecutor(max_workers=4) as ex:done=list(ex.map(collect,tasks))
    rows=[r for r,e in done if r];errors=[e for r,e in done if e]
    p=dict(schema='gcc-pdp6-signed-storehi-exec-v681',cc1_sha256=CC,script_sha256=sha(__file__),printer_sha256=sha(a.printer.with_suffix('.json')),
           rows=rows,errors=errors,planned_cells=len(tasks),completed_cells=len(rows),positive_checks=2*sum(q['checks'] for q in rows if not q['negative']),
           negative_runs=2*sum(q['negative'] for q in rows),source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(p,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',len(rows),'of',len(tasks),'cells;',len(errors),'errors;',p['positive_checks'],'positive checks')
    if errors:raise SystemExit(1)
if __name__=='__main__':main()
