#!/usr/bin/env python3
"""Inject exact narrow-field moves during expansion, then compile normally.

Ordinary C provides the input/output fixture.  GDB supplies raw RTL
at an otherwise empty call site; the target's real move expander,
combine, register allocation, reload, and final printer execute.
No hand-written substitute instructions are used.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-subreg-repair-v265.py'))
sha,load,require=T['sha'],T['load'],T['require']
C,O,L,guest=T['C'],T['O'],T['L'],T['guest']
WORD,LIB=T['WORD'],T['LIB']

def cases():
    rows=[]
    for inner,mode,offs,n in (('SI','QI',range(4),9),('SI','HI',(0,2),18),
                               ('DI','QI',range(8),9),('DI','HI',(0,2,4,6),18)):
        for off in offs:
            for op in ('read','write','constant','zero','sign'):
                rows.append(dict(inner=inner,mode=mode,off=off,n=n,op=op,source_off=off))
    for mode,n in (('QI',9),('HI',18)):
        for off in (0,4-n//9):
            rows.append(dict(inner='SI',mode=mode,off=off,n=n,op='extract',source_off=off))
    return rows

def vectors(c):
    n=c['n'];mask=(1<<n)-1;off=c['off'];word=off//4
    shift=36-n-9*(off%4)
    for x,y in ((0,WORD),(WORD,0),(0o123456701234,0o765432107654),
                (0o765432107654,0o123456701234),
                (0o525252525252,0o252525252525),(1<<35,0o777000123456)):
        mem=[x,y];want=list(mem)
        op=c['op'];z=(mem[word]>>shift)&mask
        if op=='sign' and z&(1<<(n-1)):z|=WORD^mask
        if op=='extract':z=(x&mask) if off==4-n//9 else 0
        if op in ('write','constant'):
            val=0o345 if op=='constant' else y&mask
            want[word]=(mem[word]&~(mask<<shift))|(val<<shift)
            z=0
        yield x,y,z,want

def source(rows):
    out=['/* Actual simplify_subreg results through ordinary expansion. */',
         '#define NI __attribute__((noinline))',
         'volatile unsigned field_words[2], value_word, output_word;',
         'unsigned int fail_id;',
         'void NI trigger(void) { __asm__ volatile ("" : : : "memory"); }']
    out+=['void NI probe_%d(void) { trigger(); }'%i for i in range(len(rows))]
    out+=['int main(void)','{']
    k=0
    for i,c in enumerate(rows):
        for x,y,z,w in vectors(c):
            k+=1
            out+=['    fail_id=%d; field_words[0]=0%oU; field_words[1]=0%oU; value_word=0%oU;'%(k,x,y,y),
                  '    output_word=%s; probe_%d();'%('0U' if c['op'] in ('write','constant') else '~0%oU'%z,i),
                  '    if (output_word!=0%oU || field_words[0]!=0%oU || field_words[1]!=0%oU || value_word!=0%oU) return 1;'%(z,w[0],w[1],y)]
    out+=['    fail_id=0; return 0;','}']
    return '\n'.join(out)+'\n',k

def script(rows,arch,bits,opt):
    return '''set pagination off
set confirm off
python
import gdb
rows=%r
seen=set()
def v(expr):return gdb.parse_and_eval(expr)
def cmd(expr):gdb.execute(expr,to_string=True)
def mem(name,var):
    cmd('set $sym=gen_rtx_fmt_s(SYMBOL_REF,SImode,(const char*)get_identifier("%%s")->identifier.id.str)'%%name)
    cmd('set %%s=gen_rtx_MEM(SImode,$sym)'%%var)
    cmd('set %%s->volatil=1'%%var)
def inject():
    name=v("current_function_decl->decl.name->identifier.id.str").string()
    if not name.startswith("probe_"):return
    i=int(name[6:])
    if i in seen:raise RuntimeError("duplicate injection")
    seen.add(i);c=rows[i];mode=c['mode'];op=c['op']
    if int(v('no_new_pseudos')):raise RuntimeError('late injection')
    # Disable the hook while emitting its own RTL.
    mem("field_words","$input");mem("value_word","$value");mem("output_word","$output")
    inner=c['inner']
    cmd('set $m=gen_rtx_MEM(%%smode,$input->fld[0].rtx)'%%inner)
    if op=='extract':
        cmd('set $m->volatil=1')
        cmd('set $ext=gen_rtx_fmt_eee(ZERO_EXTRACT,SImode,$m,gen_rtx_CONST_INT(VOIDmode,%%d),gen_rtx_CONST_INT(VOIDmode,%%d))'%%(c['n'],36-c['n']))
        cmd('set $field=gen_rtx_SUBREG(%%smode,$ext,%%d)'%%(mode,c['off']))
    else:
        cmd('set $field=simplify_subreg(%%smode,$m,%%smode,%%d)'%%(mode,inner,c['off']))
        if not int(v('$field')):raise RuntimeError('missing simplification')
    if op in ('read','extract'):
        cmd('set $q=gen_reg_rtx(%%smode)'%%mode)
        cmd('call emit_move_insn($q,$field)')
        cmd('set $result=convert_to_mode(SImode,$q,1)')
    elif op in ('zero','sign'):
        cmd('set $result=convert_to_mode(SImode,$field,%%d)'%%(op=='zero'))
    else:
        if op=='constant':
            cmd('set $s=gen_rtx_CONST_INT(VOIDmode,229)')
        else:
            cmd('set $w=gen_reg_rtx(SImode)')
            cmd('call emit_move_insn($w,$value)')
            cmd('set $s=gen_lowpart(%%smode,$w)'%%mode)
        cmd('call emit_move_insn($field,$s)')
        cmd('set $result=gen_rtx_CONST_INT(VOIDmode,0)')
    cmd('call emit_move_insn($output,$result)')
    print("INJECT",i,mode,op,c['off'],c['source_off'])
    return
end
break expand_call
commands
silent
python inject()
continue
end
run -quiet -march=%s -mlong-long-%dbit -%s -std=c99 -fno-builtin -fno-common -ffreestanding oracle.c -o oracle.s
python
print("DONE",len(seen))
end
'''%(rows,arch,bits,opt)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--cc1-sha256',required=True)
    ap.add_argument('--domain',choices=('moves','extends','extract'),required=True)
    ap.add_argument('--previous-work',type=Path,required=True)
    ap.add_argument('--previous-report',type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir()
    prior={r['cell']:r for r in load(a.previous_report)['results'] if r['status']=='pass'}
    require(sha(T['PARENT'])==T['ANCHOR'],'parent')
    p=load(T['T']['PARENT']);cc=a.prefix/LIB;lib=cc.parent;bin=a.prefix/'bin'
    require(sha(cc)==a.cc1_sha256,'compiler freeze')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(bin/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    rows=[r for r in cases() if r['op'] in {'moves':('read','write','constant'),'extends':('zero','sign'),'extract':('extract',)}[a.domain]];src,checks=source(rows)
    def task(job):
        arch,bits,opt=job;name='%s-%d-%s'%job;d=w/name;d.mkdir()
        (d/'oracle.c').write_text(src);(d/'probe.gdb').write_text(script(rows,arch,bits,opt))
        with (d/'gdb.log').open('xb') as f:
            subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
        log=(d/'gdb.log').read_text()
        require('DONE %d'%len(rows) in log and 'exited normally' in log and 'Python Exception' not in log,'injection completion')
        inject=[l.split()[1:] for l in log.splitlines() if l.startswith('INJECT ')]
        require(len(inject)==len(rows) and {int(r[0]) for r in inject}==set(range(len(rows))),'injection extent')
        objs=[d/'crt.dobj',d/'oracle.dobj']
        for f,s in zip(objs,(ROOT/'support/crt0-upstream-v1.s',d/'oracle.s')):
            L['run']([bin/'das','-F','-C','-O',f,s],f.with_suffix('.log'),env)
        raw='raw72/' if bits==72 else ''
        names=(raw+'freestanding/libp10c-v2.a',('pdp6/' if arch=='pdp6' else '')+raw+'libgcc.a')
        L['run']([bin/'dlink','--integer-abi='+str(bits),'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs,*[lib/n for n in names]],d/'link.log',env)
        addr,link=C['replay'](objs,{n:O['archive'](lib/n) for n in names},d,(),False)
        status='pass';err=None;reused=False
        prev=prior.get(name)
        try:
            if (prev and sha(d/'oracle.s')==prev['assembly_sha256']
                and [sha(f) for f in objs]==prev['objects']
                and all(prev[k]==v for k,v in link.items())):
                prevdir=a.previous_work/name
                oldlogs=guest(None,prevdir,addr,None,(0,0),True)
                require(all(prev[k]==v for k,v in oldlogs.items()),'retained guest')
                for k in ('aap','simh'):
                    (d/(k+'.log')).write_bytes((prevdir/(k+'.log')).read_bytes())
                logs=guest(None,d,addr,None,(0,0),True);reused=True
            else:
                logs=guest(bin,d,addr,env,(0,0),False)
        except Exception as e:
            status='guest-fail';err=str(e)
            logs={k+'_log_sha256':sha(d/(k+'.log')) for k in ('aap','simh') if (d/(k+'.log')).exists()}
        print(name,status,'retained' if reused else 'fresh',flush=True)
        return dict(cell=name,status=status,error=err,reused=reused,checks=checks,injections=inject,source_sha256=sha(d/'oracle.c'),assembly_sha256=sha(d/'oracle.s'),script_sha256=sha(d/'probe.gdb'),log_sha256=sha(d/'gdb.log'),objects=[sha(f) for f in objs],**link,**logs)
    def collect(job):
        try:return task(job),None
        except Exception as e:return None,dict(cell=str(job),error=str(e))
    jobs=[(arch,bits,opt) for arch in ('base','pdp6') for bits in (71,72) for opt in ('O0','O1','O2','Os')]
    with ThreadPoolExecutor(max_workers=4) as ex:done=list(ex.map(collect,jobs))
    results=[r for r,e in done if r];errors=[e for r,e in done if e]
    report=dict(domain=a.domain,schema='gcc-pdp6-mem-subreg-expand-rebind-v267',parent_sha256='ff2b2a39681e1237c492ce3f0fb105ef820895dda6f6feba4d7a5959130fe729',cc1_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,results=results,errors=errors,planned_cells=len(jobs),completed_cells=len(results),source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',len(results),'of',len(jobs),'cells;',len(errors),'errors;',sum(r['status']!='pass' for r in results),'failed cells')
    if errors or any(r['status']!='pass' for r in results):raise SystemExit(1)
if __name__=='__main__':main()
