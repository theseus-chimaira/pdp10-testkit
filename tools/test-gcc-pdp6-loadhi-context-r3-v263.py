#!/usr/bin/env python3
"""Actual loadhi/zloadhi printer and full register/access oracle.

Freeze the compiler for all cells. Collect failures before deciding
whether to repair. Local native byte pointers can have an index;
logical packed bit pointers use S=1, I=X=0.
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
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-boolean-memory-v256.py'))
sha,load,require=V['sha'],V['load'],V['require']
C,O,L,guest=V['C'],V['O'],V['L'],V['guest']
WORD,HALF,DATA,MARK,LIB=V['WORD'],V['HALF'],V['DATA'],V['MARK'],V['LIB']
SLOT=DATA+3
PARENT=ROOT/'manifests/PDP6-GCC-REBIND-FINAL-20261207-V261.json'
ANCHOR='a128524325bcd4b095853590a9c7b711cf634efb98832c52a3d557de60651986'
CC='0ac281535306d0266b1d940b1095ac8d77cfb280c84da66d990bb01466cf66c1'

def cases():
    rows=[]
    for code in (76,77):
        for vol in (0,1):
            # Register-held pointer: tied, disjoint, AC0 scratch and
            # destination cases. Index 14 is a separate register.
            for a,p in ((1,4),(4,4),(0,4),(4,0),(0,0),(11,14),(14,11)):
                rows.append(dict(code=code,vol=vol,a=a,p=p,shape='reg'))
            # A pointer in a core word indexed by the destination or
            # a different accumulator. AC0 is not a legal EA index.
            for a,p in ((1,14),(14,14),(0,14),(4,4),(4,14)):
                rows.append(dict(code=code,vol=vol,a=a,p=p,shape='slot'))
    return rows

def script(arch,bits,rows):
    return '''set pagination off
set confirm off
break output_asm_insn
run -quiet -march=%s -mlong-long-%dbit -O2 seed.c -o seed.s
disable 1
python
import gdb
def v(s):return gdb.parse_and_eval(s)
def cmd(s):gdb.execute(s,to_string=True)
saved=int(v('asm_out_file'));alt=int(v('which_alternative'))
cmd('set $backup=(void*)malloc(sizeof(recog_data))')
cmd('call (void*)memcpy($backup,&recog_data,sizeof(recog_data))')
for i,c in enumerate(%r):
    cmd('set $a=gen_rtx_REG(%%smode,%%d)'%%('HI' if c['code']==76 else 'SI',c['a']))
    cmd('set $addr=gen_rtx_REG(SImode,%%d)'%%c['p'])
    if c['shape']=='slot':
        cmd('set $addr=plus_constant_wide($addr,1)')
    cmd('set $m=gen_rtx_MEM(HImode,$addr)')
    cmd('set $m->volatil=%%d'%%c['vol'])
    if c['code']==77:cmd('set $m=gen_rtx_fmt_e(ZERO_EXTEND,SImode,$m)')
    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$a,$m)')
    cmd('set $i=make_insn_raw($pattern)')
    got=int(v('(int)recog($pattern,$i,(int*)0)'))
    if got!=c['code']:
        print('REJECT',i,got);continue
    cmd('call extract_insn($i)')
    ok=int(v('(int)constrain_operands(1)'))
    if not ok:
        print('REJECT',i,got);continue
    cmd('set $out=(FILE*)fopen("seq-%%03d.s","w")'%%i)
    cmd('set asm_out_file=$out')
    cmd('set $t=get_insn_template(%%d,$i)'%%got)
    cmd('call output_asm_insn($t,&recog_data.operand[0])')
    cmd('call (int)fclose($out)')
    cmd('set asm_out_file=(FILE*)%%d'%%saved)
    print('CASE',i,got,int(v('which_alternative')))
cmd('call (void)memcpy(&recog_data,$backup,sizeof(recog_data))')
cmd('call (void)free($backup)')
cmd('set which_alternative=%%d'%%alt)
print('DONE',%d)
end
continue
'''%(arch,bits,rows,len(rows))

def vectors(c):
    a,p=c['a'],c['p']
    for value in (0,WORD,0o525252525252,0o252525252525,0o123456701234):
        # Both native halves and crossing logical bit streams.
        for size,start in ((18,0),(18,18),(16,2),(16,20),(1,0),(1,20),(1,35)):
            # An indexed native byte pointer may use the old destination
            # or a separate AC. Never construct indexed logical pointers.
            indexes=[0]
            if size!=1:
                indexes += [i for i in sorted({a,7}) if i and i!=p]
            for x in indexes:
                before=[(0o123456701234+i*0o10203)&WORD for i in range(15)]
                if c['shape']=='slot':before[p]=SLOT-1
                y=DATA
                if x:y=(DATA-before[x])&HALF
                ptr=((36-start-size)<<30)|(size<<24)|(x<<18)|y
                if c['shape']=='reg':before[p]=ptr
                mem=[value,(~value)&WORD,0,ptr if c['shape']=='slot' else 0]
                length=16 if size==1 else size
                result=((mem[0]<<36)|mem[1])>>(72-start-length)&((1<<length)-1)
                after=list(before);after[a]=result
                want=[]
                if c['shape']=='slot':want.append([SLOT,1,0])
                if size!=1:
                    if c['shape']=='slot':want.append([SLOT,1,0])
                    want.append([DATA,1,0])
                else:
                    want.extend([[DATA+(start+k)//36,1,0] for k in range(16)])
                yield dict(before=before,after=after,mem=mem,want=want,size=size,start=start,index=x)

def harness(seq,rows,negative):
    lit=V['I']['V']['literal'];out=['.text','.globl main','main:']
    # Preserve emitted labels by renaming only their exact local
    # symbols, to permit repeated sequences in a single guest.
    labels=re.findall(r'^([%A-Za-z.$][\w.$]*):',seq,re.M)
    for n,r in enumerate(rows,1):
        s=seq
        for label in labels:
            s=re.sub(r'(?<![\w.$])'+re.escape(label)+r'(?![\w.$])','T%d%s'%(n,label.lstrip('%')),s)
        out+=[' move 0,17',' movem 0,saved_sp',' movei 0,%o'%n,' movem 0,fail_id']
        for j,z in enumerate(r['mem']):out+=[' move 0,'+lit(z),' movem 0,0%o'%(DATA+j)]
        out+=[' move %o,%s'%(j,lit(z)) for j,z in enumerate(r['before'])]
        out+=[' setom 0%o'%MARK,s,' setzm 0%o'%MARK]
        for j,z in enumerate(r['after']):
            if negative and n==1 and j==1:z^=1
            out+=[' came %o,%s'%(j,lit(z)),' jrst failed']
        out+=[' came 17,saved_sp',' jrst failed']
        for j,z in enumerate(r['mem']):
            if DATA+j==MARK:continue
            out+=[' move 0,0%o'%(DATA+j),' came 0,'+lit(z),' jrst failed']
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(out)+'\n'

def requests(path):
    events=[];active=None
    for line in path.read_text().splitlines():
        if not line.startswith('WATCH202 '):continue
        _,a,r,w=line.split();a=int(a,8);r=int(r);w=int(w)
        if a==MARK:
            require(w==1,'marker write')
            if active is None:active=[]
            else:events.append(active);active=None
        elif active is not None:active.append([a,r,w])
    require(active is None,'unclosed marker')
    return events

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir()
    require(sha(PARENT)==ANCHOR,'parent')
    p=load(PARENT);cc=a.prefix/LIB
    require(sha(cc)==CC,'frozen compiler')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    (w/'observer').mkdir();exe,model=V['OBS']['observer'](w/'observer')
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
                if arch=='pdp6' and rows[i]['vol']:
                    seq=(d/('seq-%03d.s'%i)).read_text()
                    vv=list(vectors(rows[i]))
                    for j in range(0,len(vv),24):tasks.append((name,i,j//24,seq,vv[j:j+24],False))
                    tasks.append((name,i,0,seq,vv[:1],True))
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
        want=(1,1) if negative else (0,0);status='pass';actual=list(want);err=None
        try:logs=guest(a.prefix/'bin',d,addr,env,want,False)
        except Exception as e:
            status='guest-fail';err=str(e)
            logs={k+'_log_sha256':sha(d/(k+'.log')) for k in ('aap','simh') if (d/(k+'.log')).exists()}
            if (d/'aap.log').exists():actual=[int(l.split()[-1],8) for l in (d/'aap.log').read_text().splitlines()[1:3] if l.startswith('P10RUN_WORD_V1')]
        trace=d/'watch.log'
        # Even a failed arithmetic result must not hide a request error.
        L['run']([exe,d/'batch-v196.txt'],trace,dict(env,WATCH202_S='%o'%DATA,WATCH202_P='%o'%(DATA+16),WATCH202_M='%o'%MARK))
        decode=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-loadhi-context-v263.py'))['decode']
        seen=decode(trace,group,negative);expected=[r['want'] for r in group]
        request_ok=seen==expected
        if not request_ok and status=='pass':status='request-fail'
        return dict(cell=d.name,profile=name,row=i,negative=negative,checks=len(group),status=status,expected=list(want),actual=actual,error=err,request_ok=request_ok,request_mismatches=[dict(case=k+1,expected=x,actual=y) for k,(x,y) in enumerate(zip(expected,seen)) if x!=y],intervals=len(seen),source_sha256=sha(src),objects=[sha(o) for o in objs],watch_sha256=sha(trace),**link,**logs)
    def collect(t):
        try:return execute(t),None
        except Exception as e:return None,dict(cell=str(t[:3]),negative=t[-1],error=str(e))
    with ThreadPoolExecutor(max_workers=4) as ex:done=list(ex.map(collect,tasks))
    results=[r for r,e in done if r];errors.extend(e for r,e in done if e)
    report=dict(schema='gcc-pdp6-loadhi-context-r3-v263',parent_sha256=ANCHOR,cc1_sha256=CC,script_sha256=sha(__file__),rows=rows,profiles=profiles,guests=results,errors=errors,planned_guests=len(tasks),completed_guests=len(results),observer=model,source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',len(results),'of',len(tasks),'cells;',len(errors),'errors;',sum(r['status']!='pass' for r in results),'failed cells')
    if errors or any(r['status']!='pass' for r in results):raise SystemExit(1)
if __name__=='__main__':main()
