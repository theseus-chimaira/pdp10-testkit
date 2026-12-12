#!/usr/bin/env python3
"""Check word-addressed MEM/SUBREG positions and C-unit alias metadata.

Exercise actual optimizer helpers at a final printer breakpoint without
emitting any replacement instruction. The independent oracle uses
physical word coordinates and 9-bit fields; it does not call compiler
offset helpers. Run the same matrix on both ABIs and CPU selectors.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-mem-lowpart-shape-v267.py'))
sha,require=T['sha'],T['require']
SIZES={'QI':1,'HI':2,'SI':4,'DI':8}

def cases():
    rows=[]
    for src in ('SI','DI'):
        for dst in ('QI','HI','SI'):
            if SIZES[dst]>=SIZES[src]:continue
            for addr in ('direct','negative','positive','zero'):
                for fun in ('gen_lowpart','gen_lowpart_if_possible','gen_lowpart_for_combine','simplify_subreg'):
                    offsets=range(0,SIZES[src]-SIZES[dst]+1,SIZES[dst]) if fun=='simplify_subreg' else (SIZES[src]-SIZES[dst],)
                    for off in offsets:
                        rows.append(dict(src=src,dst=dst,addr=addr,fun=fun,offset=off,volatile=0))
                    if fun!='simplify_subreg':
                        rows.append(dict(src=src,dst=dst,addr=addr,fun=fun,offset=SIZES[src]-SIZES[dst],volatile=1))
    return rows

def script(rows,arch,bits):
    # Reuse the established shape walker, extending only the MEM metadata
    # and CLOBBER observations needed for this regression.
    old=T['script']([],arch,bits)
    a=old.index('def shape(var):');b=old.index('import json\n',a)
    walk=old[a:b].replace("    if code=='MEM':\n        return ['mem',str(v(var+'->mode')),iv(var+'->volatil'),shape(var+'->fld[0].rtx')]",
        """    if code=='MEM':
        attrs=var+'->fld[1].rtmem'
        offset=iv(attrs+'->offset->fld[0].rtwint') if iv(attrs) and iv(attrs+'->offset') else None
        size=iv(attrs+'->size->fld[0].rtwint') if iv(attrs) and iv(attrs+'->size') else None
        align=iv(attrs+'->align') if iv(attrs) else None
        return ['mem',str(v(var+'->mode')),iv(var+'->volatil'),shape(var+'->fld[0].rtx'),offset,size,align]
    if code=='CLOBBER':return ['clobber',str(v(var+'->mode'))]""")
    return old[:a]+walk+'''import json
for i,c in enumerate(%r):
    if c['addr']=='direct':
        cmd('set $addr=gen_rtx_CONST_INT(VOIDmode,12288)')
    else:
        delta={'negative':-12,'positive':12,'zero':0}[c['addr']]
        cmd('set $addr=plus_constant_wide(gen_rtx_REG(SImode,4),%%d)'%%delta)
    cmd('set $m=gen_rtx_MEM(%%smode,$addr)'%%c['src'])
    cmd('call set_mem_offset($m,gen_rtx_CONST_INT(VOIDmode,48))')
    cmd('call set_mem_align($m,36)')
    cmd('set $m->volatil=%%d'%%c['volatile'])
    before=shape('$m')
    if c['fun']=='simplify_subreg':
        cmd('set $r=simplify_subreg(%%smode,$m,%%smode,%%d)'%%(c['dst'],c['src'],c['offset']))
    else:
        cmd('set $r='+c['fun']+'(%%smode,$m)'%%c['dst'])
    print('SHAPE',i,json.dumps(shape('$r')),json.dumps(before==shape('$m')))
print('DONE',%d)
end
continue
'''%(rows,len(rows))

def expected(c):
    fun=c['fun'];dst=c['dst'];src=c['src']
    if c['volatile'] and fun=='gen_lowpart_if_possible':return ['none']
    if c['volatile'] and fun=='gen_lowpart_for_combine':return ['clobber',src+'mode']
    byte=c['offset'];word=byte//4
    if c['addr']=='direct':addr=['int',12288+word]
    else:
        offset={'negative':-12,'positive':12,'zero':0}[c['addr']]+word
        addr=['reg',4] if not offset else ['plus',['reg',4],['int',offset]]
    mem=['mem','SImode',c['volatile'],addr,48+word*4,4,36]
    if dst=='SI':return mem
    size=SIZES[dst]
    return ['subreg',4-size,['extract',size*9,(byte%4)*9,mem]]

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('cc1','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--cc1-sha256',required=True)
    ap.add_argument('--expect-defect',action='store_true')
    a=ap.parse_args();cc=a.cc1.resolve();w=a.work.resolve();w.mkdir()
    require(sha(cc)==a.cc1_sha256,'compiler')
    rows=cases()
    def task(j):
        arch,bits=j;name='%s-%d'%j;d=w/name;d.mkdir()
        (d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n')
        (d/'probe.gdb').write_text(script(rows,arch,bits))
        subprocess.run([cc,'-quiet','-march='+arch,'-mlong-long-%dbit'%bits,'-O2','seed.c','-o','plain.s'],cwd=d,check=True)
        with (d/'gdb.log').open('xb') as f:subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
        log=(d/'gdb.log').read_text()
        require('DONE %d'%len(rows) in log and 'exited normally' in log and 'Python Exception' not in log and 'Traceback' not in log,'probe completion')
        require(sha(d/'seed.s')==sha(d/'plain.s'),'ordinary seed')
        result=[]
        for l in log.splitlines():
            if not l.startswith('SHAPE '):continue
            _,i,z=l.split(' ',2);i=int(i)
            actual,unchanged=z.rsplit(' ',1);actual=json.loads(actual);unchanged=json.loads(unchanged)
            want=expected(rows[i]);require(unchanged,'modified input')
            result.append(dict(index=i,actual=actual,expected=want,pass_shape=actual==want))
        require([r['index'] for r in result]==list(range(len(rows))),'case extent')
        bad=sum(not r['pass_shape'] for r in result)
        print(name,len(result),bad,'deviations',flush=True)
        return dict(profile=name,results=result,deviations=bad,script_sha256=sha(d/'probe.gdb'),log_sha256=sha(d/'gdb.log'),seed_sha256=sha(d/'seed.s'))
    with ThreadPoolExecutor(max_workers=2) as pool:out=list(pool.map(task,[(arch,bits) for arch in ('base','pdp6') for bits in (71,72)]))
    require(sha(cc)==a.cc1_sha256,'compiler drift')
    counts=Counter(rows[r['index']]['fun'] for q in out for r in q['results'] if not r['pass_shape'])
    result=dict(schema='gcc-pdp6-lowpart-units-v473',compiler_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,profiles=out,cases=sum(len(r['results']) for r in out),deviations=sum(counts.values()),deviations_by_function=dict(counts),full_context_complete=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('RESULT',result['cases'],result['deviations'],dict(counts),flush=True)
    if a.expect_defect:
        require(all(r['deviations'] for r in out) and counts['gen_lowpart_if_possible'] and counts['gen_lowpart_for_combine'],'defect not reproduced')
    else:require(not counts,'incorrect lowpart shape')
if __name__=='__main__':main()
