#!/usr/bin/env python3
"""Execute V524 residual register, stack, BLT setup, EXTV and MOVDI contexts.

Reuse the V275/V522 full-register and memory oracle and V500 exact
printer identities. The expected values come from the RTL contracts,
not from interpreting the emitted assembler. Dead destination words
are not checked; volatile doubleword loads retain both word accesses.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import traceback

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
S=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-stack-r3-v263.py'))
R=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-byte-requests-v468.py'))
sha,load,require=T['sha'],T['load'],T['require']
C,L,guest=T['C'],T['L'],T['guest']
WORD,HALF,DATA=T['WORD'],T['HALF'],T['DATA']
SP,FAKE_SP=S['SP'],S['FAKE_SP']
MARK=R['MARK']
FAMILIES=('native-reg-length-v276-v297','stack','blt','extv','movdi')

def vectors(row):
    c=row['operand'];fam=row['family'];bits=int(row['profile'].split('-')[1])
    values=(0,WORD,0o525252525252,0o252525252525)
    if fam=='extv':
        n,pos=c['width'],c['pos']
        if c['shape']=='qi' and (n,pos)==(18,18):n,pos=9,27
        shift=36-pos-n
        values+=((1<<(n-1))<<shift,((1<<(n-1))-1)<<shift)
    if fam=='native-reg-length-v276-v297':
        values+=(1<<(c['n']-1),1<<c['n'])
    if fam=='stack':
        values=(0,HALF,WORD^HALF,WORD,0o400001777776,FAKE_SP)
    for i,value in enumerate(values):
        before=[(0o123456701234+j*0o10203)&WORD for j in range(15)]
        mem={DATA:value,DATA+1:value^WORD,DATA+2:0o112233445566,DATA+3:0o665544332211}
        sp=FAKE_SP;after=before[:];want=dict(mem);requests=[];dead=set()
        if fam=='native-reg-length-v276-v297':
            before[c['b']]=value;after=before[:];after[c['a']]=value&((1<<c['n'])-1)
        elif fam=='stack':
            sp=value;after[c['a']]=(sp+c['offset'])&HALF
        elif fam=='blt':
            # Register-held word addresses may carry unrelated LH bits.
            for j in (4,5,7):before[j]=(value&~HALF)|((DATA+j+i)&HALF)
            sp=(FAKE_SP&~HALF)|((SP+i)&HALF)
            def ea(x):
                kind,reg,off=x
                return off&HALF if kind=='const' else (((sp if reg==15 else before[reg])+off)&HALF)
            after=before[:];after[c['a']]=(ea(c['src'])<<18)|ea(c['dst'])
        elif fam=='extv':
            shape=c['shape'];a=c['a'];n,pos=c['width'],c['pos']
            if shape in ('same','other'):before[a if shape=='same' else 7]=value
            else:
                before[5]=DATA if shape=='qi' else DATA-1
                requests=[[DATA,1,0]]
                if shape=='qi' and (n,pos)==(18,18):n,pos=9,27
            after=before[:];z=(value>>(36-pos-n))&((1<<n)-1)
            after[a]=(z-(1<<n) if z&(1<<(n-1)) else z)&WORD
        elif fam=='movdi':
            a,b=c['dst'],c['src'];shape=c['shape'];unused=0 if c['vol'] else c['dead']
            if shape=='reg':
                before[b]=value;before[b+1]=value^WORD
                pair=before[b:b+2]
            elif shape=='load':
                before[b]=DATA;pair=[mem[DATA],mem[DATA+1]]
                order=(1,0) if b==a else (0,1)
                requests=[[DATA+j,1,0] for j in order if not unused&(1<<j)]
            elif shape=='const':
                lo=35 if bits==71 else 36
                pair=[(b>>lo)&WORD,b&((1<<lo)-1)]
                if bits==71 and pair[0]&(1<<35):pair[1]|=1<<35
            elif shape=='store':
                before[a]=DATA
                if c['alt']==5:pair=[0,0]
                else:
                    before[b]=value;before[b+1]=value^WORD;pair=before[b:b+2]
                want.update({DATA:pair[0],DATA+1:pair[1]})
                # SETZM is a read-modify-write on the PDP-6 memory bus.
                requests=[[DATA+j,int(c['alt']==5),1] for j in (0,1)]
            else:raise ValueError(shape)
            after=before[:]
            if shape!='store':
                dead={a+j for j in (0,1) if unused&(1<<j)}
                for j in (0,1):
                    if a+j not in dead:after[a+j]=pair[j]
        yield dict(before=before,after=after,mem=mem,want=want,sp=sp,dead=dead,requests=requests)

def harness(group,negative=False):
    lit=T['V']['I']['V']['literal']
    out=['.text','.globl main','main:',' movem 17,saved_sp'];wanted=[];indices=[]
    for row,seq in group:
        for v in vectors(row):
            n=len(wanted)+1
            out+=[' movei 0,%o'%n,' movem 0,fail_id']
            for addr,value in sorted(v['mem'].items()):out+=[' move 0,'+lit(value),' movem 0,0%o'%addr]
            out+=[' move 17,'+lit(v['sp'])]
            out+=[' move %o,%s'%(j,lit(z)) for j,z in enumerate(v['before'])]
            out+=[' setom 0%o'%MARK,seq,' setzm 0%o'%MARK]
            for j,z in enumerate(v['after']):
                if j in v['dead']:continue
                if negative and n==1 and j==1:z^=1
                out+=[' came %o,%s'%(j,lit(z)),' jrst failed']
            out+=[' came 17,'+lit(v['sp']),' jrst failed']
            for addr,value in sorted(v['want'].items()):out+=[' move 0,0%o'%addr,' came 0,'+lit(value),' jrst failed']
            out+=[' move 17,saved_sp']
            wanted.append(v['requests']);indices.append(row['index'])
            if negative:break
        if negative:break
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' move 17,saved_sp',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(out)+'\n',wanted,indices

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    arg=ap.parse_args();p=arg.prefix.resolve();w=arg.work.resolve();w.mkdir()
    dep=R['anchored'](M/'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json','fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f')
    sys=R['anchored'](M/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json','b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042')
    prior=R['anchored'](M/'PDP6-GCC-PHASE-G-PRODUCER-CONTEXT-20261209-V524.json','453c4b604d21d49b730c906170b313f60a055974c7ea83d85d7d5775c4a2f7d6')
    v510=R['anchored'](M/'PDP6-GCC-PHASE-G-CURRENT-CONTEXT-20261209-V510.json','b143c075c1b94ff254ac1d1b9aedd95b5d5cf40372abd2d72920662108e6343d')
    cc=p/T['LIB']
    def bind():
        require(sha(cc)==dep['compiler_sha256'],'compiler')
        for k,h in dep['installed_files'].items():require(sha(p/k)==h,'file '+k)
        for k,h in sys['tool_sha256'].items():
            if k!='kcc':require(sha(p/'bin'/k)==h,'tool '+k)
    bind()
    q=prior['reports']['acceptance-v523'];index=R['anchored'](Path(q['path']),q['sha256'])
    q=v510['reports']['dynamic-v500'];replay=R['anchored'](Path(q['path']),q['sha256'])
    require(replay['cc1_sha256']==sha(cc),'current printer')
    profiles={(r['family'],r['profile']):r for r in replay['rows']}
    bo=R['anchored'](M/'PDP6-GCC-BOOLEAN-MEMORY-20261207-V256.json','2693d0746fc13ce5e3f47576ca4e038caff82ed4b2762694133bacbea5765f37')
    model=bo['observer'];ob=Path.home()/'tmp/gcc-boolean-v256.gZoM8oKL/boolean-v256/observer'
    for k,h in model['input_sha256'].items():require(sha(ROOT.parent/k)==h,'observer input '+k)
    exe=ob/'pdp6-aap-watch-v202'
    for f,k in ((exe.name,'observer_sha256'),('apr-batch-core-v1.c','generated_cpu_sha256'),('batch-watch-v202.c','adapter_sha256')):require(sha(ob/f)==model[k],'observer '+f)
    groups=defaultdict(list)
    for r in index['context_rows']:
        if r['family'] not in FAMILIES or r['status']!='PRINTER_OBSERVED' or any(not x['negative'] for x in r.get('guests',[])):continue
        fam,profile,i=r['family'],r['profile'],r['index'];f=Path(v510['work'])/'dynamic-v500'/fam/profile/('seq-%03d.s'%i)
        require(sha(f)==r['sequence_sha256']==profiles[fam,profile]['sequence_sha256'][f.name],'sequence')
        # Separate MOVDI load/store and register/constant classes so that
        # any failed group has a narrow independent diagnostic scope.
        key=(fam,profile,r['operand'].get('shape','none'))
        groups[key].append((r,f.read_text()))
    require(sum(len(x) for x in groups.values())==1650,'context extent')
    jobs=[]
    for (fam,profile,shape),rows in sorted(groups.items()):
        for j in range(0,len(rows),5):jobs.append((fam,profile,shape,j//5,rows[j:j+5],False))
        jobs.append((fam,profile,shape,0,rows[:1],True))
    env=dict(os.environ,PDP10_PREFIX=str(p),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    def task(j):
        fam,profile,shape,k,group,neg=j
        name=fam+'-'+profile+'-'+shape+'-'+('neg' if neg else 'guest')+'-%03d'%k
        d=w/name;d.mkdir()
        r=dict(cell=name,family=fam,profile=profile,shape=shape,indices=[x[0]['index'] for x in group],negative=neg,status='FAIL')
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
                L['run']([exe,d/'batch-v196.txt'],log,dict(env,WATCH202_S='%o'%DATA,WATCH202_P='%o'%(DATA+32),WATCH202_M='%o'%MARK))
                raw=log.read_text()
                require('P10RUN_STOP_V1 HALT' in raw and all('P10RUN_WORD_V1 %d %06o 000000000000'%(i,addr[k]) in raw for i,k in enumerate(('__test_exit','fail_id'))),'observer result')
                obs=R['inspect'](raw,wanted)
                r.update(intervals=len(wanted),requests=sum(map(len,obs)),groups=obs,vector_indices=indices,watch_sha256=sha(log))
            r['status']='PASS'
        except Exception as e:r.update(error=str(e),traceback=traceback.format_exc())
        print(r['status'],name,r.get('checks'),r.get('error',''),flush=True)
        return r
    rows=[]
    with (w/'progress.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(task,jobs):
            rows.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
    bind()
    ok=[r for r in rows if r['status']=='PASS'];positive=[r for r in ok if not r['negative']]
    report=dict(schema='gcc-pdp6-pair-field-context-v525',compiler_sha256=sha(cc),script_sha256=sha(__file__),replay_sha256=v510['reports']['dynamic-v500']['sha256'],prior_sha256=prior['reports']['acceptance-v523']['sha256'],observer_sha256=model['observer_sha256'],rows=rows,counts=dict(Counter(r['status'] for r in rows)),planned=len(jobs),contexts=sum(len(r['indices']) for r in positive),positive_checks=2*sum(r['checks'] for r in positive),intervals=sum(r['intervals'] for r in positive),requests=sum(r['requests'] for r in positive),model_runs=2*len(ok),negative_model_runs=2*sum(r['negative'] for r in ok),full_context_complete=False)
    with arg.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',report['counts'],report['contexts'],report['intervals'],report['requests'],flush=True)
    require(len(ok)==len(jobs),'review required')
if __name__=='__main__':main()
