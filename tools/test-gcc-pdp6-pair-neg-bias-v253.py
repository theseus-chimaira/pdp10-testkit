#!/usr/bin/env python3
"""Exercise actual pair negation, division bias and shift-by-36 patterns."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-XORDISI-REPAIR-FINAL-20261207-V252.json'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-compare-sequence-v246.py'))
sha,load,require=V['sha'],V['load'],V['require']
C,O,L,guest=V['C'],V['O'],V['L'],V['guest']
WORD=V['WORD']; SIGN=1<<35; DATA=V['DATA']
LIB=Path('lib/gcc-lib/pdp10-dec-none/3.2/cc1')


def cases(bits):
    out=[]
    for ac in (1,4,11):
        out.append((196 if bits==71 else 195,0,ac,ac,0,0))
        if bits==72:
            out.extend((195,1,ac,src,0,0) for src in (7,-1,-2))
            out.extend((217,0,ac,ac,0,k) for k in (1,3,511,262143))
            out.append((240,0,ac,ac,0,0))
    return out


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
for k,(code,a,ac,src,unused,bias) in enumerate(%r):
    cmd('set $d=gen_rtx_REG(DImode,%%d)'%%ac)
    if src>=0:cmd('set $s=gen_rtx_REG(DImode,%%d)'%%src)
    elif src==-1:cmd('set $s=gen_rtx_MEM(DImode,gen_rtx_CONST_INT(VOIDmode,%%d))'%%%d)
    else:
        cmd('set $addr=plus_constant_wide(gen_rtx_REG(SImode,14),1)')
        cmd('set $s=gen_rtx_MEM(DImode,$addr)')
    if code in (195,196):
        cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$d,gen_rtx_fmt_e(NEG,DImode,$s))')
    elif code==217:
        cmd('set $pattern=gen_divdi3_pow2_bias($d,$s,gen_rtx_CONST_INT(VOIDmode,%%d))'%%bias)
    else:cmd('set $pattern=gen_ashrdi3_36($d,$s)')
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


def encode(c):
    code,alt,a,src,_,bias=c;b=a+1
    I=V['ins']
    def operand(op,ac,offset=0):
        if src>=0:return I(op,ac,src+offset)
        return I(op,ac,DATA+offset) if src==-1 else I(op,ac,1+offset,14)
    if code==195:
        if alt==0:return [I(0o450,a),I(0o336,b,b),I(0o271,a,1),I(0o210,b,b)]
        return [operand(0o460,a),operand(0o210,b,1),I(0o336,b,b),I(0o271,a,1)]
    if code==196:
        return [I(0o621,b,0o400000),I(0o450,a),I(0o336,b,b),
                I(0o271,a,1),I(0o210,b,b),I(0o621,b,0o400000),
                I(0o603,a,0o400000),I(0o661,b,0o400000)]
    if code==240:return [I(0o200,b,a),I(0o240,a,(-35)&0o777777)]
    # PC-relative branch fields are relocated by DAS.
    return None


def vectors(c,bits):
    code,alt,a,src,_,bias=c
    radix=1<<(bits-36);mask=(1<<bits)-1
    vals=[0,1,-1,radix-1,radix,radix+1,-radix,-radix-1,
          -(1<<(bits-1)),(1<<(bits-1))-1,
          (0o123456701234*radix+0o7654321),
          -(0o123456701234*radix+0o7654321)]
    if code==217:
        vals += [-bias,-bias-1,-radix+bias,-radix-bias]
    def pair(n):
        n&=mask;h=(n//radix)&WORD;l=n%radix
        if bits==71:l|=h&SIGN
        return h,l
    for v in vals:
        before=[(0o123456701234+i*0o10203)&WORD for i in range(15)]
        mem=[0o123456,0o654321];h,l=pair(v)
        if src>=0:before[src:src+2]=[h,l]
        else:
            mem=[h,l]
            if src==-2:before[14]=DATA-1
        if code in (195,196):n=-v
        elif code==240:n=v>>36
        else:n=v+bias if v<0 else v
        after=list(before);after[a:a+2]=pair(n)
        yield before,mem,after


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir();p=load(PARENT)
    require(sha(PARENT)=='41c53558a5fe206967a60616c4f925878e9a3c6c61523656adfde468da8f172d','parent')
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
            log=(d/'gdb.log').read_text()
            require('DONE %d\n'%len(rows) in log and 'exited normally' in log and sha(d/'seed.s')==sha(d/'plain.s'),'printer '+name)
            actual=[tuple(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
            lines=(d/'printer.s').read_text().splitlines();off=0;fixtures=[];expected_relocs=[]
            src=d/'wrapped.s';src.write_text('.text\n'+(d/'printer.s').read_text())
            obj=d/'probe.dobj';subprocess.run([a.prefix/'bin/das','-c','-o',obj,src],env=env,check=True)
            data=O['object_data'](O['words'](obj))
            for k,c in enumerate(rows):
                code,alt,ac,_,_,bias=c;length={195:4,196:8,217:6,240:2}[code]
                require(actual[k]==(k,code,alt,length),'actual length')
                seq=lines[off:off+length];words=encode(c)
                if words is not None:require(list(data['text'][off:off+length])==words,'word encoding '+str((c,list(data['text'][off:off+length]),words)))
                else:
                    # Independent opcode and branch targets for the bias sequence.
                    I=V['ins']
                    words=[I(0o325,ac),I(0o255,15),
                           I(0o271,ac+1,bias),I(0o255,4),
                           I(0o254,0),I(0o271,ac,1)]
                    expected_relocs.extend((1,1,1,off+i,0,off+j)
                                           for i,j in ((0,6),(1,2),(3,5),(4,6)))
                    require(list(data['text'][off:off+length])==words,'bias encoding '+str((c,list(data['text'][off:off+length]),words)))
                off+=length
                fixtures.extend((dict(ac=ac),seq,b,m,q) for b,m,q in vectors(c,bits))
            require(off==len(lines)==len(data['text']) and not data['data'] and not data['bss'] and sorted(data['relocs'])==sorted(expected_relocs),'printer extent and relocations')
            profiles.append(dict(profile=name,rows=rows,printer_cases=len(rows),checks=len(fixtures),object_sha256=sha(obj),printer_sha256=sha(d/'printer.s'),script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s')))
            if arch=='pdp6':
                for i in range(0,len(fixtures),100):tasks.append((name,bits,i//100,fixtures[i:i+100],False))
                tasks.append((name,bits,0,fixtures[:1],True))
            print('PASS printer',name,len(rows),flush=True)
    def execute(t):
        name,bits,k,fixtures,negative=t;d=w/('%s-%s-%03d'%(name,'neg' if negative else 'guest',k));d.mkdir()
        src=d/'oracle.s';src.write_text(V['harness'](fixtures,negative))
        objects=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%i);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%i),env);objects.append(obj)
        L['run']([a.prefix/'bin/dlink','--integer-abi='+str(bits),'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env)
        addr,link=C['replay'](objects,{},d,(),False);require(max(addr.values())<DATA,'image extent')
        want=(1,1) if negative else (0,0);logs=guest(a.prefix/'bin',d,addr,env,want,False)
        return dict(cell=d.name,profile=name,checks=len(fixtures),negative=negative,expected=list(want),source_sha256=sha(src),objects=[sha(o) for o in objects],**link,**logs)
    with ThreadPoolExecutor(max_workers=2) as ex:guests=list(ex.map(execute,tasks))
    require(sha(cc)==p['cc1_sha256'],'compiler drift')
    result=dict(schema='gcc-pdp6-pair-neg-bias-v253',parent_sha256=sha(PARENT),cc1_sha256=sha(cc),script_sha256=sha(__file__),profiles=profiles,guests=guests,paths=[[195,0],[195,1],[196,0],[217,0],[240,0]],positive_checks=2*sum(g['checks'] for g in guests if not g['negative']),new_guest_runs=2*len(guests),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS five pair arithmetic paths',result['positive_checks'],'checks',result['new_guest_runs'],'guest runs')


if __name__=='__main__':main()
