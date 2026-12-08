#!/usr/bin/env python3
"""Check bounded unsigned bitfield extraction and insertion on v301.

Each recognized printer case has an independent modular word oracle,
including tied ACs and preservation of the untouched storage bits.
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
PARENT='e09b6ed8b18f1e1ec17f6e74299c24d451996127d64ef988accaa93ebb329369'


def cases():
    rows=[]
    fields=[(1,0),(1,35),(6,3),(9,0),(9,27),(16,0),(16,1),
            (16,20),(18,0),(18,18),(20,4),(32,0),(32,4),(35,1),(36,0)]
    for code,mode,insert in ((89,'reg',False),(93,'SI',False),
        (94,'QI',False),(95,'reg',False),(96,'QI',False),
        (97,'SI',False),(101,'reg',True),(102,'QI',True),
        (103,'SI',True),(104,'SI',True),(105,'BLK',True)):
        for width,pos in fields:
            if code==89 and not (width==16 or pos==0):continue
            if code in (93,94) and width!=16:continue
            if code==95 and (width==16 or pos==0):continue
            if code in (96,97) and width==16:continue
            if code in (96,102) and width+pos>9:continue
            if code==103 and (width,pos)!=(32,0):continue
            if code==104 and (width,pos)==(32,0):continue
            # A QI memory field with 16-bit width is an explicit
            # native word sequence pattern, not a C char object.
            for a,b in (((1,1),(1,4),(4,1),(0,4),(4,0)) if mode=='reg'
                         else ((1,4),(14,4))):
                rows.append(dict(code=code,mode=mode,insert=insert,
                                 a=a,b=b,width=width,pos=pos))
    return rows


def script(arch,bits,rows):
    s=T['script'](arch,bits,rows)
    a=s.index("    cmd('set $a=gen_rtx_REG")
    b=s.index("    cmd('set $i=make_insn_raw",a)
    s=s[:a]+"""    cmd('set $a=gen_rtx_REG(SImode,%d)'%c['a'])
    cmd('set $b=gen_rtx_REG(SImode,%d)'%c['b'])
    cmd('set $w=gen_rtx_CONST_INT(VOIDmode,%d)'%c['width'])
    cmd('set $p=gen_rtx_CONST_INT(VOIDmode,%d)'%c['pos'])
    if c['mode']=='reg':
        cmd('set $field=$a' if c['insert'] else 'set $field=$b')
    else:
        cmd('set $addr=gen_rtx_fmt_s(SYMBOL_REF,SImode,(const char*)get_identifier("bitdata")->identifier.id.str)')
        cmd('set $field=gen_rtx_MEM(%smode,$addr)'%c['mode'])
    cmd('set $extract=gen_rtx_fmt_eee(ZERO_EXTRACT,SImode,$field,$w,$p)')
    if c['insert']:cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$extract,$b)')
    else:cmd('set $pattern=gen_rtx_fmt_ee(SET,VOIDmode,$a,$extract)')
"""+s[b:]
    # Detached synthetic instructions have no predecessor history.
    # make_insn_raw does not initialize these links in this GCC.
    s=s.replace("    got=int(v(", "    cmd('set $i->fld[1].rtx=(rtx)0')\n    cmd('set $i->fld[2].rtx=(rtx)0')\n    got=int(v(",1)
    s=s.replace("    cmd('set $out=(FILE*)fopen","    length=int(v('(int)insn_default_length($i)'))\n    cmd('set $out=(FILE*)fopen")
    return s.replace("print('CASE',i,got,int(v('which_alternative')))","print('CASE',i,got,int(v('which_alternative')),length)")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/T['LIB'];require(sha(cc)==CC,'compiler')
    require(sha(ROOT/'manifests/PDP6-GCC-SCALAR-ADDRESS-20261208-V315.json')==PARENT,'parent')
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
                for code in (89,93,94,95,96,97,101,102,103,104,105):
                    obs=next((o for o in r['observations'] if o['status']=='OBSERVED' and o['code']==code),None)
                    if obs:tasks.append((r['profile'],obs,True))
    def execute(t):
        profile,o,negative=t;c=rows[o['index']]
        name='%s-%03d-%s'%(profile,o['index'],'neg' if negative else 'guest')
        d=a.work/name;d.mkdir();r=dict(cell=name,profile=profile,index=o['index'],code=c['code'],negative=negative,status='FAIL')
        try:
            seq=a.work/profile/('seq-%03d.s'%o['index']);require(sha(seq)==o['sequence_sha256'],'sequence identity')
            out=['.text','.globl main','main:',' movem 17,saved_sp'];n=0
            lit=V['lit'];a0,b0=c['a'],c['b']
            shift=36-c['width']-c['pos'];mask=(1<<c['width'])-1
            for source in (0,1,WORD,1<<35,(1<<35)-1,0o525252252525,0o252525525252,HALF):
                n+=1
                before=[(0o123456701234+j*0o10203)&WORD for j in range(15)]
                before[b0]=source
                data=(source^0o654321076543)&WORD
                after=before[:];want=data
                if c['insert']:
                    if c['mode']=='reg':
                        after[a0]=(before[a0]&~(mask<<shift))|((before[b0]&mask)<<shift)
                    else:want=(data&~(mask<<shift))|((before[b0]&mask)<<shift)
                else:
                    value=before[b0] if c['mode']=='reg' else data
                    after[a0]=(value>>shift)&mask
                if negative:after[a0]^=1
                out+=[' movei 0,%o'%n,' movem 0,fail_id',' move 0,'+lit(data),' movem 0,bitdata',
                      ' move 0,'+lit(WORD^data),' movem 0,bitdata+1']
                out+=[' move %o,%s'%(j,lit(b)) for j,b in enumerate(before)]
                out+=[seq.read_text(),' came 17,saved_sp',' jrst failed']
                for j,b in enumerate(after):out+=[' came %o,%s'%(j,lit(b)),' jrst failed']
                out+=[' move 0,bitdata',' came 0,'+lit(want),' jrst failed',
                      ' move 0,bitdata+1',' came 0,'+lit(WORD^data),' jrst failed']
                if negative:break
            out+=[' setzm fail_id',' setz 1,',' popj 17,','failed:',' move 17,saved_sp',' movei 1,1',' popj 17,',
                  '.bss','.globl fail_id','fail_id: .block 1','saved_sp: .block 1','bitdata: .block 2']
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
    with (a.work/'progress-v316.jsonl').open('x') as out,ThreadPoolExecutor(max_workers=6) as pool:
        for r in pool.map(execute,tasks):
            results.append(r);out.write(json.dumps(r,sort_keys=True)+'\n');out.flush()
            if r['status']!='PASS':print(r['cell'],r['status'],r.get('error',''),flush=True)
    require(sha(cc)==CC,'compiler drift')
    counts=Counter(r['status'] for r in results)
    observations=[o for p in profiles for o in p['observations'] if o['status']=='OBSERVED']
    report=dict(schema='gcc-pdp6-bitfield-v316',parent_sha256=PARENT,cc1_sha256=CC,script_sha256=sha(__file__),rows=rows,profiles=profiles,guests=results,counts=dict(counts),
                printer_cases=len(observations),rejects=sum(o['status']=='REJECT' for p in profiles for o in p['observations']),
                default_length_deltas=sum(o['words']!=o['length'] for o in observations),
                fresh_model_runs=2*counts['PASS'],positive_checks=2*sum(r.get('checks',0) for r in results if not r['negative']),
                negative_runs=2*sum(r['status']=='PASS' and r['negative'] for r in results),
                source_complete=False,deployment_ready=False,cost_rebind_complete=False)
    with a.output.open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('RESULT',dict(counts),report['printer_cases'],report['positive_checks'],report['rejects'],flush=True)


if __name__=='__main__':main()
