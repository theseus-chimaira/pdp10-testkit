#!/usr/bin/env python3
"""Exercise previously pending scalar addition roots 147 and 148.

Actual recognizer, constraints and printer, independent modular word
oracle, register/memory preservation and both PDP-6 execution models.
Keep every independent result, including unexpected recognitions.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
C,L,guest=T['C'],T['L'],T['guest']
WORD=(1<<36)-1
SIGN=1<<35
HALF=(1<<18)-1
DATA=0o30000
CC='61203e355aae2fe34b1d137d675de0dc5370b1d20ac2b24f9f9d448330ba1c3d'
PARENT='fb842f5a89d4b9429d7a0db05e0cecad658e4d6ff9cfd8532db8b63f7c5946ec'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def rows():
    out=[]
    for a,x in ((1,1),(14,14),(1,4),(14,1),(0,4),(4,0)):
        for p,q in ((0,0),(1,6),(-1,-6),(HALF,0),(HALF,1),
                    (-HALF,0),(-HALF,-1),(SIGN-1,1),(-SIGN,-1),
                    (SIGN-1,SIGN-1),(-SIGN,-SIGN),(7,-7)):
            out.append(dict(code=147,alt=int(a!=x),a=a,x=x,p=p,q=q,kind='nested'))
    for a in (0,1,14):
        for v in (0,1,HALF,-1,-HALF,HALF+1,-HALF-1,SIGN-1,-SIGN):
            out.append(dict(code=148,alt=1 if 0<=v<=HALF else 2 if -HALF<=v<0 else 4,
                            a=a,x=a,p=v,q=0,kind='imm'))
        for x in (a,4,14):
            out.append(dict(code=148,alt=0,a=a,x=x,p=0,q=0,kind='reg'))
        out.append(dict(code=148,alt=0,a=a,x=a,p=0,q=0,kind='load'))
        out.append(dict(code=148,alt=5,a=a,x=a,p=0,q=0,kind='store'))
    for v,alt in ((1,6),(-1,7)):
        out.append(dict(code=148,alt=alt,a=1,x=1,p=v,q=0,kind='storeimm'))
    return out


def script(arch,bits,rs):
    s=T['script'](arch,bits,rs)
    a=s.index("    cmd('set $a=gen_rtx_REG")
    b=s.index("    cmd('set $i=make_insn_raw",a)
    s=s[:a]+"""    cmd('set $a=gen_rtx_REG(SImode,%d)'%c['a'])
    cmd('set $x=gen_rtx_REG(SImode,%d)'%c['x'])
    if c['kind'] in ('store','storeimm'):
        cmd('set $a=gen_rtx_MEM(SImode,gen_rtx_CONST_INT(VOIDmode,12288))')
    if c['kind']=='nested':
        cmd('set $v=gen_rtx_fmt_ee(PLUS,SImode,$x,gen_rtx_CONST_INT(VOIDmode,%d))'%c['p'])
        cmd('set $v=gen_rtx_fmt_ee(PLUS,SImode,$v,gen_rtx_CONST_INT(VOIDmode,%d))'%c['q'])
    else:
        if c['kind'] in ('imm','storeimm'):
            cmd('set $b=gen_rtx_CONST_INT(VOIDmode,%d)'%c['p'])
        elif c['kind']=='load':
            cmd('set $b=gen_rtx_MEM(SImode,gen_rtx_CONST_INT(VOIDmode,12288))')
        else:
            cmd('set $b=$x')
        cmd('set $v=gen_rtx_fmt_ee(PLUS,SImode,$a,$b)')
    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$a,$v)')
"""+s[b:]
    s=s.replace("    cmd('set $out=(FILE*)fopen","    length=int(v('(int)insn_default_length($i)'))\n    cmd('set $out=(FILE*)fopen")
    return s.replace("print('CASE',i,got,int(v('which_alternative')))","print('CASE',i,got,int(v('which_alternative')),length)")


def lit(v):
    return '[0%o]'%(v&WORD)


def harness(group,negative=False):
    out=['.text','.globl main','main:',' movem 17,saved_sp'];n=0
    for c,seq in group:
        a,x=c['a'],c['x'];kind=c['kind']
        for v in (0,1,HALF,HALF+1,SIGN-1,SIGN,SIGN+1,WORD,0o525252525252,0o252525252525):
            n+=1
            before=[(0o123456701234+j*0o10203)&WORD for j in range(15)]
            before[x]=v
            data=(v^0o654321076543)&WORD
            after=before[:];want=data
            if kind=='nested':after[a]=(before[x]+c['p']+c['q'])&WORD
            elif kind=='imm':after[a]=(before[a]+c['p'])&WORD
            elif kind=='reg':after[a]=(before[a]+before[x])&WORD
            elif kind=='load':after[a]=(before[a]+data)&WORD
            elif kind=='store':want=(data+before[x])&WORD
            elif kind=='storeimm':want=(data+c['p'])&WORD
            if negative and n==1:after[a]^=1
            out+=[' movei 0,%o'%n,' movem 0,fail_id',' move 0,'+lit(data),' movem 0,030000']
            out+=[' move %o,%s'%(j,lit(b)) for j,b in enumerate(before)]
            out+=[seq,' came 17,saved_sp',' jrst failed']
            for j,b in enumerate(after):out+=[' came %o,%s'%(j,lit(b)),' jrst failed']
            out+=[' move 0,030000',' came 0,'+lit(want),' jrst failed']
            if negative:break
        if negative:break
    out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' move 17,saved_sp',' movei 1,1',' popj 17,',
          '.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
    return '\n'.join(out)+'\n',n


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/T['LIB'];require(sha(cc)==CC,'compiler')
    require(sha(M/'PDP6-GCC-RANGE-SEQUENCE-20261208-V312.json')==PARENT,'parent')
    old=json.loads((M/'PDP6-GCC-REBIND-FINAL-20261207-V261.json').read_text())
    for n,h in old['tools_sha256'].items():
        if n!='kcc':require(sha(a.prefix/'bin'/n)==h,'tool '+n)
    env=dict(os.environ,PDP10_PREFIX=str(a.prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6','DAS_SCRATCH','P10_AAP_INTERLEAVE_V1'):env.pop(n,None)
    rs=rows();profiles=[];tasks=[]
    for arch in ('base','pdp6'):
        for bits in (71,72):
            name='%s-%d'%(arch,bits);d=a.work/name;d.mkdir()
            r=dict(profile=name,status='FAIL',observations=[])
            try:
                (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
                (d/'probe.gdb').write_text(script(arch,bits,rs))
                subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,env=env,check=True)
                with (d/'gdb.log').open('xb') as f:
                    subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,env=env,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
                log=(d/'gdb.log').read_text()
                require('exited normally' in log and 'DONE %d'%len(rs) in log,'completion')
                require(sha(d/'seed.s')==sha(d/'plain.s'),'seed delta')
                accepted={int(l.split()[1]):list(map(int,l.split()[2:])) for l in log.splitlines() if l.startswith('CASE ')}
                rejected={int(l.split()[1]):l for l in log.splitlines() if l.startswith('REJECT ')}
                require(len(accepted)+len(rejected)==len(rs),'case extent')
                groups={}
                for i,c in enumerate(rs):
                    if i not in accepted:
                        r['observations'].append(dict(index=i,status='REJECT',reason=rejected[i]));continue
                    code,alt,length=accepted[i]
                    require(code==c['code'],'recognizer code')
                    seq=(d/('seq-%03d.s'%i)).read_text()
                    count=len([l for l in seq.splitlines() if l.strip()])
                    r['observations'].append(dict(index=i,status='OBSERVED',alt=alt,length=length,words=count,
                                                  sequence_sha256=sha(d/('seq-%03d.s'%i))))
                    if arch=='pdp6':groups.setdefault((c['code'],c['kind'],c['a'],c['x']),[]).append((c,seq))
                if arch=='pdp6':
                    for k,g in groups.items():
                        tasks.append((name,k,g,False))
                    for code in (147,148):
                        g=next(g for k,g in groups.items() if k[0]==code)
                        tasks.append((name,(code,'neg',0,0),g[:1],True))
                r.update(status='PASS',cases=len(accepted),rejects=len(rejected),log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'))
            except Exception as e:r['error']=str(e)
            profiles.append(r);print(name,r['status'],r.get('cases'),r.get('rejects'),r.get('error',''),flush=True)
    def execute(t):
        profile,k,group,negative=t
        name=profile+'-'+'-'.join(map(str,k));d=a.work/name;d.mkdir()
        r=dict(cell=name,profile=profile,code=k[0],negative=negative,status='FAIL')
        try:
            src=d/'oracle.s';text,n=harness(group,negative);src.write_text(text)
            objs=[]
            for j,s in enumerate((ROOT/'support/crt0-upstream-v1.s',src)):
                obj=d/('%d.dobj'%j);L['run']([a.prefix/'bin/das','-c','-o',obj,s],d/('%d-as.log'%j),env);objs.append(obj)
            L['run']([a.prefix/'bin/dlink','--integer-abi='+profile.split('-')[1],'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*objs],d/'link.log',env)
            addr,link=C['replay'](objs,{},d,(),False)
            logs=guest(a.prefix/'bin',d,addr,env,(1,1) if negative else (0,0),False)
            r.update(status='PASS',checks=n,source_sha256=sha(src),objects=[sha(o) for o in objs],**link,**logs)
        except Exception as e:r['error']=str(e)
        return r
    results=[]
    with (a.work/'progress-v313.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(execute,tasks):
            results.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            print(r['cell'],r['status'],r.get('error',''),flush=True)
    require(sha(cc)==CC,'compiler drift')
    counts=Counter(r['status'] for r in results)
    observations=[o for p in profiles for o in p['observations'] if o['status']=='OBSERVED']
    report=dict(schema='gcc-pdp6-addition-v313',parent_sha256=PARENT,cc1_sha256=CC,
                script_sha256=sha(__file__),rows=rs,profiles=profiles,guests=results,counts=dict(counts),
                printer_cases=len(observations),rejects=sum(p.get('rejects',0) for p in profiles),
                conservative_length_cases=sum(o['words']<o['length'] for o in observations),
                underestimated_length_cases=sum(o['words']>o['length'] for o in observations),
                model_runs=2*counts['PASS'],positive_checks=2*sum(r.get('checks',0) for r in results if not r['negative']),
                negative_runs=2*sum(r['status']=='PASS' and r['negative'] for r in results),
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',dict(counts),report['printer_cases'],report['positive_checks'],report['underestimated_length_cases'],flush=True)
    require(all(p['status']=='PASS' for p in profiles) and counts=={'PASS':len(tasks)},'incomplete')


if __name__=='__main__':main()
