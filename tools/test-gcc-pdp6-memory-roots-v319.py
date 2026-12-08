#!/usr/bin/env python3
"""Check bounded scalar memory and byte-transfer roots on frozen v301.
Word and field oracles are independent of printer choices. Narrow
register results are checked in their specified low nine bits.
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
PARENT='f2eab1af9fd230fd944d2ee89969bdc5b2b7482e5f1dd2ff1358a16711a7b6b2'


def cases():
    rows=[]
    for code in (4,5,12,253,428,430,431,432):
        for a in (0,1,14):
            for vol in (0,1):
                rows.append(dict(code=code,a=a,b=a,kind='reg',vol=vol,n=0))
    for code in (99,100):
        for a in (1,14):
            for kind in ('disjoint','alias'):
                rows.append(dict(code=code,a=a,b=a,kind=kind,vol=0,n=0))
    for a,b in ((1,1),(1,4),(0,4),(4,0),(14,1)):
        rows.append(dict(code=115,a=a,b=b,kind='reg',vol=0,n=0))
    for a in (1,14):
        for k in ('load','store'):
            rows.append(dict(code=115,a=a,b=a,kind=k,vol=0,n=0))
        for n in (0,1,-1,262143,262144,-262144,0o123456701234,-34359738368):
            rows.append(dict(code=115,a=a,b=a,kind='const',vol=0,n=n))
    for n in (0,-1):
        rows.append(dict(code=115,a=1,b=1,kind='conststore',vol=0,n=n))
    return rows


def script(arch,bits,rows):
    s=T['script'](arch,bits,rows)
    a=s.index("    cmd('set $a=gen_rtx_REG")
    b=s.index("    cmd('set $i=make_insn_raw",a)
    s=s[:a]+"""    code=c['code']
    cmd('set $addr=gen_rtx_fmt_s(SYMBOL_REF,SImode,(const char*)get_identifier("bitdata")->identifier.id.str)')
    cmd('set $ms=gen_rtx_MEM(SImode,$addr)')
    cmd('call set_mem_align($ms,36)')
    cmd('set $ms->volatil=%d'%c['vol'])
    if code in (4,5,12):cmd('set $ms->frame_related=1')
    cmd('set $mq=gen_rtx_MEM(QImode,$addr)')
    cmd('call set_mem_align($mq,36)')
    cmd('set $mq->volatil=%d'%c['vol'])
    cmd('set $regv=gen_rtx_REG(SImode,%d)'%c['a'])
    cmd('set $qreg=gen_rtx_REG(QImode,%d)'%c['a'])
    if code in (4,5,12,428,431,432):
        pos=0 if code==431 else 9 if code==432 else 27
        cmd('set $field=gen_rtx_fmt_eee(ZERO_EXTRACT,SImode,$ms,gen_rtx_CONST_INT(VOIDmode,9),gen_rtx_CONST_INT(VOIDmode,%d))'%pos)
        cmd('set $small=gen_rtx_SUBREG(QImode,$field,%d)'%(0 if code==428 else 3))
        if code==5:cmd('set $dst=$small');cmd('set $src=$qreg')
        elif code==12:
            cmd('set $dst=$field')
            cmd('set $src=gen_rtx_fmt_ee(AND,SImode,$regv,gen_rtx_CONST_INT(VOIDmode,511))')
        else:cmd('set $dst=$qreg');cmd('set $src=$small')
    elif code==253:
        cmd('set $sub=gen_rtx_SUBREG(SImode,$mq,0)')
        cmd('set $src=gen_rtx_fmt_ee(AND,SImode,$sub,gen_rtx_CONST_INT(VOIDmode,63))')
        cmd('set $dst=$regv')
    elif code==430:
        cmd('set $dst=$regv')
        cmd('set $src=gen_rtx_fmt_ee(ASHIFTRT,SImode,$ms,gen_rtx_CONST_INT(VOIDmode,27))')
    elif code in (99,100):
        if c['kind']=='alias':cmd('set $srcmem=$ms')
        else:
            cmd('set $sa=gen_rtx_fmt_s(SYMBOL_REF,SImode,(const char*)get_identifier("srcdata")->identifier.id.str)')
            cmd('set $srcmem=gen_rtx_MEM(SImode,$sa)')
        if code==99:
            cmd('set $field=gen_rtx_fmt_eee(ZERO_EXTRACT,SImode,$srcmem,gen_rtx_CONST_INT(VOIDmode,9),gen_rtx_CONST_INT(VOIDmode,27))')
            cmd('set $src=gen_rtx_SUBREG(QImode,$field,3)')
            cmd('set $dst=$mq')
        else:
            cmd('set $src=gen_rtx_fmt_ee(AND,SImode,$srcmem,gen_rtx_CONST_INT(VOIDmode,255))')
            cmd('set $dst=gen_rtx_fmt_eee(ZERO_EXTRACT,SImode,$ms,gen_rtx_CONST_INT(VOIDmode,8),gen_rtx_CONST_INT(VOIDmode,0))')
    else:
        cmd('set $dst=$regv')
        if c['kind']=='reg':cmd('set $src=gen_rtx_REG(SImode,%d)'%c['b'])
        elif c['kind']=='load':cmd('set $src=$ms')
        elif c['kind']=='store':cmd('set $dst=$ms');cmd('set $src=$regv')
        else:
            if c['kind']=='conststore':cmd('set $dst=$ms')
            cmd('set $src=gen_rtx_CONST_INT(VOIDmode,%d)'%c['n'])
    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$dst,$src)')
    if code in (99,100):
        cmd('set $clobber=gen_rtx_fmt_e(CLOBBER,VOIDmode,$regv)')
        cmd('set $pattern=gen_rtx_fmt_E(PARALLEL,VOIDmode,gen_rtvec(2,$pattern,$clobber))')
"""+s[b:]
    s=s.replace("    got=int(v(", "    cmd('set $i->fld[1].rtx=(rtx)0')\n    cmd('set $i->fld[2].rtx=(rtx)0')\n    got=int(v(",1)
    s=s.replace("    cmd('set $out=(FILE*)fopen","    length=int(v('(int)insn_default_length($i)'))\n    cmd('set $out=(FILE*)fopen")
    return s.replace("print('CASE',i,got,int(v('which_alternative')))","print('CASE',i,got,int(v('which_alternative')),length)")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/T['LIB'];require(sha(cc)==CC,'compiler')
    require(sha(ROOT/'manifests/PDP6-GCC-WIDE-ARITH-20261208-V318.json')==PARENT,'parent')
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
                for code in (4,5,12,99,100,115,253,428,430,431,432):
                    obs=next((o for o in r['observations'] if o['status']=='OBSERVED' and o['code']==code),None)
                    if obs:tasks.append((r['profile'],obs,True))
    def execute(t):
        profile,o,negative=t;c=rows[o['index']]
        name='%s-%03d-%s'%(profile,o['index'],'neg' if negative else 'guest')
        d=a.work/name;d.mkdir();r=dict(cell=name,profile=profile,index=o['index'],code=c['code'],negative=negative,status='FAIL')
        try:
            seq=a.work/profile/('seq-%03d.s'%o['index']);require(sha(seq)==o['sequence_sha256'],'sequence identity')
            out=['.text','.globl main','main:',' movem 17,saved_sp'];n=0
            lit=V['lit'];a0,b0=c['a'],c['b'];k=c['kind'];code=c['code']
            for source,data in ((0,0),(1,WORD),(WORD,1),(511,0o525252252525),(0o123456701234,0o252525525252),(256,1<<35),(255,0o777000000000)):
                n+=1
                before=[(0o123456701234+j*0o10203)&WORD for j in range(15)]
                before[b0]=source
                if code==5:before[b0]=source&511
                data_words=[data,WORD^data,source]
                after=before[:];want=data_words[:]
                narrow=code in (4,428,431,432)
                if code==4:after[a0]=data&511
                elif code in (5,12):want[0]=(data&~511)|(before[b0]&511)
                elif code in (99,100):
                    width=9 if code==99 else 8
                    v=data if k=='alias' else source
                    field=(1<<width)-1
                    want[0]=(data&~(field<<(36-width)))|((v&field)<<(36-width))
                    after[a0]=None
                elif code==253:after[a0]=(data>>27)&63
                elif code==428:after[a0]=0
                elif code==430:after[a0]=((data-(1<<36) if data&(1<<35) else data)>>27)&WORD
                elif code==431:after[a0]=(data>>27)&511
                elif code==432:after[a0]=(data>>18)&511
                else:
                    if k=='reg':after[a0]=before[b0]
                    elif k=='load':after[a0]=data
                    elif k=='store':want[0]=before[b0]
                    elif k=='const':after[a0]=c['n']&WORD
                    else:want[0]=c['n']&WORD
                if negative:
                    if after[a0] is None:want[0]^=1
                    else:after[a0]^=1
                out+=[' movei 0,%o'%n,' movem 0,fail_id']
                for j,v in enumerate(data_words):
                    out+=[' move 0,'+lit(v),' movem 0,'+('srcdata' if j==2 else 'bitdata+%o'%j)]
                out+=[' move %o,%s'%(j,lit(b)) for j,b in enumerate(before)]
                out+=[seq.read_text(),' came 17,saved_sp',' jrst failed']
                for j,v in enumerate(after):
                    if v is not None and not (narrow and j==a0):out+=[' came %o,%s'%(j,lit(v)),' jrst failed']
                if narrow:out+=[' andi %o,0777'%a0,' came %o,%s'%(a0,lit(after[a0]&511)),' jrst failed']
                for j,v in enumerate(want):
                    out+=[' move 0,'+('srcdata' if j==2 else 'bitdata+%o'%j),' came 0,'+lit(v),' jrst failed']
                if negative:break
            out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' move 17,saved_sp',' movei 1,1',' popj 17,',
                  '.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1','bitdata: .block 2','srcdata: .block 1']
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
    with (a.work/'progress-v319.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=6) as pool:
        for r in pool.map(execute,tasks):
            results.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if r['status']!='PASS':print(r['cell'],r['status'],r.get('error',''),flush=True)
    require(sha(cc)==CC,'compiler drift')
    counts=Counter(r['status'] for r in results)
    observations=[o for p in profiles for o in p['observations'] if o['status']=='OBSERVED']
    report=dict(schema='gcc-pdp6-memory-roots-v319',parent_sha256=PARENT,cc1_sha256=CC,script_sha256=sha(__file__),rows=rows,profiles=profiles,guests=results,counts=dict(counts),
                printer_cases=len(observations),rejects=sum(o['status']=='REJECT' for p in profiles for o in p['observations']),
                default_length_deltas=sum(o['words']!=o['length'] for o in observations),
                fresh_model_runs=2*counts['PASS'],positive_checks=2*sum(r.get('checks',0) for r in results if not r['negative']),
                negative_runs=2*sum(r['status']=='PASS' and r['negative'] for r in results),
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',dict(counts),report['printer_cases'],report['positive_checks'],report['rejects'],flush=True)


if __name__=='__main__':main()
