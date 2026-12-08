#!/usr/bin/env python3
"""Check bounded wide arithmetic on frozen v301.

Use actual recognized RTL and independent native71/raw72 word
oracles. Check non-clobbered ACs, SP and memory. Keep each case
independent so a failed sequence does not suppress other results.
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
PARENT='3c528ff9f1fcca833e510f1a473c50e7f101a0179772aac5914d57b6968473a2'


def cases():
    rows=[]
    for code,bits in ((154,71),(162,71),(163,72)):
        for a,b,c in ((1,1,7),(4,1,7),(7,7,1),(4,4,4)):
            rows.append(dict(code=code,bits=bits,a=a,b=b,c=c,kind='reg',n=0))
        for a,b in ((1,1),(4,1)):
            rows.append(dict(code=code,bits=bits,a=a,b=b,c=7,kind='mem',n=0))
        if code==154:
            for n in (1,-1,262143,-262143):
                rows.append(dict(code=code,bits=bits,a=1,b=1,c=7,kind='const',n=n))
    for a,b,c in ((1,4,7),(11,1,4),(1,4,4)):
        rows.append(dict(code=178,bits=72,a=a,b=b,c=c,kind='reg',n=0,scratch=9))
    for n in (0,1,2,17,18,19,34,35,36,37,69,70):
        for code in (227,237):
            rows.append(dict(code=code,bits=71,a=1,b=1,c=7,kind='const',n=n))
    for code in (227,237):
        rows.append(dict(code=code,bits=71,a=4,b=4,c=7,kind='reg',n=0))
    for a,b in ((1,1),(1,2),(2,1),(4,7),(7,4)):
        rows.append(dict(code=241,bits=72,a=a,b=b,c=7,kind='reg',n=71))
    for kind,n in (('reg',0),('const',1),('const',2),('const',-1),('const',-7),('const',262144)):
        for bits in (71,72):
            rows.append(dict(code=183,bits=bits,a=1,b=1,c=7,kind=kind,n=n))
    return rows


def script(arch,bits,rows):
    s=T['script'](arch,bits,rows)
    a=s.index("    cmd('set $a=gen_rtx_REG")
    b=s.index("    cmd('set $i=make_insn_raw",a)
    s=s[:a]+"""    if c['bits']!=%d or (c['code']==183 and %r!='pdp6'):continue
    code=c['code']
    cmd('set $a=gen_rtx_REG(DImode,%%d)'%%c['a'])
    cmd('set $b=gen_rtx_REG(DImode,%%d)'%%c['b'])
    if code in (154,162,163,178):
        if c['kind']=='reg':
            cmd('set $v=gen_rtx_REG(DImode,%%d)'%%c['c'])
        elif c['kind']=='const':
            cmd('set $v=gen_rtx_CONST_INT(VOIDmode,%%d)'%%c['n'])
        else:
            cmd('set $addr=gen_rtx_fmt_s(SYMBOL_REF,SImode,(const char*)get_identifier("bitdata")->identifier.id.str)')
            cmd('set $v=gen_rtx_MEM(DImode,$addr)')
        cmd('set $src=gen_rtx_fmt_ee(%%s,DImode,$b,$v)'%%('PLUS' if code==154 else 'MULT' if code==178 else 'MINUS'))
        cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$a,$src)')
        if code==178:
            cmd('set $scratch=gen_rtx_REG(DImode,%%d)'%%c['scratch'])
            cmd('set $clobber=gen_rtx_fmt_e(CLOBBER,VOIDmode,$scratch)')
            cmd('set $pattern=gen_rtx_fmt_E(PARALLEL,VOIDmode,gen_rtvec(2,$pattern,$clobber))')
    elif code==183:
        cmd('set $lhs=gen_rtx_REG(SImode,%%d)'%%c['a'])
        if c['kind']=='reg':cmd('set $rhs=gen_rtx_REG(SImode,%%d)'%%c['c'])
        else:cmd('set $rhs=gen_rtx_CONST_INT(VOIDmode,%%d)'%%c['n'])
        cmd('set $q=gen_rtx_SUBREG(SImode,$a,0)')
        cmd('set $r=gen_rtx_SUBREG(SImode,$a,4)')
        cmd('set $div=gen_rtx_fmt_ee(DIV,SImode,$lhs,$rhs)')
        cmd('set $mod=gen_rtx_fmt_ee(MOD,SImode,$lhs,$rhs)')
        cmd('set $q=gen_rtx_fmt_ee(SET,VOIDmode,$q,$div)')
        cmd('set $r=gen_rtx_fmt_ee(SET,VOIDmode,$r,$mod)')
        cmd('set $pattern=gen_rtx_fmt_E(PARALLEL,VOIDmode,gen_rtvec(2,$q,$r))')
    else:
        if c['kind']=='reg' and code!=241:
            cmd('set $v=gen_rtx_REG(SImode,%%d)'%%c['c'])
        else:
            cmd('set $v=gen_rtx_CONST_INT(VOIDmode,%%d)'%%(-c['n'] if code==227 else c['n']))
        if code==227:cmd('set $v=gen_rtx_fmt_e(NEG,SImode,$v)')
        cmd('set $src=gen_rtx_fmt_ee(%%s,DImode,$b,$v)'%%('LSHIFTRT' if code==227 else 'ASHIFT' if code==237 else 'ASHIFTRT'))
        cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$a,$src)')
"""%(bits,arch)+s[b:]
    s=s.replace("    got=int(v(", "    cmd('set $i->fld[1].rtx=(rtx)0')\n    cmd('set $i->fld[2].rtx=(rtx)0')\n    got=int(v(",1)
    s=s.replace("    cmd('set $out=(FILE*)fopen","    length=int(v('(int)insn_default_length($i)'))\n    cmd('set $out=(FILE*)fopen")
    return s.replace("print('CASE',i,got,int(v('which_alternative')))","print('CASE',i,got,int(v('which_alternative')),length)")


def pair(n,bits):
    n&=(1<<bits)-1
    if bits==72:return [n>>36,n&WORD]
    hi,lo=divmod(n,1<<35)
    return [hi,lo|(hi&(1<<35))]


def value(words,bits):
    return (words[0]<<(36 if bits==72 else 35))|(words[1]&((1<<(36 if bits==72 else 35))-1))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/T['LIB'];require(sha(cc)==CC,'compiler')
    require(sha(ROOT/'manifests/PDP6-GCC-WORD-TRANSFERS-20261208-V317.json')==PARENT,'parent')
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
            require(sorted(x['index'] for x in r['observations'])==[i for i,c in enumerate(rows) if c['bits']==bits and (c['code']!=183 or arch=='pdp6')],'case extent')
            r.update(status='PASS',log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'))
        except Exception as e:r['error']=str(e)
        return r
    with ThreadPoolExecutor(max_workers=4) as pool:
        for r in pool.map(profile,[(arch,bits) for arch in ('base','pdp6') for bits in (71,72)]):
            profiles.append(r);print(r['profile'],r['status'],Counter(o['status'] for o in r['observations']),r.get('error',''),flush=True)
            if r['status']=='PASS' and r['profile'].startswith('pdp6-'):
                for o in r['observations']:
                    if o['status']=='OBSERVED':tasks.append((r['profile'],o,False))
                for code in (154,162,163,178,183,227,237,241):
                    obs=next((o for o in r['observations'] if o['status']=='OBSERVED' and o['code']==code),None)
                    if obs:tasks.append((r['profile'],obs,True))
    def execute(t):
        profile,o,negative=t;c=rows[o['index']]
        name='%s-%03d-%s'%(profile,o['index'],'neg' if negative else 'guest')
        d=a.work/name;d.mkdir();r=dict(cell=name,profile=profile,index=o['index'],code=c['code'],negative=negative,status='FAIL')
        try:
            seq=a.work/profile/('seq-%03d.s'%o['index']);require(sha(seq)==o['sequence_sha256'],'sequence identity')
            out=['.text','.globl main','main:',' movem 17,saved_sp'];n=0
            lit=V['lit'];a0,b0,c0=c['a'],c['b'],c['c'];k=c['kind'];code=c['code'];bits=c['bits']
            sign=1<<(bits-1);mask=(1<<bits)-1
            vals=(0,1,2,(1<<35)-1,1<<35,(1<<36)-1,sign-1,sign,sign+1,mask)
            vectors=[(v,u) for v,u in zip(vals,reversed(vals))]
            vectors.extend([((1<<35)-1,1),(1<<35,1),(0,1),(mask,mask)])
            if code in (227,237):
                vectors=[(v,count) for v in vals for count in ((0,1,17,35,36,70) if k=='reg' else (c['n'],))]
            elif code==183:
                vectors=[(v,u) for v in (0,1,-1,7,-7,(1<<35)-1,-(1<<35))
                         for u in ((1,2,-1,-7,262144) if k=='reg' else (c['n'],))
                         if not (v==-(1<<35) and u==-1)]
            for source,other in vectors:
                n+=1
                before=[(0o123456701234+j*0o10203)&WORD for j in range(15)]
                data=pair(other,bits)+[WORD^source&WORD]
                before[b0:b0+2]=pair(source,bits)
                if code in (154,162,163,178) and k=='reg':before[c0:c0+2]=pair(other,bits)
                if code in (227,237) and k=='reg':before[c0]=(-other if code==227 else other)&WORD
                if code==183:
                    before[a0]=source&WORD
                    if k=='reg':before[c0]=other&WORD
                after=before[:]
                if code in (154,162,163,178):
                    left=value(before[b0:b0+2],bits)
                    right=value(before[c0:c0+2],bits) if k=='reg' else value(data[:2],bits) if k=='mem' else c['n']
                    result=left+right if code==154 else left*right if code==178 else left-right
                    after[a0:a0+2]=pair(result,bits)
                    if code==178:after[c['scratch']:c['scratch']+2]=[None,None]
                elif code==183:
                    q=abs(source)//abs(other)
                    if (source<0)!=(other<0):q=-q
                    after[a0:a0+2]=[q&WORD,(source-q*other)&WORD]
                else:
                    v=value(before[b0:b0+2],bits)
                    result=v>>other if code==227 else v<<other if code==237 else -1 if v&sign else 0
                    after[a0:a0+2]=pair(result,bits)
                if negative:after[a0]^=1
                out+=[' movei 0,%o'%n,' movem 0,fail_id']
                for j,v in enumerate(data):
                    out+=[' move 0,'+lit(v),' movem 0,bitdata+%o'%j]
                out+=[' move %o,%s'%(j,lit(b)) for j,b in enumerate(before)]
                out+=[seq.read_text(),' came 17,saved_sp',' jrst failed']
                for j,b in enumerate(after):
                    if b is not None:out+=[' came %o,%s'%(j,lit(b)),' jrst failed']
                for j,v in enumerate(data):
                    out+=[' move 0,bitdata+%o'%j,' came 0,'+lit(v),' jrst failed']
                if negative:break
            out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' move 17,saved_sp',' movei 1,1',' popj 17,',
                  '.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1','bitdata: .block 3']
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
    with (a.work/'progress-v318.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=6) as pool:
        for r in pool.map(execute,tasks):
            results.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if r['status']!='PASS':print(r['cell'],r['status'],r.get('error',''),flush=True)
    require(sha(cc)==CC,'compiler drift')
    counts=Counter(r['status'] for r in results)
    observations=[o for p in profiles for o in p['observations'] if o['status']=='OBSERVED']
    report=dict(schema='gcc-pdp6-wide-arith-v318',parent_sha256=PARENT,cc1_sha256=CC,script_sha256=sha(__file__),rows=rows,profiles=profiles,guests=results,counts=dict(counts),
                printer_cases=len(observations),rejects=sum(o['status']=='REJECT' for p in profiles for o in p['observations']),
                default_length_deltas=sum(o['words']!=o['length'] for o in observations),
                fresh_model_runs=2*counts['PASS'],positive_checks=2*sum(r.get('checks',0) for r in results if not r['negative']),
                negative_runs=2*sum(r['status']=='PASS' and r['negative'] for r in results),
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',dict(counts),report['printer_cases'],report['positive_checks'],report['rejects'],flush=True)


if __name__=='__main__':main()
