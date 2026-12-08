#!/usr/bin/env python3
"""Exhaust scalar-QI extension counts in the repaired strict recognizer.

The paradoxical SI subreg of a QI memory slot defines only nine low
bits. Counts 27..35 depend on no other bits. Reject all selected
out-of-domain counts and non-scalar MEM; preserve one core load.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-narrow-address-v258.py'))
sha,load,require=V['sha'],V['load'],V['require']
C,O,L,guest=V['C'],V['O'],V['L'],V['guest']
WORD,HALF,DATA,LIB=V['WORD'],V['HALF'],V['DATA'],V['LIB']
CC='df569e06336ce8baf504757dc04ac2ba9224b5959f8ca0c2dd1dc1b611ca236c'


def cases():
    rows=[]
    for code in (7,9):
        for a,x,y in ((1,0,DATA),(4,14,1),(11,14,1),(14,14,1)):
            for n in range(27,36):
                for volatile in (0,1):
                    rows.append(dict(code=code,a=a,x=x,y=y,n=n,volatile=volatile,scalar=1,valid=True))
        for n in (-1,0,17,18,26,36,37):
            rows.append(dict(code=code,a=4,x=14,y=1,n=n,volatile=0,scalar=1,valid=False))
        for n in (27,30,35):
            rows.append(dict(code=code,a=4,x=14,y=1,n=n,volatile=0,scalar=0,valid=False))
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
for k,c in enumerate(%r):
    cmd('set $d=gen_rtx_REG(SImode,%%d)'%%c['a'])
    if c['x']:
        y=c['y'] if c['y']<131072 else c['y']-262144
        cmd('set $addr=plus_constant_wide(gen_rtx_REG(SImode,%%d),%%d)'%%(c['x'],y))
    else:cmd('set $addr=gen_rtx_CONST_INT(VOIDmode,%%d)'%%c['y'])
    cmd('set $m=gen_rtx_MEM(QImode,$addr)')
    cmd('set $m->frame_related=%%d'%%c['scalar'])
    cmd('set $m->volatil=%%d'%%c['volatile'])
    cmd('call set_mem_align($m,36)')
    scalar=int(v('(int)pdp10_scalar_mem_p($m)'))
    if scalar!=c['scalar']:raise RuntimeError('scalar classification '+str(c))
    cmd('set $sub=gen_rtx_SUBREG(SImode,$m,0)')
    cmd('set $value=gen_rtx_fmt_Ei(UNSPEC,SImode,gen_rtvec(2,$sub,gen_rtx_CONST_INT(VOIDmode,%%d)),%%d)'%%(c['n'],13 if c['code']==7 else 14))
    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$d,$value)')
    cmd('set $i=make_insn_raw($pattern)')
    got=int(v('(int)recog($pattern,$i,(int*)0)'))
    price=int(v('(int)pdp10_pdp6_scalar_extend_ticks_v57($value,%%d)'%%(13 if c['code']==7 else 14)))
    if not c['valid']:
        if got==c['code'] or price!=-1:raise RuntimeError('invalid guard '+str((k,c,got,price)))
        print('REJECT',k,got,price)
        continue
    if got!=c['code']:raise RuntimeError('recognition '+str((k,c,got)))
    cmd('call extract_insn($i)')
    ok=int(v('(int)constrain_operands(1)'));actual=int(v('which_alternative'))
    if not ok or actual!=0:raise RuntimeError('constraint '+str((k,c,ok,actual)))
    cmd('set $t=get_insn_template(%%d,$i)'%%got)
    cmd('call output_asm_insn($t,&recog_data.operand[0])')
    print('CASE',k,got,actual,int(v('(int)insn_default_length($i)')),price)
cmd('call (int)fclose($out)')
cmd('set asm_out_file=(FILE*)%%d'%%saved)
cmd('call (void*)memcpy(&recog_data,$backup,sizeof(recog_data))')
cmd('call (void)free($backup)')
cmd('set which_alternative=%%d'%%alt)
print('DONE',%d)
end
continue
'''%(arch,bits,rows,len(rows))


def expected_words(c):
    ins=V['V']['I']['V']['ins'];a=c['a'];n=c['n']
    w=[ins(0o200,a,c['y'],c['x'])]
    if c['code']==7:w.extend((ins(0o242,a,n),ins(0o240,a,-n)))
    else:w.append(ins(0o405,a,(1<<(36-n))-1))
    return w


def parse_print(d,rows):
    log=(d/'gdb.log').read_text()
    require('DONE %d\n'%len(rows) in log and 'exited normally' in log and sha(d/'seed.s')==sha(d/'plain.s'),'printer log')
    actual=[l.split() for l in log.splitlines() if l.startswith(('CASE ','REJECT '))]
    require(len(actual)==len(rows),'strict domain')
    lines=(d/'printer.s').read_text().splitlines();i=0;printed=[];encoded=[];prices={}
    for k,(c,r) in enumerate(zip(rows,actual)):
        require(int(r[1])==k,'case index')
        if not c['valid']:
            require(r[0]=='REJECT' and int(r[2])!=c['code'] and int(r[3])==-1,'negative guard')
            continue
        length=3 if c['code']==7 else 2
        require(r[0]=='CASE' and list(map(int,r[2:5]))==[c['code'],0,length],'strict positive')
        seq=lines[i:i+length];require(len(seq)==length,'sequence extent');i+=length
        printed.append((c,seq));encoded.extend(expected_words(c))
        price=int(r[5]);prices[k]=price
    require(i==len(lines),'printer tail')
    # Costs are accepted only for nonvolatile ordinary indexed MEM.
    # An absolute numeric address is outside the helper's priced
    # address domain. Sign-extension count changes price by 150*n.
    for k,c in enumerate(rows):
        if not c['valid']:continue
        if not c['x'] or c['volatile']:require(prices[k]==-1,'unpriced memory')
        else:
            base=next(j for j,z in enumerate(rows) if z==dict(c,n=27))
            require(prices[base]>0 and prices[k]==prices[base]+(150*(c['n']-27) if c['code']==7 else 0),'precision price')
    return printed,encoded,prices


def vectors(c,seq):
    a,x,y,n=c['a'],c['x'],c['y'],c['n'];width=36-n;mask=(1<<width)-1
    # Exhaust every possible retained value, with two distinct dirty
    # padding words. The 36-bit oracle sign-replicates bit width-1.
    for z in range(1<<width):
        for dirty in (0,WORD^mask):
            m=z|dirty
            before=[(0o123456701234+i*0o10203)&WORD for i in range(15)]
            if x:before[x]=(before[x]&~HALF)|((DATA-y)&HALF)
            after=list(before)
            want=(z-(1<<width) if c['code']==7 and z&(1<<(width-1)) else z)&WORD
            after[a]=want
            yield dict(ac=a,seq='\n'.join(seq),before=before,after=after,mem=[m,0o654321],want=[m,0o654321])


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir();p=load(V['PARENT'])
    require(sha(V['PARENT'])==V['ANCHOR'],'parent')
    cc=a.prefix/LIB;require(sha(cc)==CC,'compiler')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(n,None)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    rows=cases();profiles=[];tasks=[]
    for bits in (71,72):
        for arch in ('base','pdp6'):
            name='%s-%d'%(arch,bits);d=w/name;d.mkdir()
            (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
            (d/'probe.gdb').write_text(script(arch,bits,rows))
            subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True)
            with (d/'gdb.log').open('xb') as f:
                subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
            printed,words,prices=parse_print(d,rows)
            src=d/'wrapped.s';src.write_text('.text\n'+(d/'printer.s').read_text())
            obj=d/'probe.dobj';subprocess.run([a.prefix/'bin/das','-c','-o',obj,src],env=env,check=True)
            data=O['object_data'](O['words'](obj))
            require(list(data['text'])==words and not data['relocs'] and not data['data'] and not data['bss'],'encoding')
            profiles.append(dict(profile=name,positive=len(printed),negative=len(rows)-len(printed),prices=prices,
                                 object_sha256=sha(obj),printer_sha256=sha(d/'printer.s'),script_sha256=sha(d/'probe.gdb'),
                                 seed_sha256=sha(d/'seed.s'),log_sha256=sha(d/'gdb.log')))
            if arch=='pdp6':
                for code in (7,9):
                    for n in range(27,36):
                        # One direct and one destination/index alias
                        # placement per width, both retained-bit domains.
                        group=[f for c,seq in printed if c['code']==code and c['n']==n and c['volatile']==1
                               and (c['x']==0 or c['a']==14 and c['x']==14) for f in vectors(c,seq)]
                        for i in range(0,len(group),100):tasks.append((name,code,n,i//100,group[i:i+100],False))
                        tasks.append((name,code,n,0,group[:1],True))
            print('PASS printer/guard/price',name,len(printed),len(rows)-len(printed),flush=True)
    def execute(t):
        name,code,n,k,group,negative=t;d=w/('%s-%d-%d-%s-%03d'%(name,code,n,'neg' if negative else 'guest',k));d.mkdir()
        src=d/'oracle.s';src.write_text(V['V']['harness'](group,negative))
        objects=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%i);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%i),env);objects.append(obj)
        L['run']([a.prefix/'bin/dlink','--integer-abi='+name.split('-')[1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env)
        addr,link=C['replay'](objects,{},d,(),False);require(max(addr.values())<DATA,'image extent')
        want=(1,1) if negative else (0,0);logs=guest(a.prefix/'bin',d,addr,env,want,False)
        return dict(cell=d.name,profile=name,code=code,n=n,checks=len(group),negative=negative,expected=list(want),
                    source_sha256=sha(src),objects=[sha(o) for o in objects],**link,**logs)
    with ThreadPoolExecutor(max_workers=4) as ex:guests=list(ex.map(execute,tasks))
    require(sha(cc)==CC,'compiler drift')
    report=dict(schema='gcc-pdp6-scalar-width-guards-v258',parent_sha256=V['ANCHOR'],cc1_sha256=CC,
                script_sha256=sha(__file__),profiles=profiles,rows=rows,guests=guests,
                positive_controls=sum(r['positive'] for r in profiles),negative_controls=sum(r['negative'] for r in profiles),
                positive_checks=2*sum(g['checks'] for g in guests if not g['negative']),
                guest_runs=2*len(guests),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',report['positive_controls'],'valid',report['negative_controls'],'invalid',report['positive_checks'],'checks',report['guest_runs'],'runs')


if __name__=='__main__':main()
