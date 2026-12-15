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
ROOT=Path.home()/'git/pdp10-testkit'
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
sha,load,require=T['sha'],T['load'],T['require']
LIB=T['LIB']
def cases():
    rows=[]
    for op in ('sign','store'):
        for vol in (0,1):
            for a,p in ((1,4),(4,4),(0,4),(4,0),(0,0),(14,14)):
                for aligned in (0,1) if op=='sign' else (0,):
                    rows.append(dict(code=80 if op=='store' else 78 if aligned else 79,vol=vol,a=a,p=p,shape='reg',start=0,size=0,aligned=aligned))
            for a,p in ((1,14),(14,14),(0,14)):
                for shape in ('slot','stack','indirect','preinc'):
                    rows.append(dict(code=80 if op=='store' else 78 if shape=='stack' else 79,vol=vol,a=a,p=15 if shape=='stack' else p,shape=shape,start=0,size=0,aligned=0))
            for a in (0,1,14):
                for size,starts in ((1,(0,20,35)),(16,(2,20)),(18,(0,18))):
                    for start in starts:
                        rows.append(dict(code=80 if op=='store' else 78 if start==0 else 79,vol=vol,a=a,p=0,shape='constant',start=start,size=size,aligned=0))
                rows.append(dict(code=80 if op=='store' else 78,vol=vol,a=a,p=0,shape='direct',start=0,size=0,aligned=0))
    return rows

def script(arch,bits,rows,opt,pattern_names=False):
    # The historical case codes classify the oracle's operations.
    # Current GCC instruction numbers are generated, not a stable ABI.
    # Keep the old script form for the archived comparison consumers.
    s=T['script'](arch,bits,rows).replace('-O2','-'+opt)
    a=s.index("    if c['shape']=='slot':")
    b=s.index("    cmd('set $m=gen_rtx_MEM",a)
    s=s[:a]+'''    if c['shape'] in ('slot','stack'):
        cmd('set $addr=plus_constant_wide($addr,%d)'%(-1 if c['shape']=='stack' else 1))
    elif c['shape'] in ('constant','direct'):
        cmd('set $sym=gen_rtx_fmt_s(SYMBOL_REF,SImode,(const char*)get_identifier("bitdata")->identifier.id.str)')
        if c['shape']=='direct':cmd('set $addr=$sym')
        else:cmd('set $addr=plus_constant_wide($sym,%d)'%(((36-c['start']-c['size'])<<30)|(c['size']<<24)))
'''+s[b:]
    s=s.replace("    cmd('set $m=gen_rtx_MEM(HImode,$addr)')",
                """    if c['shape']=='indirect':cmd('set $addr=gen_rtx_MEM(SImode,$addr)')
    if c['shape']=='preinc':cmd('set $addr=gen_rtx_fmt_e(PRE_INC,SImode,$addr)')
    if c['aligned']:
        cmd('set $addr=copy_rtx($addr)')
        old_align=int(v('cfun->emit->regno_pointer_align[%d]'%c['p']))
        old_flag=int(v('$addr->frame_related'))
        cmd('set $addr->frame_related=1')
        cmd('set cfun->emit->regno_pointer_align[%d]=36'%c['p'])
    cmd('set $m=gen_rtx_MEM(HImode,$addr)')""")
    s=s.replace("'HI' if c['code']==76 else 'SI'","'HI' if c['code']==80 else 'SI'")
    s=s.replace("    if c['code']==77:cmd('set $m=gen_rtx_fmt_e(ZERO_EXTEND,SImode,$m)')",
                "    if c['code']!=80:cmd('set $m=gen_rtx_fmt_e(SIGN_EXTEND,SImode,$m)')")
    s=s.replace("    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$a,$m)')",
                "    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$m,$a)' if c['code']==80 else 'set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$a,$m)')")
    s=s.replace("    if got!=c['code']:", """    if c['aligned'] and got!=c['code']:
        cmd('set cfun->emit->regno_pointer_align[%d]=%d'%(c['p'],old_align))
        cmd('set $addr->frame_related=%d'%old_flag)
    if got!=c['code']:""")
    s=s.replace("    if not ok:", """    if c['aligned'] and not ok:
        cmd('set cfun->emit->regno_pointer_align[%d]=%d'%(c['p'],old_align))
        cmd('set $addr->frame_related=%d'%old_flag)
    if not ok:""")
    s=s.replace("    print('CASE',i,got,int(v('which_alternative')))", """    if c['aligned']:
        cmd('set cfun->emit->regno_pointer_align[%d]=%d'%(c['p'],old_align))
        cmd('set $addr->frame_related=%d'%old_flag)
    print('CASE',i,got,int(v('which_alternative')))""")
    s=s.replace("    cmd('set $out=(FILE*)fopen", "    length=int(v('(int)insn_default_length($i)'))\n    cmd('set $out=(FILE*)fopen")
    s=s.replace("print('CASE',i,got,int(v('which_alternative')))","print('CASE',i,got,int(v('which_alternative')),length)")
    if pattern_names:
        assert s.count("got!=c['code']")==2
        predicate = ("(got < 0 or v('insn_data[%d].name'%got).string() != "
                     "{78:'*sloadhi_1',79:'*sloadhi_2',80:'storehi'}[c['code']])")
        s=s.replace("got!=c['code']",predicate)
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
    ap.add_argument('--opt',choices=('O2','Os'),required=True)
    ap.add_argument('--prior-work',type=Path)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/LIB;require(sha(cc)==a.cc1_sha256,'compiler')
    rows=cases()
    def task(job):
        arch,bits=job;name='%s-%d'%job;d=a.work/name;d.mkdir()
        (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
        (d/'probe.gdb').write_text(script(arch,bits,rows,a.opt,pattern_names=True))
        subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-'+a.opt,'seed.c','-o','plain.s'],cwd=d,check=True)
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
    p=dict(schema='gcc-pdp6-signed-storehi-length-v680',cc1_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,profiles=profiles,errors=errors,
           cases=sum(len(r['results']) for r in profiles),rejected=sum(len(r['rejected']) for r in profiles),
           deviations=sum(q['length']!=q['emitted'] for r in profiles for q in r['results']),
           source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(p,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',p['cases'],p['deviations'],'deviations',p['rejected'],'rejects',len(errors),'errors')
    if errors or p['deviations'] or p['rejected'] or p['cases'] != 4*len(rows):
        raise SystemExit(1)
if __name__=='__main__':main()
