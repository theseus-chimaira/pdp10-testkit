#!/usr/bin/env python3
"""Exercise actual simplify_subreg, before any target move lowering.

The oracle is the physical word number and the bit position within
that word.  Record every case, including rejected simplifications,
before reporting defects.  Do not feed out-of-range fields to final.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-spilled-word-fields-r2-v266.py'))
sha,load,require=T['sha'],T['load'],T['require']
ANCHOR='c0ad23e2b9604ddf174f1f2ab6fe7868fa96cb53478ae81bc2ce40e30fb3535b'
PARENT=ROOT/'manifests/PDP6-GCC-MEM-SUBREG-BOUNDED-20261207-V267.json'

def cases():
    rows=[]
    for mode,n in (('QI',9),('HI',18)):
        for pos in range(0,36,n):
            for volatile in (0,1):
                for op in ('change','adjust','replace','offset','automodify'):
                    rows.append(dict(mode=mode,n=n,pos=pos,volatile=volatile,op=op))
    return rows

def script(rows,arch,bits):
    return '''set pagination off
set confirm off
break output_asm_insn
run -quiet -march=%s -mlong-long-%dbit -O2 seed.c -o seed.s
disable 1
python
import gdb
def v(s):return gdb.parse_and_eval(s)
def cmd(s):gdb.execute(s,to_string=True)
def iv(s):return int(v(s))
def shape(var):
    if iv(var)==0:return ['none']
    code=str(v(var+'->code'))
    if code=='SUBREG':
        inner=var+'->fld[0].rtx'
        return ['subreg',iv(var+'->fld[1].rtint'),shape(inner)]
    if code=='ZERO_EXTRACT':
        return ['extract',iv(var+'->fld[1].rtx->fld[0].rtwint'),
                iv(var+'->fld[2].rtx->fld[0].rtwint'),shape(var+'->fld[0].rtx')]
    if code=='MEM':
        return ['mem',str(v(var+'->mode')),iv(var+'->volatil'),shape(var+'->fld[0].rtx')]
    if code=='PLUS':
        return ['plus',shape(var+'->fld[0].rtx'),shape(var+'->fld[1].rtx')]
    if code=='REG':return ['reg',iv(var+'->fld[0].rtuint')]
    if code=='CONST_INT':return ['int',iv(var+'->fld[0].rtwint')]
    return ['unexpected',code]
import json
for i,c in enumerate(%r):
    cmd('set $addr=gen_rtx_CONST_INT(VOIDmode,10240)')
    cmd('set $m=gen_rtx_MEM(SImode,$addr)')
    cmd('set $m->volatil=%%d'%%c['volatile'])
    cmd('set $ext=gen_rtx_fmt_eee(ZERO_EXTRACT,SImode,$m,gen_rtx_CONST_INT(VOIDmode,%%d),gen_rtx_CONST_INT(VOIDmode,%%d))'%%(c['n'],c['pos']))
    cmd('set $field=gen_rtx_SUBREG(%%smode,$ext,%%d)'%%(c['mode'],4-c['n']//9))
    cmd('set $newaddr=gen_rtx_CONST_INT(VOIDmode,10241)')
    op=c['op']
    if op=='change':cmd('set $r=change_address($field,VOIDmode,$newaddr)')
    elif op=='adjust':cmd('set $r=adjust_address_1($field,%%smode,1,0,1)'%%c['mode'])
    elif op=='replace':cmd('set $r=replace_equiv_address_nv($field,$newaddr)')
    elif op=='offset':cmd('set $r=offset_address($field,gen_rtx_CONST_INT(VOIDmode,1),1)')
    else:cmd('set $r=adjust_automodify_address_1($field,%%smode,$newaddr,1,0)'%%c['mode'])
    print('SHAPE',i,json.dumps(shape('$r')))
print('DONE',%d)
end
continue
'''%(arch,bits,rows,len(rows))

def expected(c):
    return ['subreg',4-c['n']//9,['extract',c['n'],c['pos'],
            ['mem','SImode',c['volatile'],['int',10241]]]]

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--cc1-sha256',required=True)
    ap.add_argument('--operation',choices=('change','adjust','replace','offset','automodify'),required=True)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/T['LIB'];require(sha(cc)==a.cc1_sha256 and sha(PARENT)==ANCHOR,'identity')
    rows=[r for r in cases() if r['op']==a.operation]
    def task(job):
        arch,bits=job;name='%s-%d'%job;d=a.work/name;d.mkdir()
        (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
        (d/'probe.gdb').write_text(script(rows,arch,bits))
        subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True)
        with (d/'gdb.log').open('xb') as f:subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
        log=(d/'gdb.log').read_text()
        require('DONE %d'%len(rows) in log and 'exited normally' in log,'complete '+name)
        require(sha(d/'seed.s')==sha(d/'plain.s'),'seed')
        results=[]
        for l in log.splitlines():
            if not l.startswith('SHAPE '):continue
            _,i,s=l.split(' ',2);i=int(i);got=json.loads(s);want=expected(rows[i])
            results.append(dict(index=i,actual=got,expected=want,pass_shape=got==want))
        require([r['index'] for r in results]==list(range(len(rows))),'case extent')
        print(name,len(results),sum(not r['pass_shape'] for r in results),'deviations',flush=True)
        return dict(profile=name,results=results,log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'),seed_sha256=sha(d/'seed.s'))
    def collect(job):
        try:return task(job),None
        except Exception as e:return None,dict(profile=str(job),error=str(e))
    with ThreadPoolExecutor(max_workers=4) as ex:done=list(ex.map(collect,[(arch,bits) for arch in ('base','pdp6') for bits in (71,72)]))
    profiles=[r for r,e in done if r];errors=[e for r,e in done if e]
    p=dict(operation=a.operation,schema='gcc-pdp6-field-address-shape-v268',parent_sha256=ANCHOR,
           cc1_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,profiles=profiles,errors=errors,
           cases=sum(len(r['results']) for r in profiles),
           deviations=sum(not q['pass_shape'] for r in profiles for q in r['results']),
           source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(p,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',p['cases'],p['deviations'],'deviations',len(errors),'errors')
    if errors or p['deviations']:raise SystemExit(1)
if __name__=='__main__':main()
