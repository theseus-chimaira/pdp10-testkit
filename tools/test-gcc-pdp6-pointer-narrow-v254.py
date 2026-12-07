#!/usr/bin/env python3
"""Strict final RTL witnesses for scalar QI and raw local ADJBP."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
I=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-integer-sequences-v254.py'))
V=I['V'];sha,load,require=I['sha'],I['load'],I['require']
C,O,L,guest=I['C'],I['O'],I['L'],I['guest']
WORD,HALF,DATA=I['WORD'],I['HALF'],I['DATA']
LIB,PARENT,ANCHOR=I['LIB'],I['PARENT'],I['ANCHOR']


def pointer(size,pos,address,fields=0):
    return (pos<<30)|(size<<24)|(fields<<18)|address


def previous(w,n):
    p=w>>30;s=(w>>24)&63
    left=(36-p)//s;per=left+p//s;offset=(36-p)%s
    delta,slot=divmod(left-1+n,per)
    return ((36-(slot+1)*s-offset)<<30)|(w&0o007777000000)|((w+delta)&HALF)


def forward(w,n):
    for _ in range(n):
        pos=(w>>30)-((w>>24)&63)
        if pos<0:
            pos=36-((w>>24)&63);w+=1
        w=(w&((1<<30)-1))|(pos<<30)
    return w&WORD


def pointers():
    for s in (1,6,7,8,9,16,18,36):
        for p in sorted({0,1 if s<36 else 0,(36-s)//2,36-s}):
            for y in (0,0o24000,HALF):
                yield pointer(s,p,y,0o25 if y==0o24000 else 0)


def cases():
    r=[]
    for a,b,c in ((1,4,7),(4,7,11),(11,1,4)):
        for code in (7,9):
            for pos in (-1,-2):
                r.append((code,0,a,pos,0,27))
        r.extend(((362,0,a,a,0,0),(362,1,a,b,0,0),
                  (362,1,a,-1,0,0),(362,1,a,-2,0,0),
                  (364,0,a,b,c,0),(364,0,a,-1,c,0),
                  (364,0,a,-2,c,0)))
        for s in (1,6,7,9,16,18,36):
            for p in sorted({0,36-s}):
                r.append((364,1,a,-3,c,pointer(s,p,0o24000)))
    return r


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
cmd('set $out=(FILE*)fopen("printer.s","w")')
cmd('set asm_out_file=$out')
for k,(code,a,d,b,c,n) in enumerate(%r):
    cmd('set $d=gen_rtx_REG(SImode,%%d)'%%d)
    if b>=0:cmd('set $b=gen_rtx_REG(SImode,%%d)'%%b)
    elif b==-3:cmd('set $b=gen_rtx_CONST_INT(VOIDmode,%%d)'%%(n-(1<<36) if n&(1<<35) else n))
    else:
        if b==-1:cmd('set $addr=gen_rtx_CONST_INT(VOIDmode,%%d)'%%%d)
        else:cmd('set $addr=plus_constant_wide(gen_rtx_REG(SImode,14),1)')
        cmd('set $b=gen_rtx_MEM(%%smode,$addr)'%%('QI' if code in (7,9) else 'SI'))
        if code in (7,9):
            cmd('set $b->frame_related=1')
            cmd('call set_mem_align($b,36)')
            if not int(v('(int)pdp10_scalar_mem_p($b)')):raise RuntimeError('scalar guard')
    if code in (7,9):
        cmd('set $sub=gen_rtx_SUBREG(SImode,$b,0)')
        cmd('set $value=gen_rtx_fmt_Ei(UNSPEC,SImode,gen_rtvec(2,$sub,gen_rtx_CONST_INT(VOIDmode,%%d)),%%d)'%%(n,13 if code==7 else 14))
    else:
        if code==362:cmd('set $c=gen_rtx_CONST_INT(VOIDmode,-1)')
        else:cmd('set $c=gen_rtx_REG(SImode,%%d)'%%c)
        cmd('set $value=gen_rtx_fmt_Ei(UNSPEC,SImode,gen_rtvec(2,$b,$c),1)')
    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$d,$value)')
    cmd('set $i=make_insn_raw($pattern)')
    got=int(v('(int)recog($pattern,$i,(int*)0)'))
    if got!=code:raise RuntimeError('recognition '+str((k,code,got)))
    cmd('call extract_insn($i)')
    ok=int(v('(int)constrain_operands(1)'))
    actual=int(v('which_alternative'))
    if not ok or actual!=a:raise RuntimeError('constraints '+str((k,code,a,ok,actual)))
    cmd('set $t=get_insn_template(%%d,$i)'%%code)
    cmd('call output_asm_insn($t,&recog_data.operand[0])')
    print('CASE',k,code,a,int(v('(int)insn_default_length($i)')))
cmd('call (int)fclose($out)')
cmd('set asm_out_file=(FILE*)%%d'%%saved)
cmd('call (void*)memcpy(&recog_data,$backup,sizeof(recog_data))')
cmd('call (void)free($backup)')
cmd('set which_alternative=%%d'%%alt)
print('DONE',%d)
end
continue
'''%(arch,bits,rows,DATA,len(rows))


def vectors(r):
    code,alt,a,b,c,n=r
    if code in (7,9):
        vals=[(x|h,0) for x in (0,1,255,256,257,511)
              for h in (0,WORD&~511,0o525252525000)]
    elif code==362:vals=[(w,-1) for w in pointers()]
    elif b==-3:vals=[(n,k) for k in (-19,-5,-1,0,1,5,19)]
    else:vals=[(w,k) for w in pointers() for k in (-5,-1,0,1,5)]
    for x,k in vals:
        before=[(0o123456701234+i*0o10203)&WORD for i in range(15)]
        mem=[0o123456,0o654321]
        if b>=0:before[b]=x
        elif b!=-3:
            mem[0]=x
            if b==-2:before[14]=DATA-1
        if code==364:before[c]=k&WORD
        if code==7:result=I['signed'](x&511,9)&WORD
        elif code==9:result=x&511
        else:result=previous(x,k) if k<0 else forward(x,k)
        after=list(before);after[a]=result
        yield dict(ac=a,skip=[],row=r),before,mem,after


def check_encoding(r,data,off,length):
    code,alt,a,b,c,n=r;ins=V['ins']
    words=list(data['text'][off:off+length]);rel={z[3]:z for z in data['relocs']}
    def operand(op,d):
        return ins(op,d,b) if b>=0 else ins(op,d,DATA) if b==-1 else ins(op,d,1,14) if b==-2 else ins(op,d,0)
    if code in (7,9):
        expected=[operand(0o200,a)]
        expected+= [ins(0o242,a,27),ins(0o240,a,-27)] if code==7 else [ins(0o405,a,511)]
        require(words==expected,'narrow encoding '+str((r,words,expected)))
        return []
    # Verify all instruction opcodes, AC fields, stack references,
    # PC-relative branches and literal words independently.
    base=[];relatives={};literals={}
    if code==364 or alt==1:base.append(operand(0o200,a))
    if b==-3:
        literals[0]=n&WORD
    if code==364:
        j=len(base);base += [ins(0o261,15,0),ins(0o200,0,c),
            ins(0o327,0),ins(0o322,0)]
        relatives.update({j+2:j+2+0o30,j+3:j+3+0o31})
    j=len(base)
    base += [ins(0o261,15,0),ins(0o261,15,a),
        ins(0o135,0),ins(0o135,a),ins(0o270,a,0),ins(0o270,a,0),
        ins(0o307,a,36),ins(0o254,0),ins(0o274,a,0),
        ins(0o311,a,0),ins(0o254,0),ins(0o550,0,0,15),
        ins(0o275,0,1),ins(0o542,0,0,15),ins(0o254,0),
        ins(0o274,a,0),ins(0o137,a),ins(0o262,15,a)]
    literals.update({j+2:(24<<30)|(6<<24)|a,j+3:(30<<30)|(6<<24)|a,
                     j+16:(30<<30)|(6<<24)|(15<<18)})
    relatives.update({j+7:j+7+0o10,j+10:j+10-2,j+14:j+14+2})
    if code==364:
        t=len(base)
        base += [ins(0o355,0,0,15),ins(0o254,0),ins(0o262,15,0),
                 ins(0o254,0),ins(0o133,0,a),ins(0o367,0),ins(0o262,15,0)]
        relatives.update({t+1:t+1-0o22,t+3:t+3+3,t+5:t+5-1})
    else:base.append(ins(0o262,15,0))
    require(words==base,'pointer encoding '+str((r,[oct(z) for z in words],[oct(z) for z in base])))
    expected=[]
    for pos,target in relatives.items():
        rr=rel[off+pos]
        require(rr==(1,1,1,off+pos,0,off+target),'relative branch '+str((r,pos,rr,target)))
        expected.append(off+pos)
    for pos,value in literals.items():
        rr=rel[off+pos]
        require(rr[:3]==(1,1,1) and rr[4]==0 and data['text'][rr[5]]==value,'pointer literal '+str((r,pos,rr,oct(value))))
        expected.append(off+pos)
    return expected


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir();p=load(PARENT)
    require(sha(PARENT)==ANCHOR,'parent')
    cc=a.prefix/LIB;require(sha(cc)==p['cc1_sha256'],'compiler')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),
             TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(n,None)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    profiles=[];tasks=[]
    for bits in (71,72):
        for arch in ('base','pdp6'):
            rows=cases();name='%s-%d'%(arch,bits);d=w/name;d.mkdir()
            (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
            (d/'probe.gdb').write_text(script(arch,bits,rows))
            subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True)
            with (d/'gdb.log').open('xb') as f:
                subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=120)
            log=(d/'gdb.log').read_text();require('DONE %d\n'%len(rows) in log and 'exited normally' in log and sha(d/'seed.s')==sha(d/'plain.s'),'printer '+name)
            actual=[tuple(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
            lines=(d/'printer.s').read_text().splitlines();off=0;fixtures=[];rel=[]
            src=d/'wrapped.s';src.write_text('.text\n'+(d/'printer.s').read_text())
            obj=d/'probe.dobj';subprocess.run([a.prefix/'bin/das','-c','-o',obj,src],env=env,check=True)
            data=O['object_data'](O['words'](obj))
            for k,r in enumerate(rows):
                code,alt,ac,_,_,_=r
                length={7:3,9:2,362:19+alt,364:30}[code]
                require(actual[k]==(k,code,alt,length),'actual length')
                seq=lines[off:off+length]
                rel+=check_encoding(r,data,off,length);off+=length
                fixtures.extend((c,seq,b,m,q) for c,b,m,q in vectors(r))
            require(off==len(lines) and set(rel)=={r[3] for r in data['relocs']}
                    and not data['data'] and not data['bss'],'object extent')
            profiles.append(dict(profile=name,rows=rows,printer_cases=len(rows),checks=len(fixtures),object_sha256=sha(obj),printer_sha256=sha(d/'printer.s'),script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s')))
            if arch=='pdp6':
                for code,alt in sorted({(c['row'][0],c['row'][1]) for c,*_ in fixtures}):
                    group=[x for x in fixtures if tuple(x[0]['row'][:2])==(code,alt)]
                    for i in range(0,len(group),60):tasks.append((name,bits,code,alt,i//60,group[i:i+60],False))
                    tasks.append((name,bits,code,alt,0,group[:1],True))
            print('PASS printer',name,len(rows),flush=True)
    def execute(t):
        name,bits,code,alt,k,fixtures,negative=t;d=w/('%s-%d-%d-%s-%03d'%(name,code,alt,'neg' if negative else 'guest',k));d.mkdir()
        src=d/'oracle.s';src.write_text(I['harness'](fixtures,negative))
        objects=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%i);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%i),env);objects.append(obj)
        L['run']([a.prefix/'bin/dlink','--integer-abi='+str(bits),'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env)
        addr,link=C['replay'](objects,{},d,(),False);require(max(addr.values())<DATA,'image extent')
        want=(1,1) if negative else (0,0);logs=guest(a.prefix/'bin',d,addr,env,want,False)
        return dict(cell=d.name,profile=name,code=code,alt=alt,checks=len(fixtures),negative=negative,expected=list(want),source_sha256=sha(src),objects=[sha(o) for o in objects],**link,**logs)
    with ThreadPoolExecutor(max_workers=3) as ex:guests=list(ex.map(execute,tasks))
    require(sha(cc)==p['cc1_sha256'],'compiler drift')
    result=dict(schema='gcc-pdp6-pointer-narrow-v254',parent_sha256=sha(PARENT),cc1_sha256=sha(cc),script_sha256=sha(__file__),profiles=profiles,guests=guests,paths=sorted({(c[0],c[1]) for r in profiles for c in r['rows']}),positive_checks=2*sum(g['checks'] for g in guests if not g['negative']),new_guest_runs=2*len(guests),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS pointer/narrow paths',len(result['paths']),result['positive_checks'],'checks',result['new_guest_runs'],'guest runs')


if __name__=='__main__':main()
