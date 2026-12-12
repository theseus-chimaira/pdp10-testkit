#!/usr/bin/env python3
"""Check isolated V500 signed-HI constant fragments, not typed C loads.

The forced <ap> stack forms are not executable final RTL and are
retained as an explicit gap.  Execute register, slot, indirect,
constant, direct and native preincrement contexts.  The watched
domain is data and pointer core words, not stack traffic or fetches.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import runpy
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
R=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-byte-requests-v468.py'))
sha,load,require=T['sha'],T['load'],T['require']
C,L,guest=T['C'],T['L'],T['guest']
WORD,HALF,DATA,SLOT,MARK=T['WORD'],T['HALF'],T['DATA'],T['SLOT'],R['MARK']
S=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-signed-storehi-exec-v275.py'))
STACK=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-stack-r3-v263.py'))
SP,FAKE_SP,GUARDS,GUARD=(STACK[k] for k in ('SP','FAKE_SP','GUARDS','GUARD'))
VALUES=((0,0),(WORD,WORD),(0o400001777776,0o525252),(0o377777400000,0o252525))

def vectors(c):
    """Native signed HI and native/logical store policy from V275.

    Deliberately do not assign C exact16 signed semantics to raw
    HImode printer cases. PRE_INC tied store uses the same-word
    increment, so the low half is unchanged by the increment.
    """
    shape=c['shape'];a,p=c['a'],c['p'];store=c['code']==80
    geometry=((18,0),(18,18))
    if store:geometry+=((16,2),(16,20),(1,20),(1,35))
    if shape=='constant':geometry=((c['size'],c['start']),)
    elif shape=='direct':geometry=((18,0),(18,18),(16,2),(16,20)) if store else ((18,0),(18,18))
    elif shape=='preinc':geometry=((18,18),) if store and a==p else ((18,18),(18,36))
    for value,source in VALUES:
        for size,start in geometry:
            before=[(0o123456701234+i*0o10203)&WORD for i in range(15)]
            before[a]=source
            target=DATA+start//36;pos=start%36
            ptr=((36-pos-size)<<30)|(size<<24)|target
            mem=[value,value^WORD,GUARD,GUARD]
            slot=SP-1 if shape=='stack' else SLOT
            if shape=='reg':before[p]=ptr
            elif shape=='slot':before[p]=slot-1
            elif shape=='indirect':before[p]=slot
            elif shape=='preinc':before[p]=((18 if start==18 else 0)<<30)|(18<<24)|DATA
            elif shape not in ('direct','constant','stack'):raise ValueError('shape')
            extra={i:GUARD for i in GUARDS}
            if shape=='stack':extra[slot]=ptr
            elif shape in ('slot','indirect','direct'):mem[3]=ptr
            after=list(before);want=list(mem)
            if shape=='preinc':after[p]=ptr
            n=16 if size==1 else size
            shift=72-start-n;bits=(mem[0]<<36)|mem[1]
            if store:
                mask=((1<<n)-1)<<shift
                bits=(bits&~mask)|((before[a]&((1<<n)-1))<<shift)
                want[0]=bits>>36;want[1]=bits&WORD
            else:
                # Existing raw printer contract: the high-alignment
                # S=1 path explicitly signs the reconstructed 16 bits.
                # The low-alignment path feeds a raw 16-bit value to
                # HRRE (18-bit sign); typed C precision conversion is
                # a separate producer obligation.
                assert size in (1,16) and c['code'] in (78,79)
                result=(bits>>shift)&65535
                after[a]=(result| (WORD^65535)) if c['code']==78 and result&32768 else result
            requests=[]
            if shape in ('slot','indirect','stack'):
                requests.append([slot,1,0])
                if size!=1:requests.append([slot,1,0])
            elif shape=='direct':requests.append([SLOT,1,0])
            if size==1:requests.extend([[DATA+(start+k)//36,1,int(store)] for k in range(n)])
            else:requests.append([target,1,int(store)])
            yield dict(before=before,after=after,mem=mem,expected_mem=want,extra=extra,want=requests)

def harness(group,negative=False):
    lit=T['V']['I']['V']['literal']
    out=['.text','.globl main','main:',' movem 17,saved_sp'];wanted=[];indices=[]
    for i,c,seq in group:
        seq=re.sub(r'\bbitdata\b','0%o'%(SLOT if c['shape']=='direct' else DATA),seq)
        labels=re.findall(r'^([%A-Za-z.$][\w.$]*):',seq,re.M)
        for v in vectors(c):
            n=len(wanted)+1
            body=seq
            for label in labels:
                body=re.sub(r'(?<![\w.$])'+re.escape(label)+r'(?![\w.$])','T%d%s'%(n,label.lstrip('%')),body)
            out+=[' movei 0,%o'%n,' movem 0,fail_id']
            for addr,value in list(enumerate(v['mem'],DATA))+sorted(v['extra'].items()):
                out+=[' move 0,'+lit(value),' movem 0,0%o'%addr]
            out+=[' move 17,'+lit(FAKE_SP)]
            out+=[' move %o,%s'%(j,lit(z)) for j,z in enumerate(v['before'])]
            out+=[' setom 0%o'%MARK,body,' setzm 0%o'%MARK]
            for j,z in enumerate(v['after']):
                if negative and n==1 and j==1:z^=1
                out+=[' came %o,%s'%(j,lit(z)),' jrst failed']
            out+=[' came 17,'+lit(FAKE_SP),' jrst failed']
            for addr,value in list(enumerate(v['expected_mem'],DATA))+sorted(v['extra'].items()):
                out+=[' move 0,0%o'%addr,' came 0,'+lit(value),' jrst failed']
            out+=[' move 17,saved_sp']
            wanted.append(v['want']);indices.append(i)
            if negative:break
        if negative:break
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' move 17,saved_sp',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(out)+'\n',wanted,indices

def inspect(raw,wanted):
    # Existing V468 data-request comparison; scratch stack accesses
    # are not included in this domain. Preserve their raw trace.
    lines=[]
    scratch=0
    for line in raw.splitlines():
        if line.startswith('WATCH202 '):
            addr=int(line.split()[1],8)
            if SP<addr<=SP+2:
                scratch+=1
                continue
        lines.append(line)
    return R['inspect']('\n'.join(lines),wanted),scratch

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','replay','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();p=a.prefix.resolve();w=a.work.resolve();w.mkdir()
    dep=R['anchored'](M/'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json','fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f')
    sys=R['anchored'](M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    old=R['anchored'](M/'PDP6-GCC-DYNAMIC-REBIND-20261207-V297.json','7fab1666ec0d228730b97837ab5f9c74f4be9d41426035b6f58ab981dbbd4994')
    cc=p/T['LIB']
    def bind():
        require(sha(cc)==dep['compiler_sha256'],'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
    bind()
    replay=load(a.replay)
    require(replay['cc1_sha256']==sha(cc) and replay['counts']=={'PASS':48} and replay['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-dynamic-replay-v500.py'),'current replay')
    bo=R['anchored'](M/'PDP6-GCC-BOOLEAN-MEMORY-20261207-V256.json','2693d0746fc13ce5e3f47576ca4e038caff82ed4b2762694133bacbea5765f37')
    model=bo['observer'];ob=Path.home()/'tmp/gcc-boolean-v256.gZoM8oKL/boolean-v256/observer'
    for k,h in model['input_sha256'].items():require(sha(ROOT.parent/k)==h,'observer input '+k)
    exe=ob/'pdp6-aap-watch-v202'
    for f,k in ((exe.name,'observer_sha256'),('apr-batch-core-v1.c','generated_cpu_sha256'),('batch-watch-v202.c','adapter_sha256')):require(sha(ob/f)==model[k],'observer '+f)
    jobs=[];excluded=[]
    for family in ('signed-storehi-length-v275-v297',):
        hist=R['anchored'](Path(old['private_work'])/(family+'.json'),old['reports'][family+'.json'])
        require(not hist['errors'] and not hist['deviations'],'historical printer')
        for r in hist['profiles']:
            profile=r['profile'];q=next(x for x in replay['rows'] if x['family']==family and x['profile']==profile)
            d=a.replay.with_suffix('')/family/profile
            require(sha(d/'gdb.log')==q['log_sha256'] and sha(d/'probe.gdb')==q['script_sha256'],'current printer')
            groups={}
            for x in r['results']:
                i=x['index'];c=hist['rows'][i];f=d/('seq-%03d.s'%i)
                require(sha(f)==x['sequence_sha256']==q['sequence_sha256'][f.name],'sequence')
                if not (c['code'] in (78,79) and c['shape']=='constant' and c['size'] in (1,16)):
                    excluded.append(dict(family=family,profile=profile,index=i,reason='already covered by V522'))
                    continue
                groups.setdefault(c['shape'],[]).append((i,c,f.read_text()))
            for shape,rows in sorted(groups.items()):
                for j in range(0,len(rows),2):jobs.append((family,profile,shape,j//2,rows[j:j+2],False))
                jobs.append((family,profile,shape,0,rows[:1],True))
    require(sum(len(x[4]) for x in jobs if not x[5])==120 and len(excluded)==600,'context extent')
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    def task(j):
        family,profile,shape,k,group,neg=j
        name=family+'-'+profile+'-'+shape+'-'+('neg' if neg else 'guest')+'-%03d'%k
        d=w/name;d.mkdir()
        r=dict(cell=name,family=family,profile=profile,shape=shape,indices=[x[0] for x in group],negative=neg,status='FAIL')
        try:
            src=d/'oracle.s';text,wanted,indices=harness(group,neg);src.write_text(text)
            objs=[]
            for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
                obj=d/('%d.dobj'%i);L['run']([p/'bin/das','-c','-o',obj,s],d/('%d-as.log'%i),env);objs.append(obj)
            L['run']([p/'bin/dlink','--integer-abi='+profile.split('-')[1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs],d/'link.log',env)
            addr,link=C['replay'](objs,{},d,(),False);require(max(addr.values())<DATA,'image extent')
            expected=(1,1) if neg else (0,0)
            logs=guest(p/'bin',d,addr,env,expected,False)
            r.update(checks=len(wanted),expected=list(expected),source_sha256=sha(src),objects=[sha(o) for o in objs],**link,**logs)
            if not neg:
                log=d/'watch.log'
                L['run']([exe,d/'batch-v196.txt'],log,dict(env,WATCH202_S='%o'%DATA,WATCH202_P='%o'%(SP-5),WATCH202_M='%o'%MARK))
                raw=log.read_text()
                require('P10RUN_STOP_V1 HALT' in raw and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[k]) in raw for i,k in enumerate(('__test_exit','fail_id'))),'observer result')
                observed,scratch=inspect(raw,wanted)
                r.update(scratch_requests=scratch,intervals=len(wanted),requests=sum(map(len,observed)),groups=observed,vector_indices=indices,watch_sha256=sha(log))
            r['status']='PASS'
        except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
        print(r['status'],name,r.get('checks'),r.get('error',''),flush=True)
        return r
    rows=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=2) as pool:
        for r in pool.map(task,jobs):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
    bind()
    ok=[r for r in rows if r['status']=='PASS'];positive=[r for r in ok if not r['negative']]
    report=dict(schema='gcc-pdp6-raw-signed-exact16-v530',compiler_sha256=sha(cc),script_sha256=sha(__file__),replay_sha256=sha(a.replay),oracle_sha256=sha(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'),observer_sha256=model['observer_sha256'],rows=rows,excluded=excluded,counts=dict(Counter(r['status'] for r in rows)),planned=len(jobs),contexts=sum(len(r['indices']) for r in positive),positive_checks=2*sum(r['checks'] for r in positive),intervals=sum(r['intervals'] for r in positive),requests=sum(r['requests'] for r in positive),model_runs=2*len(ok),negative_model_runs=2*sum(r['negative'] for r in ok),full_context_complete=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',report['counts'],report['contexts'],report['intervals'],report['requests'],flush=True)
    require(len(ok)==len(jobs),'review required')
if __name__=='__main__':main()
