#!/usr/bin/env python3
"""Exercise the actual stack-address printers and local address arithmetic.

Only allocatable result ACs are used; writing the fixed SP is not part
of the word-pointer producer domain. Restore SP before checking failure.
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
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
sha,load,require=T['sha'],T['load'],T['require']
C,L,guest=T['C'],T['L'],T['guest']
WORD,HALF=T['WORD'],T['HALF']
CC='20dde6e79feda5cbcbd9f182c45021613b4f5cb074261b43e2a5e0891470fc75'
PARENT='7fab1666ec0d228730b97837ab5f9c74f4be9d41426035b6f58ab981dbbd4994'


def cases():
    return [dict(code=code,a=a,offset=off) for a in (0,1,14)
            for code,off in [(1,0)]+[(0,n) for n in (-262143,-131072,-1,1,131071,262143)]]


def script(arch,bits,rows):
    s=T['script'](arch,bits,rows)
    a=s.index("    cmd('set $a=gen_rtx_REG")
    b=s.index("    cmd('set $i=make_insn_raw",a)
    s=s[:a]+"""    cmd('set $a=gen_rtx_REG(SImode,%d)'%c['a'])
    cmd('set $src=gen_rtx_REG(SImode,15)')
    if c['code']==0:
        cmd('set $src=gen_rtx_fmt_ee(PLUS,SImode,$src,gen_rtx_CONST_INT(VOIDmode,%d))'%c['offset'])
    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$a,$src)')
"""+s[b:]
    s=s.replace("    cmd('set $out=(FILE*)fopen","    length=int(v('(int)insn_default_length($i)'))\n    cmd('set $out=(FILE*)fopen")
    return s.replace("print('CASE',i,got,int(v('which_alternative')))","print('CASE',i,got,int(v('which_alternative')),length)")


def harness(group,negative):
    lit=T['V']['I']['V']['literal']
    out=['.text','.globl main','main:',' movem 17,saved_sp']
    n=0
    for c,seq in group:
        for sp in (0,1,HALF,0o777777000000,WORD,0o400001777776,0o123456004000):
            n+=1
            before=[(0o123456701234+i*0o10203)&WORD for i in range(15)]
            after=before[:]
            after[c['a']]=(sp+c['offset'])&HALF
            if negative and n==1:after[c['a']]^=1
            out+=[' movei 0,%o'%n,' movem 0,fail_id',' move 17,'+lit(sp)]
            out+=[' move %o,%s'%(j,lit(v)) for j,v in enumerate(before)]
            out+=[seq,' came 17,'+lit(sp),' jrst failed']
            for j,v in enumerate(after):
                out+=[' came %o,%s'%(j,lit(v)),' jrst failed']
            if negative:break
        if negative:break
    out+=[' move 17,saved_sp',' setzm fail_id',' setz 1,',' popj 17,',
          'failed:',' move 17,saved_sp',' movei 1,1',' popj 17,',
          '.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(out)+'\n',n


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    p=ROOT/'manifests/PDP6-GCC-DYNAMIC-REBIND-20261207-V297.json'
    require(sha(p)==PARENT,'parent')
    cc=a.prefix/T['LIB'];require(sha(cc)==CC==load(p)['cc1_sha256'],'compiler')
    old=load(ROOT/'manifests/PDP6-GCC-REBIND-FINAL-20261207-V261.json')
    for n,h in old['tools_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    rows=cases();profiles=[];tasks=[]
    for arch in ('base','pdp6'):
        for bits in (71,72):
            name='%s-%d'%(arch,bits);d=a.work/name;d.mkdir()
            r=dict(profile=name,status='FAIL')
            try:
                (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
                (d/'probe.gdb').write_text(script(arch,bits,rows))
                subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,env=env,check=True)
                with (d/'gdb.log').open('xb') as f:
                    subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
                log=(d/'gdb.log').read_text()
                require('exited normally' in log and 'DONE %d'%len(rows) in log,'completion')
                got=[list(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
                require(got==[[i,c['code'],0,1] for i,c in enumerate(rows)],'recognition/length '+str(got))
                require(sha(d/'seed.s')==sha(d/'plain.s'),'seed')
                sequences=[]
                for i,c in enumerate(rows):
                    f=d/('seq-%03d.s'%i);s=f.read_text()
                    require(len(s.splitlines())==1 and s.strip().startswith('movei '),'single MOVEI')
                    sequences.append(s)
                r.update(status='PASS',cases=len(rows),sequence_hashes=[sha(d/('seq-%03d.s'%i)) for i in range(len(rows))],log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'))
                if arch=='pdp6':
                    for code in (0,1):
                        for ac in (0,1,14):
                            group=[(c,s) for c,s in zip(rows,sequences) if c['code']==code and c['a']==ac]
                            tasks.append((name,code,ac,group,False))
                        tasks.append((name,code,0,[(c,s) for c,s in zip(rows,sequences) if c['code']==code and c['a']==0][:1],True))
            except Exception as e:r['error']=str(e)
            profiles.append(r);print(name,r['status'],r.get('error',''),flush=True)
    def execute(t):
        profile,code,ac,group,negative=t
        name='%s-%d-%d-%s'%(profile,code,ac,'neg' if negative else 'guest')
        d=a.work/name;d.mkdir()
        r=dict(cell=name,profile=profile,code=code,ac=ac,negative=negative,status='FAIL')
        try:
            src=d/'oracle.s';text,n=harness(group,negative);src.write_text(text)
            objs=[]
            for k,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
                obj=d/('%d.dobj'%k);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%k),env);objs.append(obj)
            L['run']([a.prefix/'bin/dlink','--integer-abi='+profile.split('-')[1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs],d/'link.log',env)
            addr,link=C['replay'](objs,{},d,(),False)
            logs=guest(a.prefix/'bin',d,addr,env,(1,1) if negative else (0,0),False)
            r.update(status='PASS',checks=n,source_sha256=sha(src),objects=[sha(o) for o in objs],**link,**logs)
        except Exception as e:r['error']=str(e)
        return r
    with ThreadPoolExecutor(max_workers=4) as pool:
        results=list(pool.map(execute,tasks))
    for r in results:print(r['cell'],r['status'],r.get('error',''),flush=True)
    require(sha(cc)==CC,'compiler drift')
    report=dict(schema='gcc-pdp6-stack-address-v298',parent_sha256=PARENT,cc1_sha256=CC,
                script_sha256=sha(__file__),rows=rows,profiles=profiles,guests=results,
                printer_cases=sum(r.get('cases',0) for r in profiles),
                model_runs=2*sum(r['status']=='PASS' for r in results),
                positive_checks=2*sum(r.get('checks',0) for r in results if not r['negative']),
                negative_runs=2*sum(r['status']=='PASS' and r['negative'] for r in results),
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as out:json.dump(report,out,indent=2,sort_keys=True);out.write('\n')
    require(all(r['status']=='PASS' for r in profiles+results) and len(results)==16,'incomplete')
    print('PASS',report['printer_cases'],'printer cases',report['model_runs'],'model runs',report['positive_checks'],'positive checks',flush=True)


if __name__=='__main__':main()
