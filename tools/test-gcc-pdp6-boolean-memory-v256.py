#!/usr/bin/env python3
"""RTL word equivalence and actual core request checks for Boolean M/B.

Use simultaneous SET semantics: all inputs and effective addresses
refer to the old state. A volatile MEM flag is tested in recognition,
but a single RMW access contract does not authorize combining two
independent volatile source accesses.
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
PARENT=M/'PDP6-GCC-SEMANTIC-LEDGER-FINAL-20261207-V255.json'
ANCHOR='2ad85175556310c4b7ecbc6d5dd2bf7044db6c799db5e31ac110cb0c4c9bf1f9'
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-indexed-mask-semantics-v255.py'))
I=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-integer-sequences-v254.py'))
OBS=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-packed-transactions-v202.py'))
sha,load,require=V['sha'],V['load'],V['require']
C,O,L,guest=V['C'],V['O'],V['L'],V['guest']
WORD,HALF,DATA=V['WORD'],V['HALF'],V['DATA']
LIB=V['LIB'];MD=V['MD'];MARK=DATA+2
# Independent architectural Boolean function and destination.
# Boolean field: 1 AND, 2 ANDCA, 4 ANDCM, 6 XOR, 7 IOR,
# 8 ANDCB, 9 EQV, 10 SETCA, 11 ORCA, 12 SETCM, 13 ORCM, 14 ORCB.
SPEC={}
for f,codes in [(1,(260,261)),(2,(265,)),(4,(266,)),(6,(272,273)),
                (7,(280,281)),(8,(285,286,287)),(9,(291,292)),
                (10,(294,)),(12,(295,)),(11,(299,300)),
                (13,(301,302)),(14,(306,307))]:
    for c in codes:SPEC[c,0]=(f,3)
for c,a,f in [(262,5,4),(267,5,6),(282,1,8),(288,1,9),
              (296,4,11),(296,5,13),(303,1,14)]:
    SPEC[c,a]=(f,2)


def fn(f,a,e):
    return {1:a&e,2:(~a)&e,4:a&(~e),6:a^e,7:a|e,
            8:~(a|e),9:~(a^e),10:~a,11:(~a)|e,
            12:~e,13:a|(~e),14:~(a&e)}[f]&WORD


def roles(d,alt):
    con=d['alternatives'][alt]['constraints']
    mem=next(int(n) for n,v in con.items() if v.lstrip('=+&%')=='m')
    reg=next(int(n) for n,v in con.items() if v.lstrip('=+&%')=='r')
    slots={mem:'E',reg:'A'}
    for n,v in con.items():
        if v.lstrip('=+&%').isdigit():slots[int(n)]=slots[int(v.lstrip('=+&%'))]
    require(set(slots)=={int(n) for n in con},'operand role')
    return slots


def proof(d,alt,f,mode):
    slots=roles(d,alt);sets=MD['parse'](d['source'])[0][2]
    targets=[slots[int(n[1][1])] for n in sets]
    require(sorted(targets)==(['A','E'] if mode==3 else ['E']),'destination roles')
    table=[]
    for a in (0,1):
        for e in (0,1):
            values={n:a if s=='A' else e for n,s in slots.items()}
            expected=fn(f,a,e)&1
            actual=[V['evaluate'](n[2],values)&1 for n in sets]
            require(actual==[expected]*len(sets),'RTL truth mismatch '+str((d['id'],alt,a,e,actual,expected)))
            table.append([a,e,expected])
    return dict(roles=slots,targets=targets,truth_table=table)


def expression(d):
    sets=MD['parse'](d['source'])[0][2]
    e=[V['expression'](s) for s in sets]
    return e[0] if len(e)==1 else 'gen_rtx_fmt_E(PARALLEL,VOIDmode,gen_rtvec(%d,%s))'%(len(e),','.join(e))


def cases(defs):
    rows=[]
    for (code,alt),d in sorted(defs.items()):
        slots=roles(d,alt)
        for ac,x,y in ((1,0,DATA),(4,7,1),(4,4,1),(11,11,HALF),(11,14,0)):
            for volatile in (0,1):
                rows.append(dict(code=code,alt=alt,ac=ac,x=x,y=y,volatile=volatile,
                                 roles=slots,rtl=expression(d)))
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
    cmd('set $a=gen_rtx_REG(SImode,%%d)'%%c['ac'])
    if c['x']:
        y=c['y'] if c['y']<131072 else c['y']-262144
        cmd('set $addr=plus_constant_wide(gen_rtx_REG(SImode,%%d),%%d)'%%(c['x'],y))
    else:cmd('set $addr=gen_rtx_CONST_INT(VOIDmode,%%d)'%%c['y'])
    cmd('set $m=gen_rtx_MEM(SImode,$addr)')
    cmd('set $m->volatil=%%d'%%c['volatile'])
    for n,r in c['roles'].items():cmd('set $o%%d=$%%s'%%(n,'a' if r=='A' else 'm'))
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


def vectors(c,d,seq):
    a,x,y=c['ac'],c['x'],c['y'];f,mode=SPEC[c['code'],c['alt']]
    slots=c['roles'];sets=MD['parse'](d['source'])[0][2]
    vals=(0,WORD,1<<35,0o525252525252,0o252525252525)
    for av,ev in ((u,v) for u in vals for v in vals):
        before=[(0o123456701234+i*0o10203)&WORD for i in range(15)]
        before[a]=av
        if x:before[x]=(before[x]&~HALF)|((DATA-y)&HALF)
        av=before[a]
        result=fn(f,av,ev)
        values={n:av if r=='A' else ev for n,r in slots.items()}
        for s in sets:require(V['evaluate'](s[2],values)==result,'RTL value')
        after=list(before)
        if mode==3:after[a]=result
        yield dict(ac=a,seq=seq,before=before,after=after,mem=ev,want=result)


def harness(rows,negative):
    out=['.text','.globl main','main:'];lit=I['V']['literal']
    for i,r in enumerate(rows,1):
        out+=[' move 0,17',' movem 0,saved_sp',' movei 0,%o'%i,' movem 0,fail_id',
              ' move 0,'+lit(r['mem']),' movem 0,0%o'%DATA,
              ' move 0,[0123456701234]',' movem 0,0%o'%(DATA+1)]
        out+=[' move %o,%s'%(j,lit(v)) for j,v in enumerate(r['before'])]
        out+=[' setom 0%o'%MARK,r['seq'],' setzm 0%o'%MARK]
        out+=sum(([' came %o,%s'%(j,lit(v)),' jrst failed'] for j,v in enumerate(r['after'])),[])
        out+=[' came 17,saved_sp',' jrst failed',' move 0,0%o'%DATA,
              ' came 0,'+lit(r['want']^(1 if negative and i==1 else 0)),' jrst failed',
              ' move 0,0%o'%(DATA+1),' came 0,[0123456701234]',' jrst failed']
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(out)+'\n'


def inspect(path,count):
    events=[];active=None
    for line in path.read_text().splitlines():
        if not line.startswith('WATCH202 '):continue
        _,a,r,w=line.split();a=int(a,8);r=int(r);w=int(w)
        if a==MARK:
            require(w==1,'marker write')
            if active is None:active=[]
            else:events.append(active);active=None
        elif active is not None:active.append([a,r,w])
    require(active is None and len(events)==count,'marker extent')
    require(all(x==[[DATA,1,1]] for x in events),'RMW core request '+str(next((x for x in events if x!=[[DATA,1,1]]),None)))
    return events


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
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    proofs=[]
    for (code,alt),d in sorted(defs.items()):
        f,mode=SPEC[code,alt]
        proofs.append(dict(code=code,alternative=alt,id=d['alternatives'][alt]['id'],
                           definition_sha256=d['sha256'],**proof(d,alt,f,mode)))
    ob=w/'observer';ob.mkdir();exe,model=OBS['observer'](ob)
    original=load(M/'PDP6-GCC-PACKED-TRANSACTIONS-20261206-V202A.json')['observer']
    for k in ('input_sha256','generated_cpu_sha256','adapter_sha256','model_id'):
        require(model[k]==original[k],'observer identity '+k)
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
            expected=[I['V']['ins'](0o400+4*SPEC[c['code'],c['alt']][0]+SPEC[c['code'],c['alt']][1],c['ac'],c['y'],c['x']) for c in rows]
            require(list(data['text'])==expected and not data['relocs'] and not data['data'] and not data['bss'],'encoding')
            require(actual==[(i,c['code'],c['alt'],1) for i,c in enumerate(rows)],'actual alternatives')
            profiles.append(dict(profile=name,printer_cases=len(rows),object_sha256=sha(obj),printer_sha256=sha(d/'printer.s'),script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s'),log_sha256=sha(d/'gdb.log')))
            if arch=='pdp6':
                for code,alt in sorted(defs):
                    # Volatile and ordinary RTL print identical machine words.
                    group=[f for c,seq in zip(rows,lines) if (c['code'],c['alt'])==(code,alt) and c['volatile']==1 for f in vectors(c,defs[code,alt],seq)]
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
        trace=d/'watch.log'
        L['run']([exe,d/'batch-v196.txt'],trace,dict(env,WATCH202_S='%o'%DATA,WATCH202_P='%o'%(DATA+16),WATCH202_M='%o'%MARK))
        groups=inspect(trace,len(group))
        return dict(cell=d.name,profile=name,code=code,alternative=alt,checks=len(group),negative=negative,expected=list(want),source_sha256=sha(src),objects=[sha(o) for o in objects],watch_sha256=sha(trace),intervals=len(groups),**link,**logs)
    with ThreadPoolExecutor(max_workers=4) as ex:guests=list(ex.map(execute,tasks))
    require(sha(cc)==p['cc1_sha256'],'compiler drift')
    report=dict(schema='gcc-pdp6-boolean-memory-v256',parent_sha256=ANCHOR,
                cc1_sha256=sha(cc),script_sha256=sha(__file__),proofs=proofs,profiles=profiles,rows=rows,guests=guests,observer=model,
                positive_checks=2*sum(g['checks'] for g in guests if not g['negative']),
                guest_runs=2*len(guests),observer_runs=len(guests),marked_intervals=sum(g['intervals'] for g in guests),
                source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',len(proofs),'proofs',report['positive_checks'],'checks',report['guest_runs'],'runs',report['marked_intervals'],'intervals')


if __name__=='__main__':main()
