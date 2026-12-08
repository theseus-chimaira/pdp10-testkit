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
    for inner,mid,offs in (('DI','HI',(0,2,4,6)),('DI','SI',(0,4))):
        for off in offs:
            for qoff in range(2 if mid=='HI' else 4):
                for op in ('read','sign','write'):
                    for pos,width in ((0,3),(4,5)):
                        rows.append(dict(inner=inner,mid=mid,mode='QI',off=off,
                                         qoff=qoff,n=9,op=op,pos=pos,width=width,
                                         source_off=off+qoff))
    return rows

def vectors(c):
    n=c['width'];mask=(1<<n)-1
    shift=(18 if c['inner']=='HI' else 36)-n-9*(c['source_off']%4)-c['pos']
    for x,y in ((0,WORD),(WORD,0),(0o123456701234,0o765432107654),
                (0o765432107654,0o123456701234),
                (0o525252525252,0o252525252525),
                (0o252525252525,0o525252525252),(1<<35,0o777000123456)):
        base=x if c['source_off']<4 else x^((1<<35)-1)
        z=(base>>shift)&mask
        if c['op']=='sign' and z&(1<<(n-1)):z|=WORD^mask
        if c['op']=='write':z=(base&~(mask<<shift))|((y&mask)<<shift)
        yield x,y,z

def source(rows):
    out=['/* Generated expansion fixture; all expected words are independent constants. */',
         '#define NI __attribute__((noinline))',
         'volatile unsigned input_word, dest_word, output_word, other_input, other_output;',
         'unsigned int fail_id;',
         'void NI trigger(void) { __asm__ volatile ("" : : : "memory"); }']
    out+=['void NI probe_%d(void) { trigger(); }'%i for i in range(len(rows))]
    out+=['int main(void)','{']
    k=0
    for i,c in enumerate(rows):
        for x,y,z in vectors(c):
            k+=1
            out+=['    fail_id=%d; input_word=0%oU; dest_word=0%oU;'%(k,x,y),
                  '    other_input=0%oU; other_output=~0U; output_word=~0%oU; probe_%d();'%(x^((1<<35)-1),z,i),
                  '    if (output_word!=0%oU || input_word!=0%oU || dest_word!=0%oU || other_input!=0%oU || other_output!=0%oU) return 1;'%(z,x,y,x^((1<<35)-1),x^((1<<35)-1) if c['source_off']<4 else x)]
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
    mem("input_word","$input");mem("dest_word","$dest");mem("output_word","$output")
    inner=c['inner']
    def init(var,memvar):
        cmd('set $word=gen_reg_rtx(SImode)')
        cmd('call emit_move_insn($word,%%s)'%%memvar)
        cmd('set %%s=gen_reg_rtx(%%smode)'%%(var,inner))
        if inner=='SI':
            cmd('call emit_move_insn(%%s,$word)'%%var)
        elif inner=='HI':
            cmd('call emit_move_insn(%%s,gen_lowpart(HImode,$word))'%%var)
        else:
            cmd('set $lo=gen_rtx_SUBREG(SImode,%%s,0)'%%var)
            cmd('call emit_move_insn($lo,$word)')
            mem("other_input","$other_input")
            cmd('set $word2=gen_reg_rtx(SImode)')
            cmd('call emit_move_insn($word2,$other_input)')
            cmd('set $lo=gen_rtx_SUBREG(SImode,%%s,4)'%%var)
            cmd('call emit_move_insn($lo,$word2)')
    init("$x","$input")
    if inner=='HI':cmd('set $mid=$x')
    else:cmd('set $mid=gen_rtx_SUBREG(%%smode,$x,%%d)'%%(c['mid'],c['off']))
    cmd('set $high=gen_rtx_SUBREG(QImode,$mid,%%d)'%%c['qoff'])
    if op=='write':
        cmd('set $val=gen_reg_rtx(SImode)')
        cmd('call emit_move_insn($val,$dest)')
        cmd('call store_bit_field($high,%%d,%%d,VOIDmode,$val,%%d)'%%(c['width'],c['pos'],c['n']//9))
        if inner=='SI':cmd('set $result=$x')
        elif inner=='HI':cmd('set $result=convert_to_mode(SImode,$x,1)')
        else:cmd('set $result=gen_rtx_SUBREG(SImode,$x,%%d)'%%((c['off']//4)*4))
    else:
        cmd('set $result=extract_bit_field($high,%%d,%%d,%%d,(rtx)0,SImode,SImode,%%d)'%%(c['width'],c['pos'],op=='read',c['n']//9))
    cmd('call emit_move_insn($output,$result)')
    mem("other_output","$other_output")
    cmd('set $other=gen_rtx_SUBREG(SImode,$x,%%d)'%%(4 if c['source_off']<4 else 0))
    cmd('call emit_move_insn($other_output,$other)')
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
    ap.add_argument('--domain',choices=('read','sign','write'),required=True)
    ap.add_argument('--family',choices=('hi','nested'),required=True)
    a=ap.parse_args();w=a.work;w.mkdir()
    require(sha(T['PARENT'])==T['ANCHOR'],'parent')
    p=load(T['T']['PARENT']);cc=a.prefix/LIB;lib=cc.parent;bin=a.prefix/'bin'
    require(sha(cc)==a.cc1_sha256,'compiler freeze')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(bin/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    rows=[r for r in cases() if r['op']==a.domain and (r['inner']=='HI')==(a.family=='hi')];src,checks=source(rows)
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
        status='pass';err=None
        try:logs=guest(bin,d,addr,env,(0,0),False)
        except Exception as e:
            status='guest-fail';err=str(e)
            logs={k+'_log_sha256':sha(d/(k+'.log')) for k in ('aap','simh') if (d/(k+'.log')).exists()}
        print(name,status,flush=True)
        return dict(cell=name,status=status,error=err,checks=checks,injections=inject,source_sha256=sha(d/'oracle.c'),assembly_sha256=sha(d/'oracle.s'),script_sha256=sha(d/'probe.gdb'),log_sha256=sha(d/'gdb.log'),objects=[sha(f) for f in objs],**link,**logs)
    def collect(job):
        try:return task(job),None
        except Exception as e:return None,dict(cell=str(job),error=str(e))
    jobs=[(arch,bits,opt) for arch in ('base','pdp6') for bits in (71,72) for opt in ('O0','O2')]
    with ThreadPoolExecutor(max_workers=4) as ex:done=list(ex.map(collect,jobs))
    results=[r for r,e in done if r];errors=[e for r,e in done if e]
    report=dict(family=a.family,domain=a.domain,schema='gcc-pdp6-expmed-nested-distinct-v270',parent_sha256='f83c2b369814e88a72ca5f40170ae7871436b9557c341a69d86e812e112ae206',cc1_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,results=results,errors=errors,planned_cells=len(jobs),completed_cells=len(results),source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',len(results),'of',len(jobs),'cells;',len(errors),'errors;',sum(r['status']!='pass' for r in results),'failed cells')
    if errors or any(r['status']!='pass' for r in results):raise SystemExit(1)
if __name__=='__main__':main()
