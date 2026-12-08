#!/usr/bin/env python3
"""Check bounded scalar conversion, effective-address and stack adjustment
contexts on v301. Each failed guest group is independent. """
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
PARENT='c640f0896f550470ed96d93679a418b81d5bcbb83df4892c8dea509434ee078a'


def cases():
    rows=[]
    for code in (208,213):
        for a,b in ((0,0),(1,1),(14,14),(1,4),(4,1),(0,4),(4,0)):
            rows.append(dict(code=code,a=a,b=b,n=0,kind='reg'))
    for a in (0,1,14):
        for n in range(1,36):
            rows.append(dict(code=216,a=a,b=a,n=n,kind='reg'))
    for a in (0,1,14):
        for n in (0,1,HALF,HALF-1):
            rows.append(dict(code=366,a=a,b=0,n=n,kind='constant'))
        for b in (1,14):
            for n in (-131072,-1,0,1,131071):
                rows.append(dict(code=366,a=a,b=b,n=n,kind='index'))
    for a in (1,14,15):
        for n in (-131072,-131071,-1,0,1,131071):
            rows.append(dict(code=411,a=a,b=a,n=n,kind='adjust'))
    return rows


def script(arch,bits,rows):
    s=T['script'](arch,bits,rows)
    a=s.index("    cmd('set $a=gen_rtx_REG")
    b=s.index("    cmd('set $i=make_insn_raw",a)
    s=s[:a]+"""    cmd('set $dst=gen_rtx_REG(SImode,%d)'%c['a'])
    cmd('set $r=gen_rtx_REG(SImode,%d)'%c['b'])
    cmd('set $n=gen_rtx_CONST_INT(VOIDmode,%d)'%c['n'])
    if c['code']==208:
        cmd('set $q=gen_rtx_SUBREG(QImode,$r,0)')
        cmd('set $src=gen_rtx_fmt_e(SIGN_EXTEND,SImode,$q)')
    elif c['code']==213:
        cmd('set $src=gen_rtx_fmt_Ei(UNSPEC,SImode,gen_rtvec(1,$r),24)')
    elif c['code'] in (216,411):
        cmd('set $src=gen_rtx_fmt_Ei(UNSPEC,SImode,gen_rtvec(2,$r,$n),%d)'%(15 if c['code']==216 else 0))
    else:
        if c['kind']=='constant':cmd('set $addr=$n')
        elif c['n']==0:cmd('set $addr=$r')
        else:cmd('set $addr=gen_rtx_fmt_ee(PLUS,SImode,$r,$n)')
        cmd('set $src=gen_rtx_fmt_Ei(UNSPEC,SImode,gen_rtvec(1,$addr),2)')
    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$dst,$src)')
"""+s[b:]
    s=s.replace("    cmd('set $out=(FILE*)fopen","    length=int(v('(int)insn_default_length($i)'))\n    cmd('set $out=(FILE*)fopen")
    return s.replace("print('CASE',i,got,int(v('which_alternative')))","print('CASE',i,got,int(v('which_alternative')),length)")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/T['LIB'];require(sha(cc)==CC,'compiler')
    require(sha(ROOT/'manifests/PDP6-GCC-HALFWORD-STORES-20261208-V314.json')==PARENT,'parent')
    old=json.loads((ROOT/'manifests/PDP6-GCC-REBIND-FINAL-20261207-V261.json').read_text())
    for k,h in old['tools_sha256'].items():
        if k!='kcc':require(sha(a.prefix/'bin'/k)==h,'tool '+k)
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
                    r['observations'].append(dict(index=i,status='OBSERVED',code=code,alt=alt,length=length,words=sum(bool(l.strip()) for l in f.read_text().splitlines()),sequence_sha256=sha(f)))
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
                for code in (208,213,216,366,411):
                    obs=next((o for o in r['observations'] if o['status']=='OBSERVED' and o['code']==code),None)
                    if obs:tasks.append((r['profile'],obs,True))
    def execute(t):
        profile,o,negative=t;c=rows[o['index']]
        name='%s-%03d-%s'%(profile,o['index'],'neg' if negative else 'guest')
        d=a.work/name;d.mkdir();r=dict(cell=name,profile=profile,index=o['index'],code=c['code'],negative=negative,status='FAIL')
        try:
            seq=a.work/profile/('seq-%03d.s'%o['index']);require(sha(seq)==o['sequence_sha256'],'sequence identity')
            out=['.text','.globl main','main:',' movem 17,saved_sp'];n=0
            lit=V['lit'];a0,b0=c['a'],c['b'];k=c['n']
            for source in (0,1,WORD,1<<35,(1<<35)-1,0o525252252525,0o252525525252,HALF):
                n+=1
                before=[(0o123456701234+j*0o10203)&WORD for j in range(16)]
                before[b0]=source
                if c['code']==411:
                    # No address-half wrap: isolates the normal stack
                    # count/address adjustment, not overflow handling.
                    before[b0]=(source&~HALF)|131072
                after=before[:]
                if c['code']==208:
                    q=source>>27
                    after[a0]=q|((WORD^511) if q&256 else 0)
                elif c['code']==213:after[a0]=source
                elif c['code']==216:after[a0]=source&((1<<(36-k))-1)
                elif c['code']==366:after[a0]=(k+(source if c['kind']=='index' else 0))&HALF
                else:after[a0]=(before[b0]+k*((1<<18)+1))&WORD
                if negative:after[a0]^=1
                out+=[' movei 0,%o'%n,' movem 0,fail_id',' move 17,'+lit(before[15])]
                out+=[' move %o,%s'%(j,lit(b)) for j,b in enumerate(before[:15])]
                out+=[seq.read_text()]
                for j,b in enumerate(after):out+=[' came %o,%s'%(j,lit(b)),' jrst failed']
                if negative:break
            out+=[' move 17,saved_sp',' setzm fail_id',' setz 1,',' popj 17,','failed:',' move 17,saved_sp',' movei 1,1',' popj 17,','.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1']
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
    with (a.work/'progress-v315.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=6) as pool:
        for r in pool.map(execute,tasks):
            results.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if r['status']!='PASS':print(r['cell'],r['status'],r.get('error',''),flush=True)
    require(sha(cc)==CC,'compiler drift')
    counts=Counter(r['status'] for r in results)
    observations=[o for p in profiles for o in p['observations'] if o['status']=='OBSERVED']
    report=dict(schema='gcc-pdp6-scalar-address-v315',parent_sha256=PARENT,cc1_sha256=CC,script_sha256=sha(__file__),rows=rows,profiles=profiles,guests=results,counts=dict(counts),
                printer_cases=len(observations),rejects=sum(o['status']=='REJECT' for p in profiles for o in p['observations']),
                default_length_deltas=sum(o['words']!=o['length'] for o in observations),
                fresh_model_runs=2*counts['PASS'],positive_checks=2*sum(r.get('checks',0) for r in results if not r['negative']),
                negative_runs=2*sum(r['status']=='PASS' and r['negative'] for r in results),
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',dict(counts),report['printer_cases'],report['positive_checks'],report['rejects'],flush=True)


if __name__=='__main__':main()
