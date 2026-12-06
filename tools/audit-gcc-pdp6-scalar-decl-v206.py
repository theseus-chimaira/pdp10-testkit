#!/usr/bin/env python3
"""Compare VAR/PARM/RESULT metadata and validate both frame trace sites."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import itertools
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-PACKED-PRICE-FINAL-20261206-V205A.json'
TRACE=ROOT/'tools/gcc-pdp6-scalar-trace-v206.gdb.py'
V=runpy.run_path(str(ROOT/'tools/audit-gcc-pdp6-scalar-provenance-v177.py'))
sha,require=V['sha'],V['require']
CASES=list(itertools.product(('QI','HI','SI'),('symbol','frame','nested'),
                            ('char','short','int'),(0,1),(None,0,1)))
DECLS=('VAR_DECL','PARM_DECL','RESULT_DECL')
SOURCE='int q(int a,int b) { return a/b; }\n'


def script(profile):
    arch,opt,bits=profile
    s='''set pagination off
set confirm off
break rest_of_compilation
run -quiet -march=%s -%s -mlong-long-%dbit probe.c -o probe.s
disable 1
set $symbol=gen_rtx_fmt_s(SYMBOL_REF,SImode,"slot")
set $frame=gen_rtx_REG(SImode,14)
set $nested=gen_rtx_MEM(SImode,$frame)
'''%(arch,opt,bits)
    for i,(mode,addr,typ,flag,off) in enumerate(CASES):
        for decl in DECLS:
            s+='set $d=build_decl(%s,0,integer_types[itk_%s])\n'%(decl,typ)
            s+='set $m=gen_rtx_MEM(%smode,$%s)\n'%(mode,addr)
            s+='call set_mem_expr($m,$d)\n'
            if off is not None:s+='call set_mem_offset($m,gen_rtx_CONST_INT(VOIDmode,%d))\n'%off
            s+='call set_mem_align($m,%d)\nset $m->frame_related=%d\n'%({'QI':9,'HI':18,'SI':9}[mode],flag)
            s+=('printf "ROW %d %s %%d %%d\\n",pdp10_scalar_mem_p($m),'
                'pdp10_scalar_qi_word_slot_p($m)\n')%(i,decl)
    return s+'quit\n'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','work','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args()
    prior=json.loads(PARENT.read_text())
    for n,h in prior['source_sha256'].items():require(sha(ROOT.parent/n)==h,'source drift '+n)
    cc1=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc1)==prior['driver_selection']['cc1'],'compiler identity')
    gdb=Path(shutil.which('gdb')).resolve()
    old=json.loads((ROOT/'manifests/PDP6-GCC-SCALAR-PROVENANCE-FINAL-20261205-V177.json').read_text())
    require(sha(gdb)==old['gdb_sha256'],'GDB identity')
    a.work.mkdir()
    def task(profile):
        d=a.work/('%s-%s-%d'%profile);d.mkdir()
        (d/'probe.c').write_text(SOURCE,encoding='ascii')
        f=d/'probe.gdb';f.write_text(script(profile),encoding='ascii')
        log=d/'gdb.log'
        with log.open('wb') as out:
            subprocess.run([gdb,'-nx','-batch','-x',f,cc1],cwd=d,
                           stdout=out,stderr=subprocess.STDOUT,check=True,timeout=120)
        rows=re.findall(r'^ROW (\d+) (\w+) ([01]) ([01])$',log.read_text(),re.M)
        require(len(rows)==len(CASES)*len(DECLS),'metadata grid')
        results=[]
        for i,(mode,addr,typ,flag,off) in enumerate(CASES):
            group=rows[3*i:3*i+3]
            general=int(addr!='nested' and (flag or addr=='frame'))
            narrow=int(general and mode=='SI' and typ=='char' and off==0)
            require(group==[(str(i),decl,str(general),str(narrow)) for decl in DECLS],
                    'declaration classifier difference '+str((profile,CASES[i],group)))
            results.append([i,general,narrow])
        return dict(profile=profile,results=results,script_sha256=sha(f),log_sha256=sha(log))
    profiles=list(itertools.product(('base','pdp6'),('O0','O2','Os'),(71,72)))
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(task,profiles))
    # Reuse the earlier positive control, with the current trace sites.
    q=a.work/'controls';q.mkdir()
    f=q/'control.c';f.write_text(SOURCE,encoding='ascii')
    script_path=q/'control.gdb'
    script_path.write_text('''set pagination off
set confirm off
source %s
break rest_of_compilation
run -quiet -march=pdp6 -O2 -mlong-long-71bit control.c -o control.s
disable 1
set $char=build_decl(VAR_DECL,0,integer_types[itk_char])
set $frame=gen_rtx_REG(SImode,14)
set $m=gen_rtx_MEM(QImode,$frame)
call set_mem_expr($m,$char)
call set_mem_align($m,9)
set $m->frame_related=0
printf "CONTROL narrow %%d\\n",pdp10_scalar_mem_p($m)
set $n=gen_rtx_MEM(SImode,$frame)
call set_mem_expr($n,$char)
call set_mem_offset($n,gen_rtx_CONST_INT(VOIDmode,0))
call set_mem_align($n,9)
set $n->frame_related=0
printf "CONTROL si %%d\\n",pdp10_scalar_mem_p($n)
continue
'''%TRACE,encoding='ascii')
    log=q/'control.log'
    with log.open('wb') as out:
        subprocess.run([gdb,'-nx','-batch','-x',script_path,cc1],cwd=q,
                       stdout=out,stderr=subprocess.STDOUT,check=True,timeout=120)
    txt=log.read_text()
    require('TRACE_ERROR' not in txt and re.findall(r'^CONTROL (\w+) (\d+)$',txt,re.M)==
            [('narrow','1'),('si','1')],'control result')
    found=[json.loads(s[6:]) for s in txt.splitlines() if s.startswith('TRACE ')]
    require(len(found)==2 and {r[0] for r in found}=={'frame-narrow','frame-si'}
            and all(r[3]==0 and r[-1]==1 for r in found) and 'TRACE_DONE 2 0' in txt,
            'fallback trace controls')
    report=dict(schema='gcc-pdp6-scalar-decl-v206',parent_sha256=sha(PARENT),
                cc1_sha256=sha(cc1),gdb_sha256=sha(gdb),script_sha256=sha(Path(__file__)),
                trace_sha256=sha(TRACE),cases=CASES,declarations=DECLS,rows=rows,
                probes=len(CASES)*len(DECLS)*len(rows),
                control=dict(rows=found,script_sha256=sha(script_path),source_sha256=sha(f),
                             log_sha256=sha(log)))
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('PASS',report['probes'],'declaration classifier probes; both trace controls')


if __name__=='__main__':main()
