#!/usr/bin/env python3
"""Measure the synthetic high-part SUBREG recognition ambiguity.

These raw RTL probes are diagnostics, not a claim that C produces
the same RTL. Check defined low result bits and preserve other ACs.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
sha,load,require=T['sha'],T['load'],T['require']
C,O,L,guest=T['C'],T['O'],T['L'],T['guest']
WORD,LIB=T['WORD'],T['LIB']
def cases():
    return [dict(mode=m,off=o,a=a,b=b) for m,offs in (('HI',(0,2)),('QI',(0,1,2,3)))
            for o in offs for a,b in ((1,4),(4,4))]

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
cmd('call (void)memcpy($backup,&recog_data,sizeof(recog_data))')
for i,c in enumerate(%r):
    cmd('set $a=gen_rtx_REG(%%smode,%%d)'%%(c['mode'],c['a']))
    cmd('set $s=gen_rtx_REG(SImode,%%d)'%%c['b'])
    cmd('set $sub=gen_rtx_SUBREG(%%smode,$s,%%d)'%%(c['mode'],c['off']))
    cmd('set $simp=simplify_subreg(%%smode,$s,SImode,%%d)'%%(c['mode'],c['off']))
    if int(v('$simp')):print('SIMPLIFY',i,str(v('$simp->code')),int(v('$simp->fld[0].rtint')))
    cmd('set $p=gen_rtx_fmt_ee(SET,VOIDmode,$a,$sub)')
    cmd('set $i=make_insn_raw($p)')
    got=int(v('(int)recog($p,$i,(int*)0)'))
    if got<0:print('REJECT',i,got);continue
    cmd('call extract_insn($i)')
    ok=int(v('(int)constrain_operands(1)'))
    if not ok:print('REJECT',i,got);continue
    cmd('set $out=(FILE*)fopen("seq-%%03d.s","w")'%%i)
    cmd('set asm_out_file=$out')
    cmd('call cleanup_subreg_operands($i)')
    cmd('call extract_insn($i)')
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

def harness(c,seq,logical):
    a,b=c['a'],c['b'];n=18 if c['mode']=='HI' else 9
    mask=(1<<n)-1;word=0o123456701234
    shift=36-n-9*c['off'];expected=(word>>shift)&mask
    actual=word&mask
    before=[(0o525252525252+j*0o10203)&WORD for j in range(15)];before[b]=word
    lit=T['V']['I']['V']['literal']
    out=['.text','.globl main','main:',' movem 17,saved_sp',' movei 0,1',' movem 0,fail_id']
    out+=[' move %o,%s'%(j,lit(v)) for j,v in enumerate(before)]
    out+=[seq,' came 17,saved_sp',' jrst failed']
    for j,z in enumerate(before):
        if j==a:continue
        out+=[' came %o,%s'%(j,lit(z)),' jrst failed']
    out+=[' andi %o,0%o'%(a,mask),' came %o,%s'%(a,lit(expected if logical else actual)),' jrst failed']
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(out)+'\n',expected,actual

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir()
    require(sha(T['PARENT'])==T['ANCHOR'],'parent')
    p=load(T['PARENT']);cc=a.prefix/LIB
    require(sha(cc)==T['CC'],'compiler freeze')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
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
            simp=[l.split()[1:] for l in log.splitlines() if l.startswith('SIMPLIFY ')]
            require(len(got)==len(rows),'strict domain')
            sequences={}
            for i,code,alt in got:
                c=rows[i];f=d/('seq-%03d.s'%i);seq=f.read_text()
                require(code==(50 if c['mode']=='HI' else 41) and alt==0,'recognized code')
                require(seq.strip()=='move %o,%o'%(c['a'],c['b']),'actual MOVE')
                sequences[str(i)]=sha(f)
                if arch=='pdp6':
                    tasks.append((name,i,seq,True))
                    if c['off']!=(2 if c['mode']=='HI' else 3):tasks.append((name,i,seq,False))
            profiles.append(dict(profile=name,accepted=len(got),simplify=simp,log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'),sequences=sequences))
            print('PRINTER',name,len(got),flush=True)
        except Exception as e:errors.append(dict(cell=name,error=str(e)))
    def task(t):
        name,i,seq,logical=t;c=rows[i];d=w/('%s-%03d-%s'%(name,i,'rtl' if logical else 'physical'));d.mkdir()
        src=d/'oracle.s';text,expected,actual=harness(c,seq,logical);src.write_text(text)
        objs=[]
        for k,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%k);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%k),env);objs.append(obj)
        L['run']([a.prefix/'bin/dlink','--integer-abi='+name.split('-')[1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs],d/'link.log',env)
        addr,link=C['replay'](objs,{},d,(),False)
        want=(1,1) if logical and expected!=actual else (0,0)
        logs=guest(a.prefix/'bin',d,addr,env,want,False)
        return dict(cell=d.name,profile=name,row=i,logical=logical,logical_value=expected,physical_value=actual,expected=list(want),source_sha256=sha(src),objects=[sha(o) for o in objs],**link,**logs)
    def collect(t):
        try:return task(t),None
        except Exception as e:return None,dict(cell=str(t[:2]),logical=t[-1],error=str(e))
    with ThreadPoolExecutor(max_workers=2) as ex:done=list(ex.map(collect,tasks))
    results=[r for r,e in done if r];errors.extend(e for r,e in done if e)
    report=dict(schema='gcc-pdp6-subreg-strict-v264',parent_sha256=T['ANCHOR'],cc1_sha256=T['CC'],script_sha256=sha(__file__),rows=rows,profiles=profiles,guests=results,errors=errors,planned_guests=len(tasks),completed_guests=len(results),synthetic_wrong_result_cells=sum(r['expected']==[1,1] for r in results),source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',len(results),'of',len(tasks),'cells;',len(errors),'errors;',report['synthetic_wrong_result_cells'],'synthetic RTL mismatches')
    if errors:raise SystemExit(1)
if __name__=='__main__':main()
