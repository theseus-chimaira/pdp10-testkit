#!/usr/bin/env python3
"""Positive controls for both fallback trace sites in actual cc1."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-SCALAR-METADATA-FINAL-20261205-V176A.json'
TRACE=ROOT/'tools/gcc-pdp6-scalar-trace-v177.gdb.py'


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('git-root','prefix','work','output'):
        p.add_argument('--'+n,type=Path,required=True)
    p.add_argument('--audit',action='store_true')
    a=p.parse_args()
    prior=json.loads(PARENT.read_text())
    root=a.git_root.resolve();w=a.work.resolve()
    cc1=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    gdb=Path(shutil.which('gdb')).resolve()
    require(sha(cc1)==prior['cc1_sha256'] and sha(gdb)==prior['gdb_sha256'],'tool identity')
    for k,h in prior['source_sha256'].items():require(sha(root/k)==h,'source drift '+k)
    source='int q(int a,int b) { return a/b; }\n'
    script="""set pagination off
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
""" % TRACE
    if not a.audit:
        w.mkdir()
        (w/'control.c').write_text(source,encoding='ascii')
        (w/'control.gdb').write_text(script,encoding='ascii')
        with (w/'control.log').open('wb') as log:
            subprocess.run([gdb,'-nx','-batch','-x',w/'control.gdb',cc1],
                           cwd=w,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=120)
    require((w/'control.c').read_text()==source and (w/'control.gdb').read_text()==script,'control input drift')
    txt=(w/'control.log').read_text()
    require('TRACE_ERROR' not in txt and re.findall(r'^CONTROL (\w+) (\d+)$',txt,re.M)==
            [('narrow','1'),('si','1')],'control result')
    rows=[json.loads(s[6:]) for s in txt.splitlines() if s.startswith('TRACE ')]
    require(len(rows)==2 and {r[0] for r in rows}=={'frame-narrow','frame-si'} and
            all(r[3]==0 and r[-1]==1 for r in rows) and
            re.findall(r'^TRACE_DONE (\d+) (\d+)$',txt,re.M)==[('2','0')],
            'fallback trace not observed')
    report=dict(schema='gcc-pdp6-scalar-trace-controls-v177',
        parent_sha256=sha(PARENT),cc1_sha256=sha(cc1),gdb_sha256=sha(gdb),
        trace_sha256=sha(TRACE),tool_sha256=sha(Path(__file__)),
        control_script_sha256=sha(w/'control.gdb'),control_source_sha256=sha(w/'control.c'),
        control_log_sha256=sha(w/'control.log'),rows=rows)
    with a.output.open('x',encoding='ascii') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
    print('Both fallback trace positive controls PASS')

if __name__=='__main__':main()
