#!/usr/bin/env python3
"""Exercise actual function/reload subregs and physical spill-slot reuse.

The first probe temporarily substitutes a single elimination table and
restores it before completing the ordinary seed. The second runs in the
initialized reload context and deliberately terminates after the isolated
spill scenarios. Oracles use C-byte counts and physical word positions.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-lowpart-units-v473.py'))
sha,require=V['sha'],V['require']
S=V['SIZES']

def probes(arch,bits):
    old=V['script']([],arch,bits)
    a=old.index('def shape(var):');b=old.index('import json\n',a)
    walk=old[a:b]
    header=old[:a]+walk+'import json\n'
    rows=[]
    for src in ('SI','DI'):
        for dst in ('QI','HI','SI'):
            if S[dst]>=S[src]:continue
            for off in range(0,S[src]-S[dst]+1,S[dst]):
                for delta in (-12,0,12):
                    for fn in ('fixup_memory_subreg','eliminate_regs'):
                        rows.append(dict(src=src,dst=dst,byte=off,delta=delta,fn=fn))
    table="""cmd('set $old=reg_eliminate')
cmd('set reg_eliminate=(struct elim_table*)calloc(sizeof(reg_eliminate_1)/sizeof(reg_eliminate_1[0]),sizeof(struct elim_table))')
cmd('set reg_eliminate[0].from_rtx=gen_rtx_REG(SImode,5)')
cmd('set reg_eliminate[0].to_rtx=gen_rtx_REG(SImode,4)')
cmd('set reg_eliminate[0].can_eliminate=1')
"""
    ordinary=header+table+'''for i,c in enumerate(%r):
    cmd('set reg_eliminate[0].previous_offset=%%d'%%c['delta'])
    if c['fn']=='eliminate_regs':
        cmd('set $addr=reg_eliminate[0].from_rtx')
    else:
        cmd('set $addr=plus_constant_wide(gen_rtx_REG(SImode,4),%%d)'%%c['delta'])
    cmd('set $m=gen_rtx_MEM(%%smode,$addr)'%%c['src'])
    cmd('call set_mem_offset($m,gen_rtx_CONST_INT(VOIDmode,48))')
    cmd('call set_mem_align($m,36)')
    cmd('set $x=gen_rtx_SUBREG(%%smode,$m,%%d)'%%(c['dst'],c['byte']))
    before=shape('$x')
    cmd('set $r='+('fixup_memory_subreg($x,0,0)' if c['fn']=='fixup_memory_subreg' else 'eliminate_regs($x,VOIDmode,0)'))
    print('SHAPE',i,json.dumps(shape('$r')),json.dumps(before==shape('$x')))
cmd('call (void)free(reg_eliminate)')
cmd('set reg_eliminate=$old')
print('DONE',%d)
end
continue
'''%(rows,len(rows))
    scenarios=[(-1,'QI',1),(-1,'HI',8),(-1,'SI',8),(4,'SI',4),(4,'DI',8),(4,'SI',8),(4,'HI',8),(4,'QI',8),(4,'SI',4),(4,'QI',1),(5,'QI',1),(5,'HI',2),(5,'DI',8),(5,'HI',8)]
    spill=header.replace('break output_asm_insn','break alter_reg').replace('-o seed.s','-o spill.s')+table+'''idx=int(v('i'))
# No register elimination for this isolated spill geometry test.
cmd('set reg_eliminate[0].can_eliminate=0')
for j,(reg,mode,width) in enumerate(%r):
    cmd('set regno_reg_rtx[%%d]=gen_rtx_REG(%%smode,%%d)'%%(idx,mode,idx))
    cmd('set reg_renumber[%%d]=-1'%%idx)
    cmd('set reg_n_info->data.reg[%%d]->refs=1'%%idx)
    cmd('set reg_equiv_constant[%%d]=0'%%idx)
    cmd('set reg_equiv_memory_loc[%%d]=0'%%idx)
    cmd('set cfun->emit->regno_decl[%%d]=0'%%idx)
    cmd('set reg_max_ref_width[%%d]=%%d'%%(idx,width))
    frame=int(v('cfun->x_frame_offset'))
    cmd('call alter_reg(%%d,%%d)'%%(idx,reg))
    cmd('set $m=reg_equiv_memory_loc[%%d]'%%idx)
    cmd('set $r=make_memloc(regno_reg_rtx[%%d],%%d)'%%(idx,idx))
    slot=shape('spill_stack_slot[%%d]'%%reg) if reg>=0 else None
    size=int(v('spill_stack_slot_width[%%d]'%%reg)) if reg>=0 else None
    print('SPILL',j,json.dumps([frame,int(v('cfun->x_frame_offset')),shape('$m'),shape('$r'),slot,size]))
print('DONE',%d)
end
quit
'''%(scenarios,len(scenarios))
    return rows,ordinary,scenarios,spill

def addr(reg,off):
    return ['reg',reg] if not off else ['plus',['reg',reg],['int',off]]
def field(mode,byte,mem):
    size=S[mode]
    if size>=4:return mem
    return ['subreg',4-size,['extract',size*9,(byte%4)*9,mem]]
def expected(c):
    byte=c['byte'];mode=c['dst'];src=c['src']
    if c['fn']=='eliminate_regs' and S[src]==4:
        return ['subreg',byte,['mem',src+'mode',0,addr(4,c['delta']),48,4,36]]
    return field(mode,byte,['mem','SImode',0,addr(4,c['delta']+byte//4),48+4*(byte//4),4,36])

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('cc1','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--cc1-sha256',required=True)
    a=ap.parse_args();cc=a.cc1.resolve();w=a.work.resolve();w.mkdir()
    require(sha(cc)==a.cc1_sha256,'compiler')
    def task(j):
        arch,bits=j;n='%s-%d'%j;d=w/n;d.mkdir()
        (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
        rows,normal,scenarios,spill=probes(arch,bits)
        subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True)
        for tag,script in (('normal',normal),('spill',spill)):
            (d/(tag+'.gdb')).write_text(script)
            with (d/(tag+'.log')).open('xb') as f:subprocess.run(['gdb','-nx','-batch','-x',tag+'.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
        log=(d/'normal.log').read_text();require('DONE %d'%len(rows) in log and 'exited normally' in log,'normal extent')
        require(sha(d/'plain.s')==sha(d/'seed.s'),'seed identity')
        got=[]
        for l in log.splitlines():
            if not l.startswith('SHAPE '):continue
            _,i,z=l.split(' ',2);i=int(i);actual,unchanged=z.rsplit(' ',1)
            actual=json.loads(actual);want=expected(rows[i])
            require(json.loads(unchanged) and actual==want,'normal '+str((rows[i],actual,want)))
            got.append(dict(index=i,shape=actual))
        require([r['index'] for r in got]==list(range(len(rows))),'normal indices')
        log=(d/'spill.log').read_text();require('DONE %d'%len(scenarios) in log,'spill extent')
        entries=[];slots={}
        for l in log.splitlines():
            if not l.startswith('SPILL '):continue
            _,i,z=l.split(' ',2);i=int(i);before,after,view,rebound,slot,width=json.loads(z)
            reg,mode,requested=scenarios[i];size=S[mode];total=(max(size,requested)+3)//4*4
            if reg>=0 and reg in slots and slots[reg][1]>=total:
                start,total=slots[reg];require(after==before,'reused frame')
            else:
                start=(before+3)//4*4;require(after==start+total,'allocated frame')
                if reg>=0:slots[reg]=(start,total)
            off=total-size;wanted=field(mode,off,['mem',mode+'mode' if size>=4 else 'SImode',0,addr(16,start//4+off//4),None,size if size>=4 else 4,36])
            require(view==wanted and rebound==wanted,'spill view '+str((scenarios[i],view,rebound,wanted)))
            if reg>=0:
                require(width==total and slot==['mem','BLKmode',0,addr(16,start//4),None,None,36],'shared slot')
            else:require(slot is None and width is None,'unshared')
            entries.append(dict(index=i,frame_before=before,frame_after=after,view=view,rebound=rebound,slot=slot,width=width))
        require([r['index'] for r in entries]==list(range(len(scenarios))),'spill indices')
        print('PASS',n,len(got),'subregs',len(entries),'spill views',flush=True)
        return dict(profile=n,subregs=got,spills=entries,files={k:sha(d/k) for k in ('normal.gdb','normal.log','spill.gdb','spill.log','seed.s','plain.s')})
    with ThreadPoolExecutor(max_workers=2) as pool:out=list(pool.map(task,[(arch,bits) for arch in ('base','pdp6') for bits in (71,72)]))
    require(sha(cc)==a.cc1_sha256,'compiler drift')
    rows,_,scenarios,_=probes('base',71)
    result=dict(schema='gcc-pdp6-reload-units-v491',compiler_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,scenarios=scenarios,profiles=out,subreg_cases=sum(len(r['subregs']) for r in out),spill_cases=sum(len(r['spills']) for r in out),full_phase_g_complete=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS',result['subreg_cases'],result['spill_cases'],flush=True)
if __name__=='__main__':main()
