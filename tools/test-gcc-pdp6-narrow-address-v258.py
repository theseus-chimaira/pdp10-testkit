#!/usr/bin/env python3
"""Check narrow low-part, halfword subreg, and local EA insertion RTL.

Only the defined low bits of a standalone HI/QI register SET are
semantic outputs; check the rest of the physical word against the
instruction's preservation/zeroing behavior as a separate oracle.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-SEMANTIC-LEDGER-FINAL-20261207-V257.json'
ANCHOR='7b695f7565d6d486e603319a66c9665fed79d5609190dff9d90d834d91910e41'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-boolean-halfword-v257.py'))
sha,load,require=V['sha'],V['load'],V['require']
C,O,L,guest=V['C'],V['O'],V['L'],V['guest']
WORD,HALF,DATA,LIB=V['WORD'],V['HALF'],V['DATA'],V['LIB']
SPEC={(6,0):0o542,(16,0):0o550,(214,0):0o405,(215,0):0o540,
      (368,0):0o540,(368,1):0o541,(369,0):0o504,(369,1):0o505,
      }
# Explicit source-mode/byte-offset contracts, not mnemonic inference.
# HI register contents are in the physical right half, QI low nine.
# SI is four nine-bit units, big endian.
SRC={
 6:'(set (subreg:HI (zero_extract:SI (match_operand:SI 0 "memory_operand" "+m") (const_int 18) (const_int 18)) 2) (match_operand:HI 1 "register_operand" "r"))',
 16:'(set (match_operand:HI 0 "register_operand" "=r") (subreg:HI (zero_extract:SI (match_operand:SI 1 "pdp10_maybe_volatile_memory_operand" "m") (const_int 18) (const_int 18)) 2))',
 214:'(set (match_operand:QI 0 "register_operand" "=r") (truncate:QI (match_operand:SI 1 "register_operand" "0")))',
 215:'(set (match_operand:HI 0 "register_operand" "=r") (truncate:HI (match_operand:SI 1 "register_operand" "r")))',
 368:'(set (zero_extract:SI (match_operand:SI 0 "register_operand" "+r,r") (const_int 18) (const_int 18)) (unspec:SI [(match_operand:SI 1 "address_operand" "r,p")] UNSPEC_ADDRESS))',
 369:'(set (zero_extract:SI (match_operand:SI 0 "register_operand" "+r,r") (const_int 18) (const_int 0)) (unspec:SI [(match_operand:SI 1 "address_operand" "r,p")] UNSPEC_ADDRESS))',
 425:'(set (match_operand:HI 0 "register_operand" "=r") (subreg:HI (match_operand:SI 1 "register_operand" "r") 0))',
 426:'(set (match_operand:HI 0 "register_operand" "=r") (subreg:HI (match_operand:SI 1 "register_operand" "r") 2))'}


def proof(d,code,alt):
    tree=V['MD']['parse'](d['source'])[0]
    require(tree[2]==[V['MD']['parse'](SRC[code])[0]],'exact narrow source '+str(code))
    require(tree[3]==('pdp10_scalar_mem_p (operands[0])' if code==6 else 'pdp10_scalar_mem_p (operands[1])' if code==16 else ''),'guard')
    # For EA use its already-reduced low18 value; indexed addition
    # modulo 2^18 is independent of the preserved half.
    # Each observable output bit maps to an old input bit or zero.
    a=['A%d'%i for i in range(36)];e=['E%d'%i for i in range(36)]
    lo=lambda x:x[:18]
    hi=lambda x:x[18:]
    dst,src=tree[2][0][1:]
    # Evaluate the parsed mode, field position, and subreg offsets
    # independently of the opcode oracle. A QI/HI hard register SET
    # defines only its low 9/18 bits, not an SI extension.
    widths={'QI':9,'HI':18,'SI':36}
    vals={0:e,1:a} if code==6 else {0:a,1:e}
    if code==214:vals[1]=a
    def width(t):return widths[t[0].split(':')[1]]
    def evaluate(t):
        kind=t[0].split(':')[0];n=width(t)
        if kind=='match_operand':return vals[int(t[1])][:n]
        if kind=='zero_extract':
            v=evaluate(t[1]);bits=int(t[2][1]);lo=len(v)-int(t[3][1])-bits
            return v[lo:lo+bits]+[0]*(n-bits)
        if kind=='subreg':
            v=evaluate(t[1]);lo=len(v)-n-9*int(t[2])
            require(lo>=0,'subreg offset')
            return v[lo:lo+n]
        if kind=='truncate':return evaluate(t[1])[:n]
        if kind=='unspec':
            require(t[2]=='UNSPEC_ADDRESS','address operator')
            return evaluate(t[1][0])[:18]+[0]*18
        raise ValueError('unknown node '+str(t))
    rhs=evaluate(src)
    if dst[0]=='subreg:HI':
        field=dst[1];old=evaluate(field[1]);n=int(field[2][1])
        lo=36-int(field[3][1])-n
        require(int(dst[2])*9==36-n,'lowpart field')
        rtl=old[:lo]+rhs[:n]+old[lo+n:]
    elif dst[0]=='zero_extract:SI':
        old=evaluate(dst[1]);n=int(dst[2][1]);lo=36-int(dst[3][1])-n
        rtl=old[:lo]+rhs[:n]+old[lo+n:]
    else:rtl=rhs[:width(dst)]
    op=SPEC[code,alt]
    if op==0o405:machine=a[:9]
    elif op==0o542:machine=a[:18]+e[18:]
    elif op==0o550:machine=e[:18]
    elif op==0o540 and code==215:machine=e[:18]
    elif op in (0o540,0o541):machine=e[:18]+a[18:]
    elif op in (0o504,0o505):machine=a[:18]+e[:18]
    else:raise ValueError('opcode')
    require(rtl==machine,'bit mapping '+str((code,alt,rtl,machine)))
    return dict(defined_bits=len(rtl),bit_sources=rtl)


def cases():
    rows=[]
    for (code,alt),op in sorted(SPEC.items()):
        if code in (6,16):
            shapes=[(a,'mem',x,y) for a,x,y in ((1,0,DATA),(4,7,1),(4,4,1),(11,11,HALF))]
        elif code==214:shapes=[(a,'reg',0,a) for a in (1,4,11)]
        elif code in (368,369) and alt==1:
            shapes=[(a,'imm',0,k) for a in (1,11) for k in (0,1,0o400000,HALF)]
            shapes.extend((a,'idx',x,y) for a,x,y in ((4,7,1),(4,4,1),(11,11,HALF)))
        else:shapes=[(a,'reg',0,b) for a,b in ((1,4),(4,4),(11,14))]
        for a,shape,x,y in shapes:
            for vol in ((0,1) if shape=='mem' else (0,)):
                rows.append(dict(code=code,alt=alt,op=op,a=a,shape=shape,x=x,y=y,volatile=vol))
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
    code=c['code'];a=c['a'];x=c['x'];y=c['y'];shape=c['shape']
    cmd('set $a=gen_rtx_REG(%%smode,%%d)'%%('QI' if code==214 else 'HI' if code in (6,16,215,425,426) else 'SI',a))
    if shape=='reg':cmd('set $e=gen_rtx_REG(SImode,%%d)'%%y)
    elif shape=='imm':cmd('set $e=gen_rtx_CONST_INT(VOIDmode,%%d)'%%y)
    else:
        if x:cmd('set $e=plus_constant_wide(gen_rtx_REG(SImode,%%d),%%d)'%%(x,y if y<131072 else y-262144))
        else:cmd('set $e=gen_rtx_CONST_INT(VOIDmode,%%d)'%%y)
        if shape=='mem':
            cmd('set $e=gen_rtx_MEM(SImode,$e)')
            cmd('set $e->frame_related=1')
            cmd('set $e->volatil=%%d'%%c['volatile'])
            cmd('call set_mem_align($e,36)')
            if not int(v('(int)pdp10_scalar_mem_p($e)')):raise RuntimeError('scalar guard')
    if code in (6,16,368,369):
        base='$a' if code in (368,369) else '$e'
        cmd('set $half=gen_rtx_fmt_eee(ZERO_EXTRACT,SImode,'+base+',gen_rtx_CONST_INT(VOIDmode,18),gen_rtx_CONST_INT(VOIDmode,%%d))'%%(0 if code==369 else 18))
    if code in (6,16):
        cmd('set $sub=gen_rtx_SUBREG(HImode,$half,2)')
        dst,src=('$sub','$a') if code==6 else ('$a','$sub')
    elif code in (214,215):
        cmd('set $sub=gen_rtx_fmt_e(TRUNCATE,%%smode,$e)'%%('QI' if code==214 else 'HI'))
        dst,src='$a','$sub'
    elif code in (368,369):
        cmd('set $sub=gen_rtx_fmt_Ei(UNSPEC,SImode,gen_rtvec(1,$e),2)')
        dst,src='$half','$sub'
    else:
        cmd('set $sub=gen_rtx_SUBREG(HImode,$e,%%d)'%%(0 if code==425 else 2))
        dst,src='$a','$sub'
    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,'+dst+','+src+')')
    cmd('set $i=make_insn_raw($pattern)')
    got=int(v('(int)recog($pattern,$i,(int*)0)'))
    if got!=code:raise RuntimeError('recognition '+str((k,c,got)))
    cmd('call extract_insn($i)')
    ok=int(v('(int)constrain_operands(1)'));actual=int(v('which_alternative'))
    if not ok or actual!=c['alt']:raise RuntimeError('constraint '+str((k,c,ok,actual)))
    cmd('set $t=get_insn_template(%%d,$i)'%%got)
    cmd('call output_asm_insn($t,&recog_data.operand[0])')
    print('CASE',k,got,actual,int(v('(int)insn_default_length($i)')))
cmd('call (int)fclose($out)')
cmd('set asm_out_file=(FILE*)%%d'%%saved)
cmd('call (void*)memcpy(&recog_data,$backup,sizeof(recog_data))')
cmd('call (void)free($backup)')
cmd('set which_alternative=%%d'%%alt)
print('DONE',%d)
end
continue
'''%(arch,bits,rows,len(rows))


def words(c):
    a=c['a'];y=c['y'];x=c['x']
    if c['code']==214:y=511
    return V['I']['V']['ins'](c['op'],a,y,x)


def vectors(c,seq):
    code,a,x,y,shape=(c[k] for k in ('code','a','x','y','shape'))
    vals=(0,1,255,256,511,0o400000,HALF,WORD,0o525252525252,0o123456701234)
    for av,ev in product(vals,repeat=2):
        before=[(0o123456701234+i*0o10203)&WORD for i in range(15)]
        before[a]=av
        if shape=='reg':before[y]=ev
        if shape=='mem' and x:before[x]=(before[x]&~HALF)|((DATA-y)&HALF)
        if shape=='idx':before[x]=ev
        av=before[a]
        if shape=='reg':ev=before[y]
        elif shape=='imm':ev=y
        elif shape=='idx':ev=(before[x]+y)&HALF
        mem=[ev if shape=='mem' else 0o123456,0o654321];outmem=list(mem);after=list(before)
        if code==6:outmem[0]=(ev&~HALF)|(av&HALF)
        elif code==16:after[a]=ev&HALF
        elif code==214:after[a]=av&511
        elif code in (215,368):after[a]=(av&~HALF)|(ev&HALF)
        elif code==369:after[a]=(av&HALF)|((ev&HALF)<<18)
        elif code==425:after[a]=ev>>18
        elif code==426:after[a]=ev&HALF
        yield dict(ac=a,seq=seq,before=before,after=after,mem=mem,want=outmem)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir();p=load(PARENT)
    require(sha(PARENT)==ANCHOR,'parent')
    inv=M/'PDP6-GCC-MD-INVENTORY-20261207-V252.json'
    require(sha(inv)==p['manifest_sha256'][inv.name],'inventory')
    defs={(g['code'],alt['index']):d for d in load(inv)['definitions'] for g in d.get('generated',[]) for alt in d.get('alternatives',[]) if (g['code'],alt['index']) in SPEC}
    require(set(defs)==set(SPEC),'source domain')
    cc=a.prefix/LIB;require(sha(cc)==p['cc1_sha256'],'compiler')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(n,None)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    proofs=[]
    for (code,alt),d in sorted(defs.items()):
        proofs.append(dict(code=code,alternative=alt,id=d['alternatives'][alt]['id'],
                           definition_sha256=d['sha256'],**proof(d,code,alt)))
    rows=cases();profiles=[];tasks=[]
    for bits in (71,72):
        for arch in ('base','pdp6'):
            name='%s-%d'%(arch,bits);d=w/name;d.mkdir()
            (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
            (d/'probe.gdb').write_text(script(arch,bits,rows))
            subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True)
            with (d/'gdb.log').open('xb') as f:
                subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
            log=(d/'gdb.log').read_text();require('DONE %d\n'%len(rows) in log and 'exited normally' in log and sha(d/'seed.s')==sha(d/'plain.s'),'printer '+name)
            actual=[tuple(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
            lines=(d/'printer.s').read_text().splitlines();require(len(lines)==len(rows),'printer extent')
            src=d/'wrapped.s';src.write_text('.text\n'+(d/'printer.s').read_text())
            obj=d/'probe.dobj';subprocess.run([a.prefix/'bin/das','-c','-o',obj,src],env=env,check=True)
            data=O['object_data'](O['words'](obj))
            expected=[words(c) for c in rows]
            require(list(data['text'])==expected and not data['relocs'] and not data['data'] and not data['bss'],'encoding')
            require(actual==[(i,c['code'],c['alt'],1) for i,c in enumerate(rows)],'actual alternatives')
            profiles.append(dict(profile=name,printer_cases=len(rows),object_sha256=sha(obj),printer_sha256=sha(d/'printer.s'),script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s'),log_sha256=sha(d/'gdb.log')))
            if arch=='pdp6':
                for code,alt in sorted(defs):
                    group=[f for c,seq in zip(rows,lines) if (c['code'],c['alt'])==(code,alt) and (c['shape']!='mem' or c['volatile']==1) for f in vectors(c,seq)]
                    for i in range(0,len(group),100):tasks.append((name,code,alt,i//100,group[i:i+100],False))
                    tasks.append((name,code,alt,0,group[:1],True))
            print('PASS printer',name,len(rows),flush=True)
    def execute(t):
        name,code,alt,k,group,negative=t;d=w/('%s-%d-%d-%s-%03d'%(name,code,alt,'neg' if negative else 'guest',k));d.mkdir()
        src=d/'oracle.s';src.write_text(V['harness'](group,negative))
        objects=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%i);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%i),env);objects.append(obj)
        L['run']([a.prefix/'bin/dlink','--integer-abi='+name.split('-')[1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env)
        addr,link=C['replay'](objects,{},d,(),False);require(max(addr.values())<DATA,'image extent')
        want=(1,1) if negative else (0,0);logs=guest(a.prefix/'bin',d,addr,env,want,False)
        return dict(cell=d.name,profile=name,code=code,alternative=alt,checks=len(group),negative=negative,expected=list(want),source_sha256=sha(src),objects=[sha(o) for o in objects],**link,**logs)
    with ThreadPoolExecutor(max_workers=4) as ex:guests=list(ex.map(execute,tasks))
    require(sha(cc)==p['cc1_sha256'],'compiler drift')
    report=dict(schema='gcc-pdp6-narrow-address-v258',parent_sha256=ANCHOR,
                cc1_sha256=sha(cc),script_sha256=sha(__file__),proofs=proofs,profiles=profiles,rows=rows,guests=guests,
                positive_checks=2*sum(g['checks'] for g in guests if not g['negative']),
                guest_runs=2*len(guests),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',len(proofs),'proofs',report['positive_checks'],'checks',report['guest_runs'],'runs')


if __name__=='__main__':main()
