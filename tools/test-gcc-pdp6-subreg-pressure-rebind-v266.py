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
    for mode,offs,n in (('HI',(0,),18),('QI',(0,1,2),9)):
        for off in offs:
            for op in ('read','zero','sign','write','constant','same','cross'):
                rows.append(dict(mode=mode,off=off,n=n,op=op,
                                 source_off=(off+1)%(36//n)*(n//9)))
    return rows

def vectors(c):
    n=c['n'];mask=(1<<n)-1;shift=36-n-9*c['off']
    src_shift=36-n-9*c['source_off']
    for x,y in ((0,WORD),(WORD,0),(0o123456701234,0o765432107654),
                (0o765432107654,0o123456701234),
                (0o525252525252,0o252525252525),
                (0o252525252525,0o525252525252),(1<<35,0o777000123456)):
        op=c['op'];z=(x>>shift)&mask
        if op=='sign' and z&(1<<(n-1)):z|=WORD^mask
        if op in ('write','constant','same','cross'):
            base=x if op=='same' else y
            field=(x>>src_shift)&mask if op in ('same','cross') else (0o345 if op=='constant' else x&mask)
            z=(base&~(mask<<shift))|(field<<shift)
        yield x,y,z

def source(rows):
    out=['/* Generated expansion fixture; all expected words are independent constants. */',
         '#define NI __attribute__((noinline))',
         'volatile unsigned input_word, dest_word, output_word, pressure_in[20], pressure_out[20];',
         'unsigned int fail_id;',
         'void NI trigger(void) { __asm__ volatile ("" : : : "memory"); }']
    out+=['void NI probe_%d(void) { trigger(); }'%i for i in range(len(rows))]
    out+=['int main(void)','{','    unsigned j;']
    out+=['    for (j=0; j<20; ++j) pressure_in[j]=0123456701234U+j*07123U;']
    k=0
    for i,c in enumerate(rows):
        for x,y,z in vectors(c):
            k+=1
            out+=['    fail_id=%d; input_word=0%oU; dest_word=0%oU;'%(k,x,y),
                  '    output_word=~0%oU; probe_%d();'%(z,i),
                  '    if (output_word!=0%oU || input_word!=0%oU || dest_word!=0%oU) return 1;'%(z,x,y),
                  '    for (j=0; j<20; ++j) if (pressure_out[j]!=pressure_in[j]) return 1;']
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
    # Distinct volatile inputs, each used only after the field result.
    # This exceeds the complete set of allocatable accumulators.
    live=[]
    for j in range(20):
        mem("pressure_in","$p")
        cmd('set $addr=plus_constant_wide($p->fld[0].rtx,%%d)'%%j)
        cmd('set $p=gen_rtx_MEM(SImode,$addr)')
        cmd('set $p->volatil=1')
        cmd('set $r=gen_reg_rtx(SImode)')
        cmd('call emit_move_insn($r,$p)')
        cmd('set $live%%d=$r'%%j);live.append(j)

    cmd('set $x=gen_reg_rtx(SImode)')
    cmd('call emit_move_insn($x,$input)')
    cmd('set $high=gen_rtx_SUBREG(%%smode,$x,%%d)'%%(mode,c['off']))
    if op=='read':
        cmd('set $q=gen_reg_rtx(%%smode)'%%mode)
        cmd('call emit_move_insn($q,$high)')
        cmd('set $result=convert_to_mode(SImode,$q,1)')
    elif op in ('zero','sign'):
        cmd('set $result=convert_to_mode(SImode,$high,%%d)'%%(op=='zero'))
    else:
        if op=='same':cmd('set $y=$x')
        else:
            cmd('set $y=gen_reg_rtx(SImode)')
            cmd('call emit_move_insn($y,$dest)')
        cmd('set $d=gen_rtx_SUBREG(%%smode,$y,%%d)'%%(mode,c['off']))
        if op in ('same','cross'):
            cmd('set $s=gen_rtx_SUBREG(%%smode,$x,%%d)'%%(mode,c['source_off']))
        elif op=='constant':
            cmd('set $s=gen_rtx_CONST_INT(VOIDmode,229)')
        else:
            cmd('set $s=gen_lowpart(%%smode,$x)'%%mode)
        cmd('call emit_move_insn($d,$s)')
        cmd('set $result=$y')
    cmd('call emit_move_insn($output,$result)')
    for j,r in enumerate(live):
        mem("pressure_out","$p")
        cmd('set $addr=plus_constant_wide($p->fld[0].rtx,%%d)'%%j)
        cmd('set $p=gen_rtx_MEM(SImode,$addr)')
        cmd('set $p->volatil=1')
        cmd('call emit_move_insn($p,$live%%d)'%%r)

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
    ap.add_argument('--previous-work',type=Path,required=True)
    ap.add_argument('--previous-report',type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir()
    prior={r['cell']:r for r in load(a.previous_report)['results'] if r['status']=='pass'}
    require(sha(T['PARENT'])==T['ANCHOR'],'parent')
    require(sha(ROOT/'manifests/PDP6-GCC-SUBREG-REPAIR-BOUNDED-20261207-V265.json')=='f91379c52d65386c3d48b044afdbc7a92f7118e18af70d6fdb7240983c673c15','v265 parent')
    p=load(T['T']['PARENT']);cc=a.prefix/LIB;lib=cc.parent;bin=a.prefix/'bin'
    require(sha(cc)==a.cc1_sha256,'compiler freeze')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(bin/n)==h,'tool '+n)
    for n,h in p['archive_sha256'].items():require(sha(lib/n)==h,'archive '+n)
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    rows=cases();src,checks=source(rows)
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
    report=dict(schema='gcc-pdp6-subreg-pressure-rebind-v266',parent_sha256='f91379c52d65386c3d48b044afdbc7a92f7118e18af70d6fdb7240983c673c15',cc1_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,results=results,errors=errors,planned_cells=len(jobs),completed_cells=len(results),source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',len(results),'of',len(jobs),'cells;',len(errors),'errors;',sum(r['status']!='pass' for r in results),'failed cells')
    if errors or any(r['status']!='pass' for r in results):raise SystemExit(1)
if __name__=='__main__':main()
