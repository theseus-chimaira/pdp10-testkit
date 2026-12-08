#!/usr/bin/env python3
"""Check the repaired strict narrow field patterns, not replacement asm.

Run all independent profiles and guest groups on a frozen compiler.
Keep actual failures and rejected RTL distinct from harness failures.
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
WORD,LIB,DATA=T['WORD'],T['LIB'],T['DATA']
ANCHOR='ff2b2a39681e1237c492ce3f0fb105ef820895dda6f6feba4d7a5959130fe729'
PARENT=ROOT/'manifests/PDP6-GCC-SUBREG-SPILL-BOUNDED-20261207-V266.json'

def cases():
    rows=[]
    for mode,n in (('QI',9),('HI',18)):
        for off in (0,4-n//9):
            for a,p in ((1,14),(14,14)):
                rows.append(dict(inner='SI',mode=mode,off=off,op='read',a=a,b=p))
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
    mode=c['mode'];op=c['op'];a,b=c['a'],c['b']
    cmd('set $a=gen_rtx_REG(%%smode,%%d)'%%('SI' if op in ('zero','sign') else mode,a))
    cmd('set $b=gen_rtx_REG(SImode,%%d)'%%b)
    cmd('set $addr=plus_constant_wide($b,1)')
    cmd('set $mem=gen_rtx_MEM(%%smode,$addr)'%%c['inner'])
    cmd('set $mem->volatil=1')
    n=9 if mode=='QI' else 18
    cmd('set $ext=gen_rtx_fmt_eee(ZERO_EXTRACT,SImode,$mem,gen_rtx_CONST_INT(VOIDmode,%%d),gen_rtx_CONST_INT(VOIDmode,%%d))'%%(n,36-n))
    cmd('set $field=gen_rtx_SUBREG(%%smode,$ext,%%d)'%%(mode,c['off']))
    if op in ('write','strict'):
        cmd('set $dst=$field')
        if op=='strict':cmd('set $dst=gen_rtx_fmt_e(STRICT_LOW_PART,VOIDmode,$dst)')
        cmd('set $src=$a')
    else:
        cmd('set $dst=$a')
        cmd('set $src=$field')
        if op in ('zero','sign'):cmd('set $src=gen_rtx_fmt_e(%%s_EXTEND,SImode,$src)'%%op.upper())
    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$dst,$src)')
    cmd('set $i=make_insn_raw($pattern)')
    cmd('set $i->fld[1].rtx=(rtx)0')
    cmd('set $i->fld[2].rtx=(rtx)0')
    cmd('call (void)pdp10_fixup_subreg($i)')
    cmd('set $pattern=$i->fld[3].rtx')
    got=int(v('(int)recog($pattern,$i,(int*)0)'))
    if got<0:print('REJECT',i,got);continue
    cmd('call extract_insn($i)')
    ok=int(v('(int)constrain_operands(1)'))
    if not ok:print('REJECT',i,got);continue
    alternative=int(v('which_alternative'))
    cmd('set $out=(FILE*)fopen("seq-%%03d.s","w")'%%i)
    cmd('set asm_out_file=$out')
    cmd('call cleanup_subreg_operands($i)')
    cmd('call extract_insn($i)')
    cmd('call constrain_operands(1)')
    cmd('set $t=get_insn_template(%%d,$i)'%%got)
    cmd('call output_asm_insn($t,&recog_data.operand[0])')
    cmd('call (int)fclose($out)')
    cmd('set asm_out_file=(FILE*)%%d'%%saved)
    print('CASE',i,got,alternative)
cmd('call (void)memcpy(&recog_data,$backup,sizeof(recog_data))')
cmd('call (void)free($backup)')
cmd('set which_alternative=%%d'%%alt)
print('DONE',%d)
end
continue
'''%(arch,bits,rows,len(rows))

def vectors(c):
    a,p=c['a'],c['b'];n={'QI':9,'HI':18}[c['mode']]
    mask=(1<<n)-1;off=c['off'];op=c['op'];word=off//4
    shift=0
    for value in (0,WORD,0o123456701234,0o765432107654,1<<35,0o525252525252,0o252525252525):
        before=[(0o525252525252+j*0o10203)&WORD for j in range(15)]
        before[a]=value^0o111111111111;before[p]=DATA-1
        mem=[value,value^WORD];after=list(before);want=list(mem)
        field=(mem[word]>>shift)&mask if off==4-n//9 else 0
        if op in ('write','strict'):
            want[word]=(mem[word]&~(mask<<shift))|((before[a]&mask)<<shift)
        else:
            if op=='sign' and field&(1<<(n-1)):field|=WORD^mask
            after[a]=field
        yield dict(before=before,after=after,mem=mem,want=want)

def harness(group,negative=False):
    lit=T['V']['I']['V']['literal']
    out=['.text','.globl main','main:',' movem 17,saved_sp'];n=0
    for c,seq in group:
        for r in vectors(c):
            n+=1
            out+=[' movei 0,%o'%n,' movem 0,fail_id']
            for j,z in enumerate(r['mem']):out+=[' move 0,'+lit(z),' movem 0,0%o'%(DATA+j)]
            out+=[' move %o,%s'%(j,lit(v)) for j,v in enumerate(r['before'])]
            out+=[seq,' came 17,saved_sp',' jrst failed']
            for j,z in enumerate(r['after']):
                if negative and n==1 and j==1:z^=1
                if j==c['a']:out+=[' andi %o,0%o'%(j,(1<<({'QI':9,'HI':18}[c['mode']]))-1)]
                out+=[' came %o,%s'%(j,lit(z)),' jrst failed']
            for j,z in enumerate(r['want']):out+=[' move 0,0%o'%(DATA+j),' came 0,'+lit(z),' jrst failed']
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(out)+'\n',n

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--cc1-sha256',required=True)
    a=ap.parse_args();w=a.work;w.mkdir()
    require(sha(PARENT)==ANCHOR and sha(T['PARENT'])==T['ANCHOR'],'parent')
    p=load(T['PARENT']);cc=a.prefix/LIB
    require(sha(cc)==a.cc1_sha256,'compiler freeze')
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
            rejects=[l for l in log.splitlines() if l.startswith('REJECT ')]
            simp=[l.split()[1:] for l in log.splitlines() if l.startswith('SIMPLIFY ')]
            seqs={};group=[]
            for i,code,alt in got:
                f=d/('seq-%03d.s'%i);seq=f.read_text();seqs[str(i)]=sha(f)
                if arch=='pdp6':group.append((i,seq))
            for j in range(len(group)):tasks.append((name,j,group[j:j+1],False))
            if group:tasks.append((name,0,group[2:3],True))
            profiles.append(dict(profile=name,accepted=len(got),rejects=rejects,simplify=simp,recognized=got,log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'),sequences=seqs))
            print('PRINTER',name,len(got),len(rejects),flush=True)
        except Exception as e:errors.append(dict(cell=name,error=str(e)))
    def task(t):
        name,j,group,negative=t;d=w/('%s-%03d-%s'%(name,j,'neg' if negative else 'guest'));d.mkdir()
        src=d/'oracle.s';text,n=harness([(rows[i],s) for i,s in group],negative);src.write_text(text)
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
        return dict(cell=d.name,profile=name,rows=[i for i,s in group],negative=negative,checks=n,status=status,error=err,source_sha256=sha(src),objects=[sha(o) for o in objs],**link,**logs)
    def collect(t):
        try:return task(t),None
        except Exception as e:return None,dict(cell=str(t[:2]),negative=t[-1],error=str(e))
    with ThreadPoolExecutor(max_workers=4) as ex:done=list(ex.map(collect,tasks))
    results=[r for r,e in done if r];errors.extend(e for r,e in done if e)
    report=dict(schema='gcc-pdp6-extract-subreg-fixup-v267',parent_sha256=ANCHOR,cc1_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,profiles=profiles,guests=results,errors=errors,planned_guests=len(tasks),completed_guests=len(results),source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',len(results),'of',len(tasks),'cells;',len(errors),'errors;',sum(r['status']!='pass' for r in results),'failed cells')
    if errors or any(r['rejects'] for r in profiles) or any(r['status']!='pass' for r in results):raise SystemExit(1)
if __name__=='__main__':main()
