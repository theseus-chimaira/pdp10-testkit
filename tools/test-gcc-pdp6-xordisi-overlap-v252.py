#!/usr/bin/env python3
"""Check real recognition, strict reload constraints and raw-pair XOR.

The old template consumes its mask twice. If the high result register
is also the mask, the first XOR destroys the second input. The corrected
raw-72 pattern forbids overlap and is excluded under the 71-bit ABI.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-REBIND-PARTIAL-20261207-V250.json'
ANCHOR='ae3d5ec8b915ef8c61870e9c5ca73b63c3c9afdc5da481c0b104346f5d45f744'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-compare-sequence-v246.py'))
C,O,L,guest=(V[k] for k in ('C','O','L','guest'))
sha,load,require=(V[k] for k in ('sha','load','require'))
LIB=Path('lib/gcc-lib/pdp10-dec-none/3.2/cc1')
WORD=V['WORD']
DATA=V['DATA']
PLACEMENTS=((4,4),(4,5),(4,7),(11,11),(11,12),(11,8))


def script(arch,bits):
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
for ac,mask in %r:
    cmd('set $d=gen_rtx_REG(DImode,%%d)'%%ac)
    cmd('set $maskreg=gen_rtx_REG(SImode,%%d)'%%mask)
    cmd('set $z=gen_rtx_fmt_e(ZERO_EXTEND,DImode,$maskreg)')
    cmd('set $s=gen_rtx_fmt_ee(ASHIFT,DImode,$z,gen_rtx_CONST_INT(VOIDmode,36))')
    cmd('set $p=gen_rtx_fmt_ee(PLUS,DImode,$s,$z)')
    cmd('set $x=gen_rtx_fmt_ee(XOR,DImode,$d,$p)')
    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$d,$x)')
    cmd('set $i=make_insn_raw($pattern)')
    code=int(v('(int)recog($pattern,$i,(int*)0)'))
    if code==274:
        cmd('call extract_insn($i)')
        ok=int(v('(int)constrain_operands(1)'))
        if ok:
            cmd('set $t=get_insn_template(274,$i)')
            cmd('call output_asm_insn($t,&recog_data.operand[0])')
    else:ok=0
    print('CASE',ac,mask,code,ok)
cmd('call (int)fclose($out)')
cmd('set asm_out_file=(FILE*)%%d'%%saved)
cmd('call (void*)memcpy(&recog_data,$backup,sizeof(recog_data))')
cmd('call (void)free($backup)')
cmd('set which_alternative=%%d'%%alt)
print('DONE',%d)
end
continue
'''%(arch,bits,PLACEMENTS,len(PLACEMENTS))


def values(ac,mask,wrong=False):
    vs=(0,1,WORD,1<<35,(1<<35)-1,0o525252525252,0o123456701234)
    for k,h in enumerate(vs):
        before=[(0o123456701234+i*0o10203)&WORD for i in range(15)]
        before[ac]=h;before[ac+1]=vs[(k+3)%len(vs)]
        if mask not in (ac,ac+1):before[mask]=vs[(k+2)%len(vs)]
        after=list(before)
        after[ac]^=before[mask]
        after[ac+1]^=after[mask] if wrong else before[mask]
        yield before,[0o123456,0o654321],after


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix','prefix','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir()
    require(sha(PARENT)==ANCHOR,'parent')
    p=load(PARENT)
    oldsha=sha(a.old_prefix/LIB);newsha=sha(a.prefix/LIB)
    require(oldsha==p['cc1_sha256'] and oldsha!=newsha,'compiler identities')
    for n,h in p['tools_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==sha(a.old_prefix/'bin'/n)==h,
                            'tool '+n)
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),
             TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH'):
        env.pop(n,None)
    profiles=[];tasks=[]
    for arch in ('base','pdp6'):
        for bits in (71,72):
            for tag,prefix in (('old',a.old_prefix),('new',a.prefix)):
                name='%s-%s-%d'%(tag,arch,bits)
                d=w/name;d.mkdir();cc=prefix/LIB
                (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
                (d/'probe.gdb').write_text(script(arch,bits))
                subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,
                                '-O2','seed.c','-o','plain.s'],cwd=d,check=True)
                with (d/'gdb.log').open('xb') as f:
                    subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],
                                   cwd=d,stdout=f,stderr=subprocess.STDOUT,
                                   check=True,timeout=120)
                log=(d/'gdb.log').read_text()
                require('DONE 6\n' in log and 'exited normally' in log and
                        sha(d/'seed.s')==sha(d/'plain.s'),'probe '+name)
                observed=[tuple(map(int,l.split()[1:])) for l in log.splitlines()
                          if l.startswith('CASE ')]
                require(len(observed)==6,'case domain')
                lines=(d/'printer.s').read_text().splitlines();words=[];off=0
                good=[];bad=[]
                for (ac,mask),(ra,rm,code,ok) in zip(PLACEMENTS,observed):
                    require((ac,mask)==(ra,rm),'placement')
                    if tag=='new' and bits==71:
                        require(code!=274 and not ok,'71-bit exclusion');continue
                    accepted=(tag=='old' or mask not in (ac,ac+1))
                    require(code==274 and bool(ok)==accepted,
                            'strict constraint '+str((name,ac,mask,code,ok)))
                    if not ok:continue
                    seq=lines[off:off+2];off+=2
                    words.extend(V['ins'](0o430,reg,mask) for reg in (ac,ac+1))
                    if bits!=72:continue
                    c=dict(ac=ac,mask=mask)
                    if mask==ac:
                        # Nonzero mask discriminates the correct result
                        # from a second XOR with the destroyed zero mask.
                        b,m,q=list(values(ac,mask))[1]
                        bb,mm,qq=list(values(ac,mask,True))[1]
                        require((b,m)==(bb,mm) and q!=qq,'negative witness')
                        bad.append((c,seq,b,m,q,qq))
                    else:
                        good.extend((c,seq,b,m,q) for b,m,q in values(ac,mask))
                require(off==len(lines),'sequence extent')
                if words:
                    src=d/'wrapped.s';src.write_text('.text\n'+(d/'printer.s').read_text())
                    obj=d/'probe.dobj'
                    subprocess.run([a.prefix/'bin/das','-c','-o',obj,src],
                                   check=True,env=env)
                    o=O['object_data'](O['words'](obj))
                    require(list(o['text'])==words and not o['relocs'] and
                            not o['data'] and not o['bss'],'encoded XOR '+name)
                profiles.append(dict(profile=name,observed=observed,
                    printer_sha256=sha(d/'printer.s'),script_sha256=sha(d/'probe.gdb'),
                    object_sha256=sha(d/'probe.dobj') if words else None,
                    seed_sha256=sha(d/'seed.s')))
                if bits==72:
                    tasks.append((name,'safe',good,(0,0)))
                    for i,(c,seq,b,m,q,qq) in enumerate(bad):
                        tasks.append((name,'unsafe-%d'%i,[(c,seq,b,m,q)],(1,1)))
                        tasks.append((name,'wrong-result-%d'%i,[(c,seq,b,m,qq)],(0,0)))
                print('PASS',name,observed,flush=True)
    def execute(t):
        name,kind,cases,want=t;d=w/(name+'-'+kind);d.mkdir()
        src=d/'oracle.s';src.write_text(V['harness'](cases))
        objects=[]
        for i,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
            obj=d/('%d.dobj'%i)
            L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%i),env)
            objects.append(obj)
        L['run']([a.prefix/'bin/dlink','--integer-abi=72','-b','1000','-o',
                  d/'guest.dxr','-M',d/'guest.map',*objects],d/'link.log',env)
        addr,link=C['replay'](objects,{},d,(),False)
        require(max(addr.values())<DATA,'image extent')
        logs=guest(a.prefix/'bin',d,addr,env,want,False)
        return dict(cell=d.name,profile=name,kind=kind,expected=list(want),
                    checks=len(cases),source_sha256=sha(src),
                    objects=[sha(o) for o in objects],**link,**logs)
    with ThreadPoolExecutor(max_workers=2) as ex:guests=list(ex.map(execute,tasks))
    require(len(profiles)==8 and len(guests)==12 and
            sha(a.prefix/LIB)==newsha and sha(a.old_prefix/LIB)==oldsha,
            'final domain')
    result=dict(schema='gcc-pdp6-xordisi-overlap-v252',parent_sha256=ANCHOR,
                old_cc1_sha256=oldsha,cc1_sha256=newsha,script_sha256=sha(__file__),
                profiles=profiles,guests=guests,strict_cases=48,
                positive_guest_runs=2*sum(g['kind']=='safe' for g in guests),
                negative_guest_runs=2*sum(g['kind'].startswith('unsafe') for g in guests),
                wrong_result_guest_runs=2*sum(g['kind'].startswith('wrong-result') for g in guests),
                positive_checks=2*sum(g['checks'] for g in guests if g['kind']=='safe'),
                source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 48 recognition/constraint cases, 24 guest runs')


if __name__=='__main__':main()
