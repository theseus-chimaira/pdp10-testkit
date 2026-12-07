#!/usr/bin/env python3
"""Prove the indexed-mask RTL reduction, then check actual printer and guest.

For all 36-bit A,X and all legal I/L constants, effective E is
(X+K) mod 2^18. All expressions are bitwise except that single modular
address addition. The independent Boolean truth-table check covers
each bit in each half, not only the selected machine sample values.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-STATIC-COVERAGE-FINAL-20261207-V254.json'
ANCHOR='d78c251257b2682f1376a9cd92b37df8489cdf0d7f53acafe3185633a1db8f47'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-integer-sequences-v254.py'))
MD=runpy.run_path(str(ROOT/'tools/inventory-gcc-pdp6-md-v122.py'))
sha,load,require=V['sha'],V['load'],V['require']
C,O,L,guest=V['C'],V['O'],V['L'],V['guest']
WORD,HALF,DATA=V['WORD'],V['HALF'],V['DATA']
LIB=V['LIB']
# Opcode, mask side, operation. RHS truth tables independent of the MD.
SPEC={
 256:(0o405,'right','and'),257:(0o405,'right','and'),
 258:(0o621,'left','andcm'),259:(0o621,'left','andcm'),
 263:(0o445,'right','andcm'),264:(0o445,'right','andcm'),
 271:(0o641,'left','xor'),277:(0o435,'right','or'),
 279:(0o661,'left','or'),283:(0o451,'right','nor'),
 284:(0o451,'right','nor'),289:(0o445+0o00,'right','eqv'),
 290:(0o445+0o00,'right','eqv'),
 297:(0o465,'right','orcm'),298:(0o465,'right','orcm'),
 304:(0o475,'right','nand'),305:(0o475,'right','nand')}
# PDP-6 Boolean instruction numbers use a four-bit truth-function field.
# 400 SETZ, 404 AND, 410 ANDCA, 414 SETM, 420 ANDCM, 424 SETA,
# 430 XOR, 434 IOR, 440 ANDCB, 444 EQV, 450 SETCA, 454 ORCA,
# 460 SETCM, 464 ORCM, 470 ORCB, 474 SETO.
SPEC.update({263:(0o421,'right','andcm'),264:(0o421,'right','andcm'),
             283:(0o441,'right','nor'),284:(0o441,'right','nor'),
             289:(0o445,'right','eqv'),290:(0o445,'right','eqv'),
             304:(0o471,'right','nand'),305:(0o471,'right','nand')})
CONST={'RIGHT_HALF':HALF,'LEFT_HALF':-(1<<18)}


def number(n):return CONST[n] if n in CONST else int(n)


def signed_word(n):
    n&=WORD
    return n-(1<<36) if n&(1<<35) else n


def expression(n):
    op,_,mode=n[0].partition(':')
    if op in ('match_operand','match_dup'):return '$o%d'%int(n[1])
    if op=='const_int':return 'gen_rtx_CONST_INT(VOIDmode,%dLL)'%number(n[1])
    args=','.join(expression(x) for x in n[1:])
    require(op in ('set','and','ior','xor','not','plus','mult','ashift'),'unsupported RTL '+op)
    return 'gen_rtx_fmt_%s(%s,%smode,%s)'%('e'*(len(n)-1),op.upper(),mode or 'VOID',args)


def evaluate(n,values):
    op=n[0].split(':')[0]
    if op in ('match_operand','match_dup'):return values[int(n[1])]
    if op=='const_int':return number(n[1])&WORD
    a=evaluate(n[1],values)
    if op=='not':return (~a)&WORD
    b=evaluate(n[2],values)
    return {'and':lambda:a&b,'ior':lambda:a|b,'xor':lambda:a^b,
            'plus':lambda:a+b,'mult':lambda:a*b,'ashift':lambda:a<<b}[op]()&WORD


def logical(op,a,e):
    return {'and':lambda:a&e,'andcm':lambda:a&~e,'or':lambda:a|e,
            'xor':lambda:a^e,'nor':lambda:~(a|e),'eqv':lambda:~(a^e),
            'orcm':lambda:a|~e,'nand':lambda:~(a&e)}[op]()&WORD


def roles(d):
    c=d['alternatives'][0]['constraints']
    index=next(int(n) for n,v in c.items() if v=='x')
    tied=next(int(n) for n,v in c.items() if v=='0')
    literal=next((int(n) for n,v in c.items() if v in ('I','L')),None)
    return index,tied,literal


def values_for(d,a,x,k):
    index,tied,literal=roles(d);v={0:a,index:x,tied:a}
    if literal is not None:v[literal]=k
    return v


def normalized_rhs(n,d):
    """Check the complete source tree against an algebraically reduced form.

    A and X denote old AC values. E denotes the low 18 bits of X+K.
    This rewrite is exact by modulo-2^36 arithmetic and the I/L
    constraints. No unrecognized arithmetic/tree shape is accepted.
    """
    ix,tied,lit=roles(d)
    def norm(t):
        op=t[0].split(':')[0]
        if op in ('match_operand','match_dup'):
            i=int(t[1]);return 'A' if i in (0,tied) else 'X' if i==ix else 'K' if i==lit else None
        if op=='const_int':return number(t[1])&WORD
        x=norm(t[1]);y=norm(t[2]) if len(t)==3 else None
        if op=='plus':
            if (x,y)==('X','K'):return 'X+K'
            if (x,y)==('X<<18','K') and d['alternatives'][0]['constraints'][str(lit)]=='L':return 'E<<18'
        if op=='mult' and (x,y)==('X',1<<18):return 'X<<18'
        if op=='ashift' and (x,y)==('X',18):return 'E<<18'
        if op=='and' and x in ('X','X+K') and y==HALF:return 'E'
        if op=='ior' and x in (('not','X'),('not','X+K')) and y==(WORD^HALF):return ('not','E')
        if op=='not':return ('not',x)
        require(op in ('and','ior','xor'),'unreduced node '+str((op,x,y)))
        return (op,x,y)
    return norm(n)


def prove(d,code,tree):
    norm=normalized_rhs(tree[2],d)
    _,side,op=SPEC[code]
    # The normalized expression has only A and E (one half masked).
    # Exhaust both input bits in each half; bitwise operations have no
    # cross-bit dependency. E is arbitrary, so this also proves carry
    # and wrap independently of the distribution of X or K.
    def bit(t,a,e,half):
        if t=='A':return a
        if t=='E':return e if half=='right' else 0
        if t=='E<<18':return e if half=='left' else 0
        require(isinstance(t,tuple),'unreduced expression '+str(t))
        x=bit(t[1],a,e,half)
        if t[0]=='not':return 1-x
        y=bit(t[2],a,e,half)
        return {'and':x&y,'ior':x|y,'xor':x^y}[t[0]]
    checks=[]
    for h in ('left','right'):
        for a in (0,1):
            for e in (0,1):
                want=logical(op,a,e if side==h else 0)&1
                got=bit(norm,a,e,h);require(got==want,'bit truth '+str((code,norm,h,a,e,got,want)))
                checks.append([h,a,e,got])
    return dict(normalized=norm,truth_table=checks)


def cases(defs):
    out=[]
    for code,d in defs.items():
        _,_,literal=roles(d)
        # Nonzero X hard register, including destination/index identity.
        for a,x in ((1,1),(1,4),(4,1),(11,11),(11,14)):
            for k in ((0,) if literal is None else (0,1,0o377777,HALF)):
                val=signed_word(k<<18) if literal is not None and d['alternatives'][0]['constraints'][str(literal)]=='L' else k
                out.append(dict(code=code,a=a,x=x,k=val,y=k,
                                rtl=expression(MD['parse'](d['source'])[0][2][0]),
                                operands=values_for(d,a,x,val),literal=literal))
    return out


def gdb_script(arch,bits,rows):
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
    for n,val in c['operands'].items():
        s='gen_rtx_CONST_INT(VOIDmode,%%dLL)'%%val if n==c['literal'] else 'gen_rtx_REG(SImode,%%d)'%%val
        cmd('set $o%%d=%%s'%%(n,s))
    cmd('set $pattern='+c['rtl'])
    cmd('set $i=make_insn_raw($pattern)')
    got=int(v('(int)recog($pattern,$i,(int*)0)'))
    if got!=c['code']:raise RuntimeError('recognition '+str((k,c['code'],got)))
    cmd('call extract_insn($i)')
    ok=int(v('(int)constrain_operands(1)'))
    actual=int(v('which_alternative'))
    if not ok or actual!=0:raise RuntimeError('constraints '+str((k,c['code'],ok,actual)))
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


def fixtures(c,d,seq):
    code=c['code'];a=c['a'];x=c['x'];k=c['k'];y=c['y']
    _,side,op=SPEC[code];tree=MD['parse'](d['source'])[0][2][0]
    vals=(0,1,HALF,HALF+1,1<<35,(1<<35)-1,WORD,0o525252525252,0o252525252525,0o123456701234)
    pairs=[(u,v) for u in vals for v in vals if a!=x or u==v]
    # Explicit modular addition carries in the E field.
    pairs.extend((u,u if a==x else ((v-y)&HALF)|(u&~HALF))
                 for u in (0,WORD) for v in (0,1,HALF))
    for av,xv in pairs:
        before=[(0o123456701234+i*0o10203)&WORD for i in range(15)]
        before[a]=av;before[x]=xv
        e=(xv+y)&HALF;mask=e<<18 if side=='left' else e
        want=logical(op,av,mask)
        actual=evaluate(tree[2],values_for(d,av,xv,k))
        require(actual==want,'RTL value '+str((code,av,xv,k,actual,want)))
        after=list(before);after[a]=want
        yield dict(ac=a,skip=[]),seq,before,[0o123456,0o654321],after


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir();p=load(PARENT)
    require(sha(PARENT)==ANCHOR,'parent')
    inv=M/'PDP6-GCC-MD-INVENTORY-20261207-V252.json'
    require(sha(inv)==p['manifest_sha256'][inv.name],'inventory')
    defs={g['code']:d for d in load(inv)['definitions'] for g in d.get('generated',[]) if g['code'] in SPEC}
    require(set(defs)==set(SPEC),'source domain')
    cc=a.prefix/LIB;require(sha(cc)==p['cc1_sha256'],'compiler')
    md=ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.md'
    require(sha(md)==p['source_sha256'][str(md.relative_to(ROOT.parent))],'MD source')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):env.pop(n,None)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    proofs=[]
    for code,d in sorted(defs.items()):
        tree=MD['parse'](d['source'])[0][2][0]
        proofs.append(dict(code=code,alternative=0,id=d['alternatives'][0]['id'],
                           definition_sha256=d['sha256'],**prove(d,code,tree)))
    rows=cases(defs);profiles=[];tasks=[]
    for bits in (71,72):
        for arch in ('base','pdp6'):
            name='%s-%d'%(arch,bits);d=w/name;d.mkdir()
            (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
            (d/'probe.gdb').write_text(gdb_script(arch,bits,rows))
            subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True)
            with (d/'gdb.log').open('xb') as f:
                subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
            log=(d/'gdb.log').read_text();require('DONE %d\n'%len(rows) in log and 'exited normally' in log and sha(d/'seed.s')==sha(d/'plain.s'),'printer '+name)
            actual=[tuple(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
            lines=(d/'printer.s').read_text().splitlines();require(len(lines)==len(rows),'one instruction per case')
            src=d/'wrapped.s';src.write_text('.text\n'+(d/'printer.s').read_text())
            obj=d/'probe.dobj';subprocess.run([a.prefix/'bin/das','-c','-o',obj,src],env=env,check=True)
            data=O['object_data'](O['words'](obj))
            expected=[V['V']['ins'](SPEC[c['code']][0],c['a'],c['y'],c['x']) for c in rows]
            require(list(data['text'])==expected and not data['relocs'] and not data['data'] and not data['bss'],'instruction encoding')
            require(actual==[(i,c['code'],0,1) for i,c in enumerate(rows)],'actual alternatives')
            profiles.append(dict(profile=name,printer_cases=len(rows),object_sha256=sha(obj),printer_sha256=sha(d/'printer.s'),script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s')))
            if arch=='pdp6':
                for code in sorted(defs):
                    group=[f for c,seq in zip(rows,lines) if c['code']==code for f in fixtures(c,defs[code],[seq])]
                    # Retain exact per-code coverage while limiting guest image size.
                    for i in range(0,len(group),100):tasks.append((name,bits,code,i//100,group[i:i+100],False))
                    tasks.append((name,bits,code,0,group[:1],True))
            print('PASS printer',name,len(rows),flush=True)
    def execute(t):
        name,bits,code,k,group,negative=t;d=w/('%s-%d-%s-%03d'%(name,code,'neg' if negative else 'guest',k));d.mkdir()
        src=d/'oracle.s';src.write_text(V['harness'](group,negative))
        objects=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%i);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%i),env);objects.append(obj)
        L['run']([a.prefix/'bin/dlink','--integer-abi='+str(bits),'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env)
        addr,link=C['replay'](objects,{},d,(),False);require(max(addr.values())<DATA,'image extent')
        want=(1,1) if negative else (0,0);logs=guest(a.prefix/'bin',d,addr,env,want,False)
        return dict(cell=d.name,profile=name,code=code,checks=len(group),negative=negative,expected=list(want),source_sha256=sha(src),objects=[sha(o) for o in objects],**link,**logs)
    with ThreadPoolExecutor(max_workers=4) as ex:guests=list(ex.map(execute,tasks))
    require(sha(cc)==p['cc1_sha256'],'compiler drift')
    report=dict(schema='gcc-pdp6-indexed-mask-semantics-v255',parent_sha256=ANCHOR,
                cc1_sha256=sha(cc),script_sha256=sha(__file__),md_sha256=sha(md),
                proofs=proofs,profiles=profiles,rows=rows,guests=guests,
                positive_checks=2*sum(g['checks'] for g in guests if not g['negative']),
                guest_runs=2*len(guests),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',len(proofs),'algebraic proofs',report['positive_checks'],'checks',report['guest_runs'],'runs')


if __name__=='__main__':main()
