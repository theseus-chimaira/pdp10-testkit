#!/usr/bin/env python3
"""Verify all pre-KI doubleword move alternatives and unused-word lengths."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
T = runpy.run_path(str(ROOT / 'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
LIB = T['LIB']
OLD = 'f2eab81f6947cc01a2635563ace803b16dfc9b06bbfaadc67f010ae13ad50b46'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def cases():
    rows = []
    for dst in (2,4,10):
        for src in (dst,dst-1,dst+1,12):
            for dead in range(4):
                rows.append(dict(code=125,alt=0,dst=dst,src=src,shape='reg',dead=dead,vol=0))
        for src in (dst,dst+1,12):
            for dead in range(4):
                for vol in (0,1):
                    rows.append(dict(code=125,alt=0,dst=dst,src=src,shape='load',dead=dead,vol=vol))
        for alt,value in ((1,0),(2,1),(2,0o777777),(3,-1),(3,-0o777777),(4,0o123456701234)):
            for dead in range(4):
                rows.append(dict(code=125,alt=alt,dst=dst,src=value,shape='const',dead=dead,vol=0))
        for alt,value in ((5,0),(6,12)):
            for vol in (0,1):
                rows.append(dict(code=125,alt=alt,dst=dst,src=value,shape='store',dead=0,vol=vol))
    return rows


def expected(c,bits):
    alt=c['alt']
    dead=0 if c['vol'] else c['dead']
    if dead==3:return 0
    if alt==0:
        if dead:return 1
        return 0 if c['shape']=='reg' and c['dst']==c['src'] else 2
    if alt==1:return 1
    if alt==3 and bits==71:
        return (5,4,1)[dead]
    if alt in (2,3,4):return 1 if dead else 2
    return 2


def script(arch,bits,rows):
    s=T['script'](arch,bits,rows)
    a=s.index("    cmd('set $a=gen_rtx_REG")
    b=s.index("    cmd('set $i=make_insn_raw",a)
    s=s[:a]+"""    cmd('set $a=gen_rtx_REG(DImode,%d)'%c['dst'])
    if c['shape']=='store':
        cmd('set $addr=gen_rtx_REG(SImode,%d)'%c['dst'])
        cmd('set $a=gen_rtx_MEM(DImode,$addr)')
        cmd('set $a->volatil=%d'%c['vol'])
    if c['shape']=='load':
        cmd('set $addr=gen_rtx_REG(SImode,%d)'%c['src'])
        cmd('set $src=gen_rtx_MEM(DImode,$addr)')
        cmd('set $src->volatil=%d'%c['vol'])
    elif c['shape']=='reg' or c['alt']==6:
        cmd('set $src=gen_rtx_REG(DImode,%d)'%c['src'])
    else:
        cmd('set $src=gen_rtx_CONST_INT(VOIDmode,%d)'%c['src'])
    cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$a,$src)')
"""+s[b:]
    s=s.replace("    got=int(v('(int)recog", """    for word in (0,1):
        if c['dead'] & (1<<word):
            cmd('set $dead=gen_rtx_REG(SImode,%d)'%(c['dst']+word))
            cmd('set $i->fld[6].rtx=gen_rtx_fmt_ee(EXPR_LIST,(enum machine_mode)REG_UNUSED,$dead,$i->fld[6].rtx)')
    got=int(v('(int)recog""")
    s=s.replace("    cmd('set $out=(FILE*)fopen","    length=int(v('(int)insn_default_length($i)'))\n    cmd('set $out=(FILE*)fopen")
    s=s.replace("print('CASE',i,got,int(v('which_alternative')))","print('CASE',i,got,int(v('which_alternative')),length)")
    return s


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix','new-prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--cc1-sha256',required=True)
    a=p.parse_args()
    a.work.mkdir()
    require(sha(a.old_prefix/LIB)==OLD and sha(a.new_prefix/LIB)==a.cc1_sha256,'compiler identity')
    rows=cases()
    env=dict(os.environ,TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    for k in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH','SIMH_PDP6'):env.pop(k,None)

    def task(profile):
        arch,bits=profile
        name='%s-%d'%profile
        r=dict(profile=name,status='FAIL')
        try:
            outputs=[]
            for tag,prefix in (('old',a.old_prefix),('new',a.new_prefix)):
                d=a.work/name/tag
                d.mkdir(parents=True)
                (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
                (d/'probe.gdb').write_text(script(arch,bits,rows))
                with (d/'gdb.log').open('wb') as log:
                    subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',prefix/LIB],cwd=d,
                                   env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
                log=(d/'gdb.log').read_text()
                require('exited normally' in log and 'DONE %d\n'%len(rows) in log,'probe incomplete')
                got=[list(map(int,l.split()[1:])) for l in log.splitlines() if l.startswith('CASE ')]
                require(len(got)==len(rows),'rejected case: '+str([l for l in log.splitlines() if l.startswith('REJECT ')]))
                seq=[]
                for i,c in enumerate(rows):
                    n=expected(c,bits)
                    prev=(2,1,2,7,2,2,2)[c['alt']]
                    require(got[i]==[i,125,c['alt'],prev if tag=='old' else n],'length: '+str((c,got[i],n)))
                    x=(d/('seq-%03d.s'%i)).read_bytes()
                    require(len([l for l in x.splitlines() if l.strip()])==n,'emitted length: '+str(c))
                    seq.append(x)
                outputs.append((seq,sha(d/'seed.s')))
            require(outputs[0]==outputs[1],'printer output changed')
            r.update(status='PASS',cases=len(rows),sequence_hashes=[hashlib.sha256(x).hexdigest() for x in outputs[0][0]])
        except Exception as exc:r['error']=str(exc)
        print(name,r['status'],r.get('error',''),flush=True)
        return r

    jobs=[(arch,bits) for arch in ('base','pdp6') for bits in (71,72)]
    with ThreadPoolExecutor(max_workers=4) as pool:results=list(pool.map(task,jobs))
    report=dict(schema='gcc-pdp6-movdi-length-v286',cc1_sha256=a.cc1_sha256,old_cc1_sha256=OLD,script_sha256=sha(__file__),profiles=results,cases=sum(r.get('cases',0) for r in results))
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    require(all(r['status']=='PASS' for r in results),'failed profiles retained')
    print('PASS',report['cases'],'cases per compiler')


if __name__=='__main__':main()
