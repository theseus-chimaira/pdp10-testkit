#!/usr/bin/env python3
"""Source-bound Boolean and SI halfword word-equivalence.

Represent each bit of an RTL expression independently. Each resulting
bit depends on at most two old input bits for this domain. Exhaust
its truth table, including sign replication and preserved halves.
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
PARENT=M/'PDP6-GCC-SEMANTIC-LEDGER-FINAL-20261207-V256.json'
ANCHOR='6715d860cfe25e12d1789e8e0201f4f1eff315fa7bff7f7fb77cadc5d877bbb1'
B=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-boolean-memory-v256.py'))
V=B['V'];I=B['I'];MD=B['MD']
sha,load,require=B['sha'],B['load'],B['require']
C,O,L,guest=B['C'],B['O'],B['L'],B['guest']
WORD,HALF,DATA,LIB=B['WORD'],B['HALF'],B['DATA'],B['LIB']
# Independent architecture: opcode, destination, input type.
# R: AC, E: effective operand, S: both (AC0 suppresses AC write).
# For halfword instructions use source half, destination half and fill.
SPEC={
 (262,2):(0o411,'A','I'),(262,3):(0o441,'A','P'),
 (267,3):(0o445,'A','P'),(288,0):(0o444,'A','rm'),
 (296,0):(0o454,'A','rm'),(296,1):(0o464,'A','rm'),
 (296,2):(0o455,'A','I'),(296,3):(0o471,'A','P'),
 (303,0):(0o470,'A','rm'),
 (31,0):(0o513,'E','m'),
 (33,0):(0o553,'S','rm'),(34,0):(0o513,'S','rm'),
 (35,0):(0o517,'S','rm'),(36,0):(0o557,'S','rm'),
 (37,0):(0o563,'S','rm'),(38,0):(0o523,'S','rm'),
 (39,0):(0o524,'A','rm'),(40,0):(0o564,'A','rm'),
 (55,0):(0o504,'A','rm'),(55,1):(0o506,'E','m'),
 (58,0):(0o544,'A','rm'),(62,0):(0o520,'A','rm'),
 (62,1):(0o522,'E','m'),(63,1):(0o502,'E','m'),
 (64,1):(0o556,'E','m'),(65,1):(0o576,'E','m'),
 (429,0):(0o651,'A','rm'),
 (268,0):(0o431,'A','x'),(269,0):(0o431,'A','x'),
 (270,0):(0o641,'A','x')}
INDEX={268:(0o431,'right','xor'),269:(0o431,'right','xor'),270:(0o641,'left','xor')}
# Reuse the previously qualified exact modulo-index normalization.
V['prove'].__globals__['SPEC'].update(INDEX)


def constraint_roles(d,alt):
    con=d['alternatives'][alt]['constraints'];code=d['generated'][0]['code']
    op,dest,kind=SPEC[code,alt]
    if kind=='x':
        ix,tied,lit=V['roles'](d);roles={0:'A',ix:'X',tied:'A'}
        if lit is not None:roles[lit]='K'
        return roles
    if code==31:return {0:'E'}
    if dest=='S':return {0:'E',1:'A',2:'E'}
    slots={0:dest}
    for k,c in con.items():
        n=int(k);c=c.lstrip('=+&%')
        if n==0:continue
        if c in ('I','P'):slots[n]='K'
        elif c.isdigit():slots[n]=slots[int(c)]
        else:slots[n]='E' if dest=='A' else 'A'
    require(set(slots)=={int(n) for n in con},'role set')
    return slots


def expr(n):
    op,_,mode=n[0].partition(':')
    if op in ('match_operand','match_dup'):return '$o%d'%int(n[1])
    if op=='const_int':return 'gen_rtx_CONST_INT(VOIDmode,%dLL)'%V['number'](n[1])
    require(op in ('set','and','ior','xor','not','plus','mult','ashift','lshiftrt','ashiftrt','zero_extract'),'RTL node '+op)
    return 'gen_rtx_fmt_%s(%s,%smode,%s)'%('e'*(len(n)-1),op.upper(),mode or 'VOID',','.join(expr(x) for x in n[1:]))


def pattern(d):
    es=[expr(n) for n in MD['parse'](d['source'])[0][2]]
    return es[0] if len(es)==1 else 'gen_rtx_fmt_E(PARALLEL,VOIDmode,gen_rtvec(%d,%s))'%(len(es),','.join(es))


def constant(v):return [(v>>i)&1 for i in range(36)]


def binary(op,a,b):return [(op,x,y) for x,y in zip(a,b)]


def unary(a):return [('not',x) for x in a]


def rtl(n,vals):
    op=n[0].split(':')[0]
    if op in ('match_operand','match_dup'):return vals[int(n[1])]
    if op=='const_int':return constant(V['number'](n[1]))
    a=rtl(n[1],vals)
    if op=='not':return unary(a)
    if op in ('ashift','lshiftrt','ashiftrt'):
        k=V['number'](n[2][1]);require(0<=k<=36,'shift')
        if op=='ashift':return [0]*k+a[:36-k]
        return a[k:]+[a[-1] if op=='ashiftrt' else 0]*k
    require(op in ('and','ior','xor'),'nonbitwise '+op)
    return binary(op,a,rtl(n[2],vals))


def rtl_outputs(d,slots,vals):
    outputs={}
    for s in MD['parse'](d['source'])[0][2]:
        dst=s[1];r=rtl(s[2],vals)
        if dst[0]=='zero_extract:SI':
            n=int(dst[1][1]);width=V['number'](dst[2][1]);pos=V['number'](dst[3][1])
            lo=36-pos-width;old=vals[n]
            r=old[:lo]+r[:width]+old[lo+width:]
        else:n=int(dst[1])
        require(slots[n] not in outputs,'duplicate role')
        outputs[slots[n]]=r
    return outputs


def machine(op,dest,a,e):
    if 0o400<=op<=0o477:
        f=(op-0o400)//4
        if f==2:r=binary('and',unary(a),e)
        elif f==8:r=unary(binary('ior',a,e))
        elif f==9:r=unary(binary('xor',a,e))
        elif f==11:r=binary('ior',unary(a),e)
        elif f==13:r=binary('ior',a,unary(e))
        elif f==14:r=unary(binary('and',a,e))
        else:raise ValueError('boolean function')
    elif 0o500<=op<=0o577:
        k=op-0o500;right=bool(k&0o40);swap=bool(k&4);fill=(k>>3)&3
        src=a if dest=='E' and (op&3)==2 else e
        old=a if dest=='A' else e
        source_right=right^swap
        part=src[:18] if source_right else src[18:]
        other=(old[18:] if right else old[:18]) if fill==0 else [0]*18 if fill==1 else [1]*18 if fill==2 else [part[-1]]*18
        r=part+other if right else other+part
    elif op==0o651:r=binary('xor',a,e[18:]+e[:18])
    else:raise ValueError('opcode')
    return {'A':r,'E':r} if dest=='S' else {dest:r}


def variables(t):
    if isinstance(t,str):return {t}
    if isinstance(t,int):return set()
    return set().union(*(variables(x) for x in t[1:]))


def bit(t,vals):
    if isinstance(t,str):return vals[t]
    if isinstance(t,int):return t
    a=bit(t[1],vals)
    if t[0]=='not':return 1-a
    b=bit(t[2],vals)
    return {'and':a&b,'ior':a|b,'xor':a^b}[t[0]]


def prove(d,code,alt):
    op,dest,kind=SPEC[code,alt];slots=constraint_roles(d,alt)
    if kind=='x':
        proof=V['prove'](d,code,MD['parse'](d['source'])[0][2][0])
        return dict(roles=slots,checks=8,indexed=proof)
    a=['A%d'%i for i in range(36)];e=['E%d'%i for i in range(36)]
    if kind in ('I','P'):
        e=e[:18]+[0]*18
        k=e if kind=='I' else unary(e)
    else:k=None
    vals={n:{'A':a,'E':e,'K':k}[r] for n,r in slots.items()}
    got=rtl_outputs(d,slots,vals);want=machine(op,dest,a,e)
    require(set(got)==set(want),'target mismatch')
    checks=0
    for target in want:
        for i,(g,w) in enumerate(zip(got[target],want[target])):
            vs=sorted(variables(g)|variables(w));require(len(vs)<=2,'bit dependency')
            for v in product((0,1),repeat=len(vs)):
                t=dict(zip(vs,v))
                require(bit(g,t)==bit(w,t),'bit mismatch '+str((code,alt,target,i,g,w,t)))
                checks+=1
    return dict(roles=slots,checks=checks,targets=sorted(want))


def cases(defs):
    out=[]
    for (code,alt),d in sorted(defs.items()):
        op,dest,kind=SPEC[code,alt];roles=constraint_roles(d,alt)
        if kind in ('I','P'):
            shapes=[(a,'imm',0,k,0) for a in (1,11) for k in ((0,1,0o400000,HALF-1) if code==267 else (0,1,0o400000,HALF))]
        elif kind=='x':
            shapes=[(a,'idx',x,k,0) for a,x in ((1,1),(4,7),(11,14)) for k in ((0,1,HALF) if code==269 else (0,))]
        else:
            shapes=[]
            if kind=='rm':
                shapes.extend((a,'reg',0,e,0) for a,e in ((1,4),(4,4),(11,14)) if (code,alt)!=(296,1) or a!=e)
            shapes.extend((a,'mem',x,y,v) for a,x,y in ((1,0,DATA),(4,7,1),(4,4,1),(11,11,HALF))
                          for v in (0,1))
            if code==31:shapes=[(0,'mem',0,DATA,v) for v in (0,1)]+[(0,'mem',7,1,v) for v in (0,1)]
        for a,shape,x,y,vol in shapes:
            out.append(dict(code=code,alt=alt,op=op,dest=dest,kind=kind,a=a,shape=shape,x=x,y=y,volatile=vol,roles=roles,rtl=pattern(d)))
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
for k,c in enumerate(%r):
    cmd('set $a=gen_rtx_REG(SImode,%%d)'%%c['a'])
    if c['shape']=='reg':
        cmd('set $e=gen_rtx_REG(SImode,%%d)'%%c['y'])
    elif c['shape']=='mem':
        if c['x']:
            y=c['y'] if c['y']<131072 else c['y']-262144
            cmd('set $addr=plus_constant_wide(gen_rtx_REG(SImode,%%d),%%d)'%%(c['x'],y))
        else:cmd('set $addr=gen_rtx_CONST_INT(VOIDmode,%%d)'%%c['y'])
        cmd('set $e=gen_rtx_MEM(SImode,$addr)')
        cmd('set $e->volatil=%%d'%%c['volatile'])
    elif c['shape']=='imm':
        cmd('set $k=gen_rtx_CONST_INT(VOIDmode,%%dLL)'%%(~c['y'] if c['kind']=='P' else c['y']))
    elif c['shape']=='idx':
        cmd('set $x=gen_rtx_REG(SImode,%%d)'%%c['x'])
        cmd('set $k=gen_rtx_CONST_INT(VOIDmode,%%dLL)'%%c['y'])
    for n,r in c['roles'].items():cmd('set $o%%d=$%%s'%%(n,r.lower()))
    cmd('set $pattern='+c['rtl'])
    cmd('set $i=make_insn_raw($pattern)')
    got=int(v('(int)recog($pattern,$i,(int*)0)'))
    if got!=c['code']:raise RuntimeError('recognition '+str((k,c,got)))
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


def numeric(t):return sum(bit(x,{})<<i for i,x in enumerate(t))


def vectors(c,d,seq):
    a,x,y,shape=c['a'],c['x'],c['y'],c['shape'];op,dest,kind=c['op'],c['dest'],c['kind']
    vals=(0,WORD,1<<35,0o400000,0o525252525252,0o252525252525)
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
        after=list(before);mem=[0o123456,0o654321]
        if shape=='mem':mem[0]=ev
        outmem=list(mem)
        if kind=='x':
            mask=ev<<18 if c['code']==270 else ev
            result={'A':av^mask}
            operands=V['values_for'](d,av,before[x],y)
            require(V['evaluate'](MD['parse'](d['source'])[0][2][0][2],operands)==result['A'],'indexed value')
        else:
            k=ev if kind=='I' else ~ev if kind=='P' else None
            value={n:constant({'A':av,'E':ev,'K':k}[r]) for n,r in c['roles'].items()}
            result={r:numeric(v) for r,v in machine(op,dest,constant(av),constant(ev)).items()}
            got={r:numeric(v) for r,v in rtl_outputs(d,c['roles'],value).items()}
            require(got==result,'RTL numeric '+str((c,got,result)))
        if 'A' in result:after[a]=result['A']
        if 'E' in result:
            if shape=='mem':outmem[0]=result['E']
            else:after[y]=result['E']
        yield dict(ac=a,seq=seq,before=before,after=after,mem=mem,want=outmem)


def harness(rows,negative):
    out=['.text','.globl main','main:'];lit=I['V']['literal']
    for i,r in enumerate(rows,1):
        out+=[' move 0,17',' movem 0,saved_sp',' movei 0,%o'%i,' movem 0,fail_id']
        for j,v in enumerate(r['mem']):out+=[' move 0,'+lit(v),' movem 0,0%o'%(DATA+j)]
        out+=[' move %o,%s'%(j,lit(v)) for j,v in enumerate(r['before'])]
        out+=[r['seq']]
        for j,v in enumerate(r['after']):
            out+=[' came %o,%s'%(j,lit(v^(1 if negative and i==1 and j==r['ac'] else 0))),' jrst failed']
        out+=[' came 17,saved_sp',' jrst failed']
        for j,v in enumerate(r['want']):
            out+=[' move 0,0%o'%(DATA+j),' came 0,'+lit(v),' jrst failed']
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(out)+'\n'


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
                           definition_sha256=d['sha256'],**prove(d,code,alt)))
    print('PASS algebraic',len(proofs),sum(r['checks'] for r in proofs),flush=True)
    rows=cases(defs);profiles=[];tasks=[]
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
            expected=[I['V']['ins'](c['op'],c['a'],c['y'],c['x']) for c in rows]
            require(list(data['text'])==expected and not data['relocs'] and not data['data'] and not data['bss'],'encoding')
            require(actual==[(i,c['code'],c['alt'],1) for i,c in enumerate(rows)],'actual alternatives')
            profiles.append(dict(profile=name,printer_cases=len(rows),object_sha256=sha(obj),printer_sha256=sha(d/'printer.s'),script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s'),log_sha256=sha(d/'gdb.log')))
            if arch=='pdp6':
                for code,alt in sorted(defs):
                    group=[f for c,seq in zip(rows,lines) if (c['code'],c['alt'])==(code,alt) and (c['shape']!='mem' or c['volatile']==1) for f in vectors(c,defs[code,alt],seq)]
                    for i in range(0,len(group),100):tasks.append((name,code,alt,i//100,group[i:i+100],False))
                    tasks.append((name,code,alt,0,group[:1],True))
            print('PASS printer',name,len(rows),flush=True)
    def execute(t):
        name,code,alt,k,group,negative=t;d=w/('%s-%d-%d-%s-%03d'%(name,code,alt,'neg' if negative else 'guest',k));d.mkdir()
        src=d/'oracle.s';src.write_text(harness(group,negative))
        objects=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%i);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%i),env);objects.append(obj)
        L['run']([a.prefix/'bin/dlink','--integer-abi='+name.split('-')[1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env)
        addr,link=C['replay'](objects,{},d,(),False);require(max(addr.values())<DATA,'image extent')
        want=(1,1) if negative else (0,0);logs=guest(a.prefix/'bin',d,addr,env,want,False)
        return dict(cell=d.name,profile=name,code=code,alternative=alt,checks=len(group),negative=negative,expected=list(want),source_sha256=sha(src),objects=[sha(o) for o in objects],**link,**logs)
    with ThreadPoolExecutor(max_workers=4) as ex:guests=list(ex.map(execute,tasks))
    require(sha(cc)==p['cc1_sha256'],'compiler drift')
    report=dict(schema='gcc-pdp6-boolean-halfword-v257',parent_sha256=ANCHOR,
                cc1_sha256=sha(cc),script_sha256=sha(__file__),proofs=proofs,profiles=profiles,rows=rows,guests=guests,
                positive_checks=2*sum(g['checks'] for g in guests if not g['negative']),
                guest_runs=2*len(guests),source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',len(proofs),'proofs',report['positive_checks'],'checks',report['guest_runs'],'runs')


if __name__=='__main__':main()
