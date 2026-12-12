#!/usr/bin/env python3
"""Check V510 unresolved AP contexts through actual register elimination.

Negative offsets model allocated stack words. Positive offset +3 is
a nonoverlapping synthetic placement beyond the two temporary words,
not a claim about naturally generated calling-convention arguments.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
sha,load,require=T['sha'],T['load'],T['require']
C,O,L,guest=T['C'],T['O'],T['L'],T['guest']
DATA,MARK,WORD,HALF,LIB=T['DATA'],T['MARK'],T['WORD'],T['HALF'],T['LIB']
SP=0o40010
FAKE_SP=(0o777000<<18)|SP
GUARDS=(SP-4,SP+4)
GUARD=0o123456765432

def cases():
    return [dict(code=code,vol=vol,a=a,p=15,shape='slot',disp=off)
            for code in (76,77) for vol in (0,1) for a in (1,14,0)
            for off in (-3,-1,3)]

def script(arch,bits,rows):
    s=T['script'](arch,bits,rows)
    old="cmd('set $addr=plus_constant_wide($addr,1)')"
    require(s.count(old)==1,'script shape')
    s=s.replace(old,"cmd('set $addr=plus_constant_wide(reg_eliminate[0].from_rtx,-1)')")
    a=s.index('for i,c in enumerate(')
    s=s[:a]+'''cmd('set $old=reg_eliminate')
cmd('set reg_eliminate=(struct elim_table*)calloc(sizeof(reg_eliminate_1)/sizeof(reg_eliminate_1[0]),sizeof(struct elim_table))')
cmd('set reg_eliminate[0].from_rtx=gen_rtx_REG(SImode,17)')
cmd('set reg_eliminate[0].to_rtx=gen_rtx_REG(SImode,15)')
cmd('set reg_eliminate[0].can_eliminate=1')
'''+s[a:]
    needle="    if c['code']==77:"
    a=s.index(needle)
    s=s[:a]+'''    cmd('set reg_eliminate[0].previous_offset=%d'%(c['disp']+1))
    cmd('set $m=eliminate_regs($m,VOIDmode,0)')
    if str(v('$m->fld[0].rtx->code'))!='PLUS' or int(v('$m->fld[0].rtx->fld[0].rtx->fld[0].rtuint'))!=15 or int(v('$m->fld[0].rtx->fld[1].rtx->fld[0].rtwint'))!=c['disp'] or int(v('$m->volatil'))!=c['vol']:
        raise RuntimeError('elimination shape '+str(i))
    print('ELIM',i,c['disp'])
'''+s[a:]
    a=s.index("cmd('call (void)memcpy(&recog_data")
    s=s[:a]+'''cmd('call (void*)free(reg_eliminate)')
cmd('set reg_eliminate=$old')
'''+s[a:]
    return s

def vectors(c):
    for value in (0,WORD,0o525252525252,0o123456701234):
        for size,start in ((18,0),(18,18),(16,2),(16,20),(1,0),(1,20),(1,35)):
            before=[(0o123456701234+i*0o10203)&WORD for i in range(15)]
            ptr=((36-start-size)<<30)|(size<<24)|DATA
            mem=[value,(~value)&WORD];length=16 if size==1 else size
            result=((mem[0]<<36)|mem[1])>>(72-start-length)&((1<<length)-1)
            after=list(before);after[c['a']]=result
            slot=SP+c['disp']
            want=[[slot,1,0]]
            if size!=1:want.extend([[slot,1,0],[DATA,1,0]])
            else:want.extend([[DATA+(start+k)//36,1,0] for k in range(16)])
            yield dict(before=before,after=after,mem=mem,ptr=ptr,slot=slot,want=want,size=size)

def harness(seq,rows,negative):
    lit=T['V']['I']['V']['literal']
    labels=re.findall(r'^([%A-Za-z.$][\w.$]*):',seq,re.M)
    out=['.text','.globl main','main:',' movem 17,saved_sp']
    for n,r in enumerate(rows,1):
        s=seq
        for label in labels:
            s=re.sub(r'(?<![\w.$])'+re.escape(label)+r'(?![\w.$])','T%d%s'%(n,label.lstrip('%')),s)
        out+=[' movei 0,%o'%n,' movem 0,fail_id']
        for addr,val in [(DATA,r['mem'][0]),(DATA+1,r['mem'][1]),(r['slot'],r['ptr'])]+[(a,GUARD) for a in GUARDS]:
            out+=[' move 0,'+lit(val),' movem 0,0%o'%addr]
        out+=[' move 17,'+lit(FAKE_SP)]
        out+=[' move %o,%s'%(j,lit(v)) for j,v in enumerate(r['before'])]
        out+=[' setom 0%o'%MARK,s,' setzm 0%o'%MARK]
        for j,z in enumerate(r['after']):
            if negative and n==1 and j==1:z^=1
            out+=[' came %o,%s'%(j,lit(z)),' jrst failed']
        out+=[' came 17,'+lit(FAKE_SP),' jrst failed']
        for addr,val in [(DATA,r['mem'][0]),(DATA+1,r['mem'][1]),(r['slot'],r['ptr'])]+[(a,GUARD) for a in GUARDS]:
            out+=[' move 0,0%o'%addr,' came 0,'+lit(val),' jrst failed']
        out+=[' move 17,saved_sp']
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' move 17,saved_sp',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(out)+'\n'

def inspect(path,group,negative):
    events=T['requests'](path)
    require(len(events)==len(group),'interval extent')
    summaries=[]
    for r,e in zip(group,events):
        # The two transient stack slots are the only allowable extra
        # accesses. Verify the destination stream and pointer reads
        # independently; count stack writes and the peak offset.
        normal=[v for v in e if v[0] not in (SP+1,SP+2)]
        scratch=[v for v in e if v[0] in (SP+1,SP+2)]
        require(normal==r['want'],'data/slot requests '+str((r['want'],normal)))
        peak=max((a-SP for a,rd,wr in scratch),default=0)
        writes=[sum(w for a,rd,w in scratch if a==SP+k) for k in (1,2)]
        require(peak==(2 if r['size']==1 else 1) and writes==([1,16] if r['size']==1 else [1,0]),'stack write extent '+str((peak,writes,scratch)))
        summaries.append(dict(size=r['size'],peak=peak,writes=writes,stack_requests=len(scratch)))
    return summaries

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output','observer-work'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir()
    m=ROOT/'manifests'
    f=m/'PDP6-GCC-PHASE-G-RELOAD-PROMOTION-20261209-V494.json'
    require(sha(f)=='fee75b4dff556ff86bd80fe86d1688920ca2d3f91e0262bcf7e87b999542c25f','parent')
    dep=load(f);cc=a.prefix/LIB
    f=m/'PDP6-GCC-PHASE-G-SYSTEM-COMPILER-20261209-V444.json'
    require(sha(f)=='b6052a50b3bd93cabbaa0b232597a3cce759659b5ace202771ed7110978f6042','tool parent')
    p=load(f)
    def bind():
        require(sha(cc)==dep['compiler_sha256'],'compiler freeze')
        for n,h in dep['installed_files'].items():require(sha(a.prefix/n)==h,'installed '+n)
        for n,h in p['tool_sha256'].items():
            if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    bind()
    exe=a.observer_work/'pdp6-aap-watch-v202'
    f=m/'PDP6-GCC-BOOLEAN-MEMORY-20261207-V256.json'
    require(sha(f)=='2693d0746fc13ce5e3f47576ca4e038caff82ed4b2762694133bacbea5765f37','observer anchor')
    model=load(f)['observer']
    for k,h in model['input_sha256'].items():require(sha(ROOT.parent/k)==h,'observer input '+k)
    for f,k in ((exe.name,'observer_sha256'),('apr-batch-core-v1.c','generated_cpu_sha256'),('batch-watch-v202.c','adapter_sha256')):require(sha(a.observer_work/f)==model[k],'observer '+f)
    prior=ROOT/'manifests/PDP6-GCC-PHASE-G-CURRENT-CONTEXT-20261209-V510.json'
    require(sha(prior)=='b143c075c1b94ff254ac1d1b9aedd95b5d5cf40372abd2d72920662108e6343d','V510')
    v510=load(prior);ref=v510['reports']['acceptance-v509']
    require(sha(Path(ref['path']))==ref['sha256'],'context index')
    excluded={(r['profile'],r['operand']['code'],r['operand']['vol'],r['operand']['a']):r['index'] for r in load(ref['path'])['context_rows'] if r.get('execution_gap')}
    require(len(excluded)==48,'stack context extent')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    rows=cases();profiles=[];tasks=[];errors=[]
    for arch,bits in ((a,b) for a in ('base','pdp6') for b in (71,72)):
        name='%s-%d'%(arch,bits);d=w/name;d.mkdir()
        (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
        (d/'probe.gdb').write_text(script(arch,bits,rows))
        try:
            subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True)
            with (d/'gdb.log').open('xb') as f:subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
            log=(d/'gdb.log').read_text();require('DONE %d'%len(rows) in log and 'exited normally' in log,'printer completion')
            require(sha(d/'seed.s')==sha(d/'plain.s'),'seed identity')
            got=[tuple(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
            rejects=[l for l in log.splitlines() if l.startswith('REJECT ')]
            for i,code,alt in got:
                require(code==rows[i]['code'] and alt==0,'strict output')
                require('ELIM %d %d'%(i,rows[i]['disp']) in log,'actual elimination')
                require((name,rows[i]['code'],rows[i]['vol'],rows[i]['a']) in excluded,'prior context')
                # Every original context has a nonzero elimination delta
                # at -3 and +3 as well as an unchanged -1 displacement.
                if True:
                    seq=(d/('seq-%03d.s'%i)).read_text();vv=list(vectors(rows[i]))
                    for j in range(0,len(vv),28):tasks.append((name,i,j//28,seq,vv[j:j+28],False))
                    if rows[i]['a']==1 and rows[i]['disp']==-1:tasks.append((name,i,0,seq,vv[:1],True))
            profiles.append(dict(profile=name,accepted=len(got),rejects=rejects,log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'),sequences={str(i):sha(d/('seq-%03d.s'%i)) for i,_,_ in got}))
            print('PRINTER',name,len(got),len(rejects),flush=True)
        except Exception as e:errors.append(dict(cell=name,error=str(e)))
    def execute(t):
        name,i,j,seq,group,negative=t;d=w/('%s-%03d-%03d-%s'%(name,i,j,'neg' if negative else 'guest'));d.mkdir()
        src=d/'oracle.s';src.write_text(harness(seq,group,negative))
        objs=[]
        for k,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%k);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%k),env);objs.append(obj)
        L['run']([a.prefix/'bin/dlink','--integer-abi='+name.split('-')[1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs],d/'link.log',env)
        addr,link=C['replay'](objs,{},d,(),False);require(max(addr.values())<DATA,'image extent')
        want=(1,1) if negative else (0,0);status='pass';err=None
        try:logs=guest(a.prefix/'bin',d,addr,env,want,False)
        except Exception as e:
            status='guest-fail';err=str(e)
            logs={k+'_log_sha256':sha(d/(k+'.log')) for k in ('aap','simh') if (d/(k+'.log')).exists()}
        trace=d/'watch.log'
        L['run']([exe,d/'batch-v196.txt'],trace,dict(env,WATCH202_S='%o'%DATA,WATCH202_P='%o'%(SP-5),WATCH202_M='%o'%MARK))
        requests=[]
        try:requests=inspect(trace,group,negative)
        
        except Exception as e:
            if status=='pass':status='request-fail';err=str(e)
        print('GUEST',d.name,status,err or '',flush=True)
        return dict(cell=d.name,profile=name,row=i,negative=negative,checks=len(group),status=status,expected=list(want),error=err,requests=requests,source_sha256=sha(src),objects=[sha(o) for o in objs],watch_sha256=sha(trace),**link,**logs)
    def collect(t):
        try:return execute(t),None
        except Exception as e:return None,dict(cell=str(t[:3]),negative=t[-1],error=str(e))
    with ThreadPoolExecutor(max_workers=4) as ex:done=list(ex.map(collect,tasks))
    results=[r for r,e in done if r];errors.extend(e for r,e in done if e)
    bind()
    report=dict(schema='gcc-pdp6-loadhi-stack-v512',parent_sha256=sha(prior),cc1_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,profiles=profiles,guests=results,context_map=[dict(profile=n,code=c,vol=v,ac=a,index=i) for (n,c,v,a),i in sorted(excluded.items())],errors=errors,planned_guests=len(tasks),completed_guests=len(results),observer_sha256=sha(exe),source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',len(results),'of',len(tasks),'cells;',len(errors),'errors;',sum(r['status']!='pass' for r in results),'failed cells')
    if errors or any(r['status']!='pass' for r in results):raise SystemExit(1)
if __name__=='__main__':main()
