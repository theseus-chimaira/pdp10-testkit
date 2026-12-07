#!/usr/bin/env python3
"""Strict RTL and executable integer sequence witnesses for PDP-6.

The scratch register(s) are genuine allocated hard registers in the
CLOBBER; only explicitly clobbered registers are excluded from checks.
All other ACs and fixture memory are checked against integer formulas.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-REBIND-FINAL-20261207-V253.json'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-compare-sequence-v246.py'))
sha,load,require=V['sha'],V['load'],V['require']
C,O,L,guest=V['C'],V['O'],V['L'],V['guest']
WORD=V['WORD']; SIGN=1<<35; HALF=(1<<18)-1; DATA=V['DATA']
LIB=Path('lib/gcc-lib/pdp10-dec-none/3.2/cc1')
ANCHOR='0e3329cb2b50eeff48329b48816e735fff8a464453bad05f3f1eab262b6add0f'


def cases(bits):
    rows=[]
    def add(code,alt,a,b,c,k=0,s=0):
        rows.append((code,alt,a,b,c,k,s))
    for a,b,c,s in ((1,4,7,10),(4,7,1,11),(11,1,4,7)):
        if bits==71:
            add(173,0,a,b,c,0,s)
            add(177,0,a,b,c,0,s)
            add(173,0,a,b,b,0,s)
            add(177,0,a,b,b,0,s)
        add(179,0,a,a,c)
        add(179,0,a,a,a)
        add(187,0,a,b,c)
        add(187,0,a,b,-1)
        for k in (0o1000000,0o1000001,0o2000000,SIGN-1):
            add(187,2,a,b,-2,k)
        for code,alt in ((218,0),(218,2),(219,0),(219,1),(220,0),(220,1)):
            for src in ((a,b) if alt==1 else (b,)):
                for n in (0,1,8,17):
                    add(code,alt,a,src,c if alt==0 else -1 if alt==2 else -2,n)
        if bits==71:
            for code in (229,239):
                for k in (-3,1,17):
                    add(code,0,a,a,c,k)
        add(391,0,a,a,0)
        add(412,0,a,a,c,0,s)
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
cmd('set $out=(FILE*)fopen("printer.s","w")')
cmd('set asm_out_file=$out')
for k,(code,a,d,b,c,n,s) in enumerate(%r):
    dm='DI' if code in (173,177,187,229,239) else 'HI' if code in (218,219,220) else 'SI'
    bm='DI' if code in (177,229,239) else dm if code in (218,219,220) else 'SI'
    cm='DI' if code==177 else 'SI'
    cmd('set $d=gen_rtx_REG(%%smode,%%d)'%%(dm,d))
    cmd('set $b=gen_rtx_REG(%%smode,%%d)'%%(bm,b))
    if c>=0:cmd('set $c=gen_rtx_REG(%%smode,%%d)'%%(cm,c))
    elif c==-1:cmd('set $c=gen_rtx_MEM(SImode,gen_rtx_CONST_INT(VOIDmode,%%d))'%%%d)
    else:cmd('set $c=gen_rtx_CONST_INT(VOIDmode,%%d)'%%(-n if code in (219,220) else n))
    if code in (173,177):
        gen='gen_umulsidi3' if code==173 else 'gen_muldi3_71_no_dmul'
        cmd('set $pattern=%%s($d,$b,$c)'%%gen)
        sm='SI' if code==173 else 'DI'
        cmd('set $scratch=gen_rtx_REG(%%smode,%%d)'%%(sm,s))
        cmd('set $pattern->fld[0].rtvec->elem[1]->fld[0].rtx=$scratch')
    elif code==179:cmd('set $pattern=gen_TRNE_TLO($d,$b,$c)')
    elif code==187:cmd('set $pattern=gen_pdp10_udivmodsi4_positive($d,$b,$c)')
    elif code in (218,219,220):
        gen={218:'gen_ASH_left_hi',219:'gen_LSH_right_hi',220:'gen_ASH_right_hi'}[code]
        cmd('set $pattern=%%s($d,$b,$c)'%%gen)
    elif code in (229,239):
        cmd('set $count=gen_rtx_fmt_ee(PLUS,SImode,$c,gen_rtx_CONST_INT(VOIDmode,%%d))'%%n)
        if code==229:cmd('set $count=gen_rtx_fmt_e(NEG,SImode,$count)')
        cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$d,gen_rtx_fmt_ee(%%s,DImode,$b,$count))'%%('LSHIFTRT' if code==229 else 'ASHIFT'))
    elif code==391:
        cmd('set $pattern=gen_TLNE_TLZA_TLO($d,gen_rtx_CONST_INT(VOIDmode,1),gen_rtx_CONST_INT(VOIDmode,2),gen_rtx_CONST_INT(VOIDmode,4))')
    else:
        cmd('set $pattern=gen_ADJSP_noKL10up_reg($d,$c)')
        cmd('set $scratch=gen_rtx_REG(SImode,%%d)'%%s)
        cmd('set $pattern->fld[0].rtvec->elem[1]->fld[0].rtx=$scratch')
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


def encoding(row):
    code,alt,a,b,c,k,s=row;I=V['ins']
    M=lambda d,e:I(0o200,d,e)
    T=lambda op,d,e:I(op,d,e)
    Z=lambda d:T(0o621,d,0o400000)
    N=lambda d:T(0o603,d,0o400000)
    O1=lambda d:T(0o661,d,0o400000)
    def shift(op,d,n,x=0,ind=False):
        return I(op,d,n,x)|(int(ind)<<22)
    if code==173:
        return [M(a,b),Z(a),M(s,c),Z(s),T(0o224,a,s),N(b),
                T(0o270,a,s),N(c),T(0o270,a,b),N(a),O1(a+1)]
    if code==177:
        return [M(a,b+1),Z(a),M(s,c+1),Z(s),T(0o224,a,s),T(0o224,s,b),
                T(0o602,s,1),T(0o665,s+1,0o400000),Z(s+1),T(0o270,a,s+1),
                M(s,b+1),Z(s),T(0o224,s,c),T(0o602,s,1),T(0o665,s+1,0o400000),
                Z(s+1),T(0o270,a,s+1),M(s,b),T(0o404,s,c),
                T(0o602,s,1),T(0o641,a,0o400000),Z(a+1),N(a),O1(a+1)]
    if code==179:return [T(0o602,c,1),O1(a)]
    if code==187:
        return [M(a+1,b),M(a,b),shift(0o242,a,-35),Z(a+1),T(0o234,a,c if c>=0 else DATA if c==-1 else 0)]
    if code in (218,219,220):
        op=0o240 if code==220 else 0o242
        return [T(0o570 if code==220 else 0o550,a,b),
                shift(op,a,0,c) if alt==0 else shift(op,a,DATA,0,True) if alt==2 else shift(op,a,-k)]
    if code in (229,239):
        return [shift(0o242,a+1,1),shift(0o246,a,k,c),shift(0o242,a+1,-1),N(a),O1(a+1)]
    if code==391:return [T(0o603,a,1),T(0o625,a,2),T(0o661,a,4)]
    return [M(s,c),T(0o504,s,c),T(0o270,a,s)]


def signed(v,bits):
    return v-(1<<bits) if v&(1<<(bits-1)) else v


def vectors(row,bits):
    code,alt,a,b,c,k,s=row
    vals=(0,1,2,SIGN-1,SIGN,SIGN+1,WORD,0o525252525252,0o123456701234)
    pairs=(0,1,-1,SIGN-1,SIGN,SIGN+1,-SIGN,-SIGN-1,
           (1<<70)-1,-(1<<70),0o123456701234*SIGN+0o7654321)
    def pair(n):
        n&=(1<<71)-1;h=n>>35;l=(n&(SIGN-1))|(h&SIGN);return [h,l]
    if code==173:inputs=[(x,y) for x in vals for y in vals if b!=c or x==y]
    elif code==177:inputs=[(x,y) for x in pairs for y in pairs if b!=c or x==y]
    elif code==187:
        inputs=[(x,y) for x in vals for y in ((2,3,511,HALF,HALF+1,SIGN-1) if c!=-2 else (k,))]
    elif code in (229,239):
        inputs=[(x,y) for x in pairs for y in (0,1,17,35,36,70)]
    elif code==391:
        inputs=[((h<<18)|l,0) for h in (0,1,2,3,4,7,HALF) for l in (0,HALF)]
    elif code==412:inputs=[(0o777000001000,y) for y in (0,1,2,17,255)]
    else:inputs=[(x,y) for x in vals for y in ((0,1,WORD) if code==179 else (k,)) if code!=179 or a!=c or x==y]
    for x,y in inputs:
        before=[(0o123456701234+i*0o10203)&WORD for i in range(15)]
        mem=[0o123456,0o654321];skip=[]
        if code==173:
            before[b]=x;before[c]=y;result=pair(x*y);skip=[s]
        elif code==177:
            before[b:b+2]=pair(x);before[c:c+2]=pair(y);result=pair(x*y);skip=[s,s+1]
        elif code==179:
            before[a]=x;before[c]=y;result=[x|(SIGN if y&1 else 0)]
        elif code==187:
            before[b]=x
            if c>=0:before[c]=y
            elif c==-1:mem[0]=y
            result=list(divmod(x,y))
        elif code in (218,219,220):
            before[b]=x;count=y if code==218 else -y
            if c>=0:before[c]=count&WORD
            elif c==-1:mem[0]=count&HALF
            raw=x&HALF
            result=[((raw<<y) if code==218 else raw>>y if code==219 else signed(raw,18)>>y)&WORD]
        elif code in (229,239):
            before[a:a+2]=pair(x);before[c]=(((-y if code==229 else y)-k)&WORD)
            result=pair(((x&((1<<71)-1))>>y) if code==229 else x<<y)
        elif code==391:
            before[a]=x
            # TLNE skips on zero; TLZA always skips the TLO.
            result=[(x&~(2<<18)) if x&(1<<18) else (x|(4<<18))]
        else:
            before[a]=x;before[c]=y;result=[(x+y*((1<<18)+1))&WORD];skip=[s]
        after=list(before);after[a:a+len(result)]=result
        yield dict(ac=a,skip=skip),before,mem,after


def harness(cases,negative=False):
    out=['.text','.globl main','main:'];literal=V['literal']
    for count,(c,lines,before,mem,after) in enumerate(cases,1):
        out+=[' move 0,17',' movem 0,saved_sp',' movei 0,%o'%count,' movem 0,fail_id']
        for i,b in enumerate(mem):out+=[' move 0,'+literal(b),' movem 0,0%o'%(DATA+i)]
        for i,v in enumerate(before):out+=[' move %o,%s'%(i,literal(v))]
        out+=lines
        for i,v in enumerate(after):
            if i not in c['skip']:
                out+=[' came %o,%s'%(i,literal(v^(1 if negative and count==1 and i==c['ac'] else 0))),' jrst failed']
        out+=[' came 17,saved_sp',' jrst failed']
        for i,b in enumerate(mem):out+=[' move 0,0%o'%(DATA+i),' came 0,'+literal(b),' jrst failed']
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(out)+'\n'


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
            rows=cases(bits);name='%s-%d'%(arch,bits);d=w/name;d.mkdir()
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
            for k,c in enumerate(rows):
                code,alt,ac,_,operand,n,_=c
                words=encoding(c);length=len(words)
                require(actual[k]==(k,code,alt,length),'actual length '+str(c))
                seq=lines[off:off+length]
                if code==187 and alt==2:
                    # Literal pool relocation is independently checked below.
                    actual_word=data['text'][off+length-1]
                    require(actual_word==words[-1],'literal DIV opcode')
                require(list(data['text'][off:off+length])==words,
                        'word encoding '+str((c,[oct(x) for x in data['text'][off:off+length]],[oct(x) for x in words])))
                if code==187 and alt==2:rel.append((off+length-1,n))
                off+=length
                fixtures.extend((dict(c1,row=c),seq,b,m,q) for c1,b,m,q in vectors(c,bits))
            require(off==len(lines),'printer extent')
            # DAS puts literal words at the end of TEXT and records their
            # text-section relocation; independently verify every use.
            actual_rel={r[3]:r for r in data['relocs']}
            require(set(actual_rel)=={x for x,_ in rel},'literal relocation coverage')
            for pos,n in rel:
                r=actual_rel[pos];require(r[:3]==(1,1,1) and r[4]==0 and r[5]>=off and data['text'][r[5]]==n,'literal value')
            require(not data['data'] and not data['bss'],'object sections')
            profiles.append(dict(profile=name,rows=rows,printer_cases=len(rows),checks=len(fixtures),object_sha256=sha(obj),printer_sha256=sha(d/'printer.s'),script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s')))
            if arch=='pdp6':
                # Group by code so that a failure localizes to one root.
                for code in sorted({c['row'][0] for c,*_ in fixtures}):
                    group=[x for x in fixtures if x[0]['row'][0]==code]
                    for i in range(0,len(group),90):tasks.append((name,bits,code,i//90,group[i:i+90],False))
                    tasks.append((name,bits,code,0,group[:1],True))
            print('PASS printer',name,len(rows),flush=True)
    def execute(t):
        name,bits,code,k,fixtures,negative=t;d=w/('%s-%d-%s-%03d'%(name,code,'neg' if negative else 'guest',k));d.mkdir()
        src=d/'oracle.s';src.write_text(harness(fixtures,negative))
        objects=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%i);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%i),env);objects.append(obj)
        L['run']([a.prefix/'bin/dlink','--integer-abi='+str(bits),'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env)
        addr,link=C['replay'](objects,{},d,(),False);require(max(addr.values())<DATA,'image extent')
        want=(1,1) if negative else (0,0);logs=guest(a.prefix/'bin',d,addr,env,want,False)
        return dict(cell=d.name,profile=name,code=code,checks=len(fixtures),negative=negative,expected=list(want),source_sha256=sha(src),objects=[sha(o) for o in objects],**link,**logs)
    with ThreadPoolExecutor(max_workers=3) as ex:guests=list(ex.map(execute,tasks))
    require(sha(cc)==p['cc1_sha256'],'compiler drift')
    result=dict(schema='gcc-pdp6-integer-sequences-v254',parent_sha256=sha(PARENT),cc1_sha256=sha(cc),script_sha256=sha(__file__),profiles=profiles,guests=guests,paths=sorted({(c[0],c[1]) for r in profiles for c in r['rows']}),positive_checks=2*sum(g['checks'] for g in guests if not g['negative']),new_guest_runs=2*len(guests),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS integer paths',len(result['paths']),result['positive_checks'],'checks',result['new_guest_runs'],'guest runs')


if __name__=='__main__':main()
