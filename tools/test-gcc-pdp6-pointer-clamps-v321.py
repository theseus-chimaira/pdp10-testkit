#!/usr/bin/env python3
"""Check bounded ADJBP, pointer shift fusion and late clamp peepholes.

Invoke the actual traditional peephole matcher on a detached two-insn
chain and extract the rewritten operands. No hand-coded printer template.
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
PARENT='135647b6f4c0f2046ec9fa75bbb186094079457f541f26a18f2081bacd2df2a8'


def cases():
    rows=[]
    for a,b,kind in ((1,1,'reg'),(4,1,'reg'),(14,1,'mem')):
        for n in (-19,-7,-2,2,7,19):
            rows.append(dict(code=363,a=a,b=b,kind=kind,n=n,p=0))
    for code in (418,420):
        for a in (0,1,14):
            for n,p in ((1,3),(3,1),(4,9),(9,4),(1,18),(18,1)):
                rows.append(dict(code=code,a=a,b=a,kind='reg',n=n,p=p))
    for code in (613,614,615,616):
        for a in (0,1,14):
            for n in (-2,-1,0,1,2):
                rows.append(dict(code=code,a=a,b=a,kind='mem',n=n,p=0))
    return rows


def script(arch,bits,rows):
    s=T['script'](arch,bits,rows)
    a=s.index("    cmd('set $a=gen_rtx_REG")
    b=s.index("    cmd('set $out=(FILE*)fopen",a)
    s=s[:a]+"""    code=c['code']
    cmd('set $a=gen_rtx_REG(SImode,%d)'%c['a'])
    cmd('set $b=gen_rtx_REG(SImode,%d)'%c['b'])
    cmd('set $addr=gen_rtx_fmt_s(SYMBOL_REF,SImode,(const char*)get_identifier("bitdata")->identifier.id.str)')
    cmd('set $mem=gen_rtx_MEM(SImode,$addr)')
    cmd('set $n=gen_rtx_CONST_INT(VOIDmode,%d)'%c['n'])
    if code==363:
        if c['kind']=='mem':cmd('set $b=$mem')
        cmd('set $src=gen_rtx_fmt_Ei(UNSPEC,SImode,gen_rtvec(2,$b,$n),1)')
    elif code==418:
        cmd('set $p=gen_rtx_CONST_INT(VOIDmode,%d)'%c['p'])
        cmd('set $left=gen_rtx_fmt_ee(ASHIFT,SImode,$b,$n)')
        cmd('set $src=gen_rtx_fmt_Ei(UNSPEC,SImode,gen_rtvec(2,$left,$p),6)')
    elif code==420:
        cmd('set $p=gen_rtx_CONST_INT(VOIDmode,%d)'%c['p'])
        cmd('set $left=gen_rtx_fmt_Ei(UNSPEC,SImode,gen_rtvec(2,$b,$n),5)')
        cmd('set $src=gen_rtx_fmt_ee(ASHIFTRT,SImode,$left,$p)')
    else:
        cmd('set $delta=gen_rtx_CONST_INT(VOIDmode,%d)'%(1 if code in (613,615) else -1))
        cmd('set $sum=gen_rtx_fmt_ee(PLUS,SImode,$mem,$delta)')
        cmd('set $store=gen_rtx_fmt_ee(SET,VOIDmode,$mem,$sum)')
        cmd('set $copy=gen_rtx_fmt_ee(SET,VOIDmode,$a,$sum)')
        cmd('set $first=gen_rtx_fmt_E(PARALLEL,VOIDmode,gen_rtvec(2,$store,$copy))')
        cmd('set $src=gen_rtx_fmt_ee(%s,SImode,$a,$n)'%('SMIN' if code in (613,614) else 'SMAX'))
    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$a,$src)')
    if code>=613:
        cmd('set $i=make_insn_raw($first)')
        cmd('set $second=make_insn_raw($pattern)')
        cmd('set $end=make_insn_raw(gen_rtx_fmt_ee(SET,VOIDmode,$a,$a))')
        cmd('set $i->fld[1].rtx=(rtx)0');cmd('set $i->fld[2].rtx=$second')
        cmd('set $second->fld[1].rtx=$i');cmd('set $second->fld[2].rtx=$end')
        cmd('set $end->fld[1].rtx=$second');cmd('set $end->fld[2].rtx=(rtx)0')
        cmd('set $next=peephole($i)')
        got=int(v('$i->fld[4].rtint'))
        if got!=code:
            print('REJECT',i,got);continue
        if not int(v('$second->volatil')) or int(v('$i->fld[2].rtx'))!=int(v('$end')):
            raise RuntimeError('peephole chain not rewritten')
        cmd('call extract_insn($i)')
        cmd('set which_alternative=0')
        length=2
    else:
        cmd('set $i=make_insn_raw($pattern)')
        cmd('set $i->fld[1].rtx=(rtx)0');cmd('set $i->fld[2].rtx=(rtx)0')
        got=int(v('(int)recog($pattern,$i,(int*)0)'))
        if got!=code:print('REJECT',i,got);continue
        cmd('call extract_insn($i)')
        if not int(v('(int)constrain_operands(1)')):print('REJECT',i,got);continue
        length=int(v('(int)insn_default_length($i)'))
"""+s[b:]
    return s.replace("print('CASE',i,got,int(v('which_alternative')))","print('CASE',i,got,int(v('which_alternative')),length)")


def pointer(size,pos,address):
    return (pos<<30)|(size<<24)|address


def advance(w,n):
    # Canonical local pointer positions, using byte ordinal arithmetic.
    size=(w>>24)&63;p=w>>30;per=36//size
    slot=(36-p)//size-1
    delta,slot=divmod(slot+n,per)
    # IBP increments the low 30 bits at a word boundary. In particular
    # a raw positive address wrap carries into the index field. The
    # backwards emulation adjusts only Y, as the existing raw local
    # pointer oracle specifies. This is not a C out-of-object test.
    if n>0:
        return ((36-(slot+1)*size)<<30)|(((w&((1<<30)-1))+delta)&((1<<30)-1))
    return pointer(size,36-(slot+1)*size,((w&HALF)+delta)&HALF)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/T['LIB'];require(sha(cc)==CC,'compiler')
    require(sha(ROOT/'manifests/PDP6-GCC-MEMORY-ROOTS-20261208-V319.json')==PARENT,'parent')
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
                for code in (363,418,420,613,614,615,616):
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
            if code==363:
                vectors=[pointer(size,36-(slot+1)*size,y)
                         for size in (1,6,7,8,9,16,18,36)
                         for slot in sorted({0,36//size-1})
                         for y in (0,0o24000,HALF)]
            elif code in (418,420):
                vectors=[x&WORD for x in (-123,-7,-1,0,1,7,123)]
            else:vectors=[x&WORD for x in (-(1<<35),-7,-2,-1,0,1,2,7,(1<<35)-1)]
            for source in vectors:
                n+=1
                before=[(0o123456701234+j*0o10203)&WORD for j in range(15)]
                before[b0]=source
                data=source if k=='mem' else 0o123456701234
                after=before[:];want=data
                if code==363:after[a0]=advance(source,c['n'])
                elif code in (418,420):
                    v=source-(1<<36) if source&(1<<35) else source
                    after[a0]=((v<<c['n'])>>c['p'])&WORD
                else:
                    want=(source+(1 if code in (613,615) else -1))&WORD
                    v=want-(1<<36) if want&(1<<35) else want
                    after[a0]=(min(v,c['n']) if code in (613,614) else max(v,c['n']))&WORD
                if negative:after[a0]^=1
                out+=[' movei 0,%o'%n,' movem 0,fail_id',' move 0,'+lit(data),' movem 0,bitdata']
                out+=[' move %o,%s'%(j,lit(b)) for j,b in enumerate(before)]
                out+=[seq.read_text(),' came 17,saved_sp',' jrst failed']
                for j,b in enumerate(after):out+=[' came %o,%s'%(j,lit(b)),' jrst failed']
                out+=[' move 0,bitdata',' came 0,'+lit(want),' jrst failed']
                if negative:break
            out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' move 17,saved_sp',' movei 1,1',' popj 17,',
                  '.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1','bitdata: .block 1']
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
    with (a.work/'progress-v321.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=6) as pool:
        for r in pool.map(execute,tasks):
            results.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if r['status']!='PASS':print(r['cell'],r['status'],r.get('error',''),flush=True)
    require(sha(cc)==CC,'compiler drift')
    counts=Counter(r['status'] for r in results)
    observations=[o for p in profiles for o in p['observations'] if o['status']=='OBSERVED']
    report=dict(schema='gcc-pdp6-pointer-clamps-v321',parent_sha256=PARENT,cc1_sha256=CC,script_sha256=sha(__file__),rows=rows,profiles=profiles,guests=results,counts=dict(counts),
                printer_cases=len(observations),rejects=sum(o['status']=='REJECT' for p in profiles for o in p['observations']),
                default_length_deltas=sum(o['words']!=o['length'] for o in observations),
                fresh_model_runs=2*counts['PASS'],positive_checks=2*sum(r.get('checks',0) for r in results if not r['negative']),
                negative_runs=2*sum(r['status']=='PASS' and r['negative'] for r in results),
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',dict(counts),report['printer_cases'],report['positive_checks'],report['rejects'],flush=True)


if __name__=='__main__':main()
