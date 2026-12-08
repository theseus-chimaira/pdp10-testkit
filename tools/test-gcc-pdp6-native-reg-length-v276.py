#!/usr/bin/env python3
"""Compare the actual instruction-length attribute and strict printer.
Length counts inline instruction words, not pooled literals or dynamic
loop iterations.  Complete every profile before classifying deviations.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import runpy
import subprocess
ROOT=Path(__file__).resolve().parents[1]
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
sha,load,require=T['sha'],T['load'],T['require']
LIB=T['LIB']
def cases():
    return [dict(code=code,n=n,a=a,b=b)
            for code in (72,73,74,75)
            for n in ((9,) if code<74 else (16,18))
            for a,b in ((0,0),(1,1),(14,14),(0,1),(1,0),(1,14),(14,1))]

def script(arch,bits,rows):
    s=T['script'](arch,bits,rows)
    a=s.index("    cmd('set $a=gen_rtx_REG")
    b=s.index("    cmd('set $i=make_insn_raw",a)
    s=s[:a]+"""    mode='QI' if c['code']<74 else 'HI'
    load=c['code'] in (72,74)
    dst='SI' if load else mode
    src=mode if load else 'SI'
    cmd('set $a=gen_rtx_REG(%smode,%d)'%(dst,c['a']))
    cmd('set $b=gen_rtx_REG(%smode,%d)'%(src,c['b']))
    cmd('set $value=gen_rtx_fmt_Ei(UNSPEC,%smode,gen_rtvec(2,$b,gen_rtx_CONST_INT(VOIDmode,%d)),25)'%(dst,c['n']))
    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$a,$value)')
"""+s[b:]
    s=s.replace("    cmd('set $out=(FILE*)fopen", "    length=int(v('(int)insn_default_length($i)'))\n    cmd('set $out=(FILE*)fopen")
    s=s.replace("print('CASE',i,got,int(v('which_alternative')))","print('CASE',i,got,int(v('which_alternative')),length)")
    return s
def instructions(s):
    out=[]
    for line in s.splitlines():
        line=line.strip()
        if not line or line.endswith(':'):continue
        require(re.match(r'^[A-Za-z][A-Za-z0-9]*\s',line) is not None,'not instruction: '+line)
        out.append(line)
    return out
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--cc1-sha256',required=True)
    ap.add_argument('--prior-work',type=Path)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/LIB;require(sha(cc)==a.cc1_sha256,'compiler')
    rows=cases()
    def task(job):
        arch,bits=job;name='%s-%d'%job;d=a.work/name;d.mkdir()
        (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
        (d/'probe.gdb').write_text(script(arch,bits,rows))
        subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True)
        with (d/'gdb.log').open('xb') as f:subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
        log=(d/'gdb.log').read_text()
        require('DONE %d'%len(rows) in log and 'exited normally' in log,'complete '+name)
        require(sha(d/'seed.s')==sha(d/'plain.s'),'seed')
        results=[];rejected=[]
        for l in log.splitlines():
            if l.startswith('REJECT '):
                rejected.append(list(map(int,l.split()[1:])));continue
            if not l.startswith('CASE '):continue
            i,code,alt,length=map(int,l.split()[1:])
            f=d/('seq-%03d.s'%i);n=len(instructions(f.read_text()))
            if a.prior_work:require(sha(f)==sha(a.prior_work/name/f.name),'printer delta')
            results.append(dict(index=i,code=code,alternative=alt,length=length,emitted=n,sequence_sha256=sha(f)))
        require(sorted([r['index'] for r in results]+[r[0] for r in rejected])==list(range(len(rows))),'case extent')
        print(name,len(results),sum(r['length']!=r['emitted'] for r in results),'deviations',len(rejected),'rejects',flush=True)
        return dict(profile=name,results=results,rejected=rejected,log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s'))
    def collect(job):
        try:return task(job),None
        except Exception as e:return None,dict(profile=str(job),error=str(e))
    with ThreadPoolExecutor(max_workers=4) as ex:done=list(ex.map(collect,[(arch,bits) for arch in ('base','pdp6') for bits in (71,72)]))
    profiles=[r for r,e in done if r];errors=[e for r,e in done if e]
    p=dict(schema='gcc-pdp6-native-reg-length-v276',cc1_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,profiles=profiles,errors=errors,
           cases=sum(len(r['results']) for r in profiles),rejected=sum(len(r['rejected']) for r in profiles),
           deviations=sum(q['length']!=q['emitted'] for r in profiles for q in r['results']),
           source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(p,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',p['cases'],p['deviations'],'deviations',p['rejected'],'rejects',len(errors),'errors')
    if errors or p['deviations']:raise SystemExit(1)
if __name__=='__main__':main()
