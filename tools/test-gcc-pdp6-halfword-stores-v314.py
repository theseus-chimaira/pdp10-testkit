#!/usr/bin/env python3
"""Exercise native halfword stores on the frozen v301 compiler.

Use direct symbolic left/right halfword addresses and actual recognition,
constraint and printer entry points. Check all ACs and adjacent words.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-addition-v313.py'))
T=V['T']
sha,require,C,L,guest=(V[k] for k in ('sha','require','C','L','guest'))
WORD,HALF=V['WORD'],V['HALF']
CC=V['CC']
PARENT='7546df01733489981e2f16d1abf33b854d329355bfbf53d8ad9dbb1dc949f8f4'


def cases():
    return [dict(code=code,a=a,right=right,vol=vol,offset=offset)
            for code in (53,56,57) for a in (0,1,4,14)
            for right in ((0,) if code==53 else (0,1))
            for vol in (0,1) for offset in ((0,2) if right else (0,))]


def script(arch,bits,rows):
    s=T['script'](arch,bits,rows)
    a=s.index("    cmd('set $a=gen_rtx_REG")
    b=s.index("    cmd('set $i=make_insn_raw",a)
    s=s[:a]+"""    cmd('set $r=gen_rtx_REG(SImode,%d)'%c['a'])
    cmd('set $addr=gen_rtx_fmt_s(SYMBOL_REF,SImode,(const char*)get_identifier("bitdata")->identifier.id.str)')
    if c['right']:
        cmd('set $addr=plus_constant_wide($addr,%d)'%(18<<24))
    cmd('set $m=gen_rtx_MEM(HImode,$addr)')
    cmd('set $m->volatil=%d'%c['vol'])
    if c['offset']:cmd('call set_mem_offset($m,gen_rtx_CONST_INT(VOIDmode,%d))'%c['offset'])
    if c['code']==53:
        cmd('set $dst=gen_rtx_MEM(SImode,$addr)')
        cmd('set $dst->volatil=%d'%c['vol'])
        cmd('set $l=gen_rtx_fmt_ee(AND,SImode,$r,gen_rtx_CONST_INT(VOIDmode,-262144))')
        cmd('set $z=gen_rtx_fmt_e(ZERO_EXTEND,SImode,$m)')
        cmd('set $src=gen_rtx_fmt_ee(IOR,SImode,$l,$z)')
    elif c['code']==56:
        cmd('set $dst=gen_rtx_SUBREG(SImode,$m,0)')
        cmd('set $src=gen_rtx_fmt_eee(ZERO_EXTRACT,SImode,$r,gen_rtx_CONST_INT(VOIDmode,18),gen_rtx_CONST_INT(VOIDmode,18))')
    else:
        cmd('set $dst=$m')
        cmd('set $shift=gen_rtx_fmt_ee(LSHIFTRT,SImode,$r,gen_rtx_CONST_INT(VOIDmode,18))')
        cmd('set $src=gen_rtx_SUBREG(HImode,$shift,2)')
    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$dst,$src)')
"""+s[b:]
    s=s.replace("    cmd('set $out=(FILE*)fopen","    length=int(v('(int)insn_default_length($i)'))\n    cmd('set $out=(FILE*)fopen")
    return s.replace("print('CASE',i,got,int(v('which_alternative')))","print('CASE',i,got,int(v('which_alternative')),length)")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/T['LIB'];require(sha(cc)==CC,'compiler')
    require(sha(ROOT/'manifests/PDP6-GCC-ADDITION-20261208-V313.json')==PARENT,'parent')
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(k,None)
    rows=cases();profiles=[];tasks=[]
    def profile(job):
        arch,bits=job;name='%s-%d'%job;d=a.work/name;d.mkdir()
        r=dict(profile=name,status='FAIL',observations=[])
        try:
            (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
            (d/'probe.gdb').write_text(script(arch,bits,rows))
            subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,env=env,check=True)
            with (d/'gdb.log').open('xb') as f:subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
            log=(d/'gdb.log').read_text()
            require('exited normally' in log and 'DONE %d'%len(rows) in log,'completion')
            require(sha(d/'seed.s')==sha(d/'plain.s'),'seed delta')
            for line in log.splitlines():
                if line.startswith('REJECT '):
                    i,got=map(int,line.split()[1:]);r['observations'].append(dict(index=i,status='REJECT',recognized=got))
                elif line.startswith('CASE '):
                    i,code,alt,length=map(int,line.split()[1:]);f=d/('seq-%03d.s'%i)
                    r['observations'].append(dict(index=i,status='OBSERVED',code=code,alt=alt,length=length,words=len(f.read_text().splitlines()),sequence_sha256=sha(f)))
            require(sorted(x['index'] for x in r['observations'])==list(range(len(rows))),'case extent')
            r.update(status='PASS',log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'))
        except Exception as e:r['error']=str(e)
        return r
    with ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(profile,[(arch,bits) for arch in ('base','pdp6') for bits in (71,72)]):
            profiles.append(r);print(r['profile'],r['status'],Counter(o['status'] for o in r['observations']),r.get('error',''),flush=True)
            if r['status']=='PASS' and r['profile'].startswith('pdp6-'):
                for o in r['observations']:
                    if o['status']=='OBSERVED':tasks.append((r['profile'],o,False))
                for code in (53,56,57):
                    obs=next((o for o in r['observations'] if o['status']=='OBSERVED' and o['code']==code),None)
                    if obs:tasks.append((r['profile'],obs,True))
    def execute(t):
        profile,o,negative=t;c=rows[o['index']]
        name='%s-%03d-%s'%(profile,o['index'],'neg' if negative else 'guest')
        d=a.work/name;d.mkdir();r=dict(cell=name,profile=profile,index=o['index'],code=c['code'],negative=negative,status='FAIL')
        try:
            seq=a.work/profile/('seq-%03d.s'%o['index']);require(sha(seq)==o['sequence_sha256'],'sequence identity')
            out=['.text','.globl main','main:',' movem 17,saved_sp'];n=0
            lit=V['lit']
            for source in (0,WORD,0o525252252525,0o252525525252):
                for data in (0,WORD,0o123456654321,0o654321123456):
                    n+=1;before=[(0o123456701234+j*0o10203)&WORD for j in range(15)];before[c['a']]=source
                    value=(source&HALF) if c['code']==56 else (source>>18)&HALF
                    want=(data&~HALF)|value if c['right'] else (data&HALF)|(value<<18)
                    if negative:want^=1
                    out+=[' movei 0,%o'%n,' movem 0,fail_id',' move 0,'+lit(data),' movem 0,bitdata',' move 0,'+lit(WORD^data),' movem 0,bitdata+1']
                    out+=[' move %o,%s'%(j,lit(b)) for j,b in enumerate(before)]
                    out+=[seq.read_text(),' came 17,saved_sp',' jrst failed']
                    for j,b in enumerate(before):out+=[' came %o,%s'%(j,lit(b)),' jrst failed']
                    out+=[' move 0,bitdata',' came 0,'+lit(want),' jrst failed',' move 0,bitdata+1',' came 0,'+lit(WORD^data),' jrst failed']
                    if negative:break
                if negative:break
            out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' move 17,saved_sp',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1','bitdata: .block 2']
            src=d/'oracle.s';src.write_text('\n'.join(out)+'\n');objs=[]
            for j,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
                obj=d/('%d.dobj'%j);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%j),env);objs.append(obj)
            L['run']([a.prefix/'bin/dlink','--integer-abi='+profile.split('-')[1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs],d/'link.log',env)
            addr,link=C['replay'](objs,{},d,(),False)
            logs=guest(a.prefix/'bin',d,addr,env,(1,1) if negative else (0,0),False)
            r.update(status='PASS',checks=n,source_sha256=sha(src),objects=[sha(o) for o in objs],**link,**logs)
        except Exception as e:r['error']=str(e)
        return r
    results=[]
    with (a.work/'progress-v314.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=6) as pool:
        for r in pool.map(execute,tasks):
            results.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if r['status']!='PASS':print(r['cell'],r['status'],r.get('error',''),flush=True)
    require(sha(cc)==CC,'compiler drift')
    counts=Counter(r['status'] for r in results)
    observations=[o for p in profiles for o in p['observations'] if o['status']=='OBSERVED']
    report=dict(schema='gcc-pdp6-halfword-stores-v314',parent_sha256=PARENT,cc1_sha256=CC,script_sha256=sha(__file__),rows=rows,profiles=profiles,guests=results,counts=dict(counts),
                printer_cases=len(observations),rejects=sum(o['status']=='REJECT' for p in profiles for o in p['observations']),
                default_length_deltas=sum(o['words']!=o['length'] for o in observations),
                fresh_model_runs=2*counts['PASS'],positive_checks=2*sum(r.get('checks',0) for r in results if not r['negative']),
                negative_runs=2*sum(r['status']=='PASS' and r['negative'] for r in results),
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',dict(counts),report['printer_cases'],report['positive_checks'],report['rejects'],flush=True)


if __name__=='__main__':main()
