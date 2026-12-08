#!/usr/bin/env python3
"""Trace natural narrow register SUBREGs on the frozen compiler.

Do not infer legality from absence in a bounded producer grid.
Track actual simplify_subreg calls and final hard-register conversion.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy
import subprocess
ROOT=Path(__file__).resolve().parents[1]
T=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-loadhi-context-r2-v263.py'))
sha,load,require=T['sha'],T['load'],T['require']
# GDB conditional breakpoints are scoped to narrow integer SUBREGs.
# The separate final conversion hook observes even unsimplified RTL.
def script(arch,bits,opt):
    return '''set pagination off
set confirm off
python
import gdb
counts={}
high=[]
def take(tag,mode,byte,reg):
    key=(tag,mode,byte)
    counts[key]=counts.get(key,0)+1
    if byte!=(2 if mode=="HI" else 3):
        high.append((tag,mode,byte,reg))
def v(expr):return gdb.parse_and_eval(expr)
class Simplify(gdb.Breakpoint):
    def stop(self):
        # Python Breakpoint.stop can run before a native condition is
        # evaluated. Test every predicate before interpreting the union.
        if str(v("innermode"))=="SImode" and str(v("outermode")) in ("HImode","QImode") and str(v("op->code"))=="REG":
            take("SIMPLIFY",str(v("outermode")).replace("mode",""),int(v("byte")),int(v("op->fld[0].rtint")))
        return False
class Hard(gdb.Breakpoint):
    def stop(self):
        if str(v("x->code"))=="SUBREG" and str(v("x->mode")) in ("HImode","QImode") and str(v("x->fld[0].rtx->code"))=="REG" and str(v("x->fld[0].rtx->mode"))=="SImode":
            take("HARD",str(v("x->mode")).replace("mode",""),int(v("x->fld[1].rtint")),int(v("x->fld[0].rtx->fld[0].rtint")))
        return False
s=Simplify("simplify_subreg")
h=Hard("subreg_hard_regno")
end
run -quiet -march=%s -mlong-long-%dbit -%s -std=c99 -fno-builtin -fno-common -ffreestanding oracle.c -o oracle.s
python
for k,n in sorted(counts.items()):print("COUNT",*k,n)
for r in high:print("HIGH",*r)
print("DONE")
end
'''%(arch,bits,opt)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','natural-work','natural-report','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();a.work.mkdir()
    cc=a.prefix/T['LIB'];require(sha(cc)==T['CC'],'compiler freeze')
    old=load(a.natural_report)
    require(old['cc1_sha256']==T['CC'] and len(old['rows'])==16 and not old['errors'] and not old['wrong_result_cells'],'natural report')
    def task(r):
        name=r['cell'];d=a.work/name;d.mkdir();src=a.natural_work/name
        require(sha(src/'oracle.c')==r['input_sha256'] and sha(src/'oracle.s')==r['assembly_sha256'],'source binding')
        (d/'oracle.c').write_bytes((src/'oracle.c').read_bytes())
        (d/'probe.gdb').write_text(script(r['arch'],r['bits'],r['opt']))
        with (d/'gdb.log').open('xb') as f:subprocess.run(['gdb','-nx','-batch','-x','probe.gdb',cc],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=240)
        log=(d/'gdb.log').read_text()
        require('DONE' in log and 'exited normally' in log and 'Python Exception' not in log and 'Error in testing breakpoint condition' not in log,'trace complete')
        require(sha(d/'oracle.s')==r['assembly_sha256'],'trace assembly')
        counts=[l.split()[1:] for l in log.splitlines() if l.startswith('COUNT ')]
        high=[l.split()[1:] for l in log.splitlines() if l.startswith('HIGH ')]
        print(name,'counts',counts,'high',len(high),flush=True)
        return dict(cell=name,counts=counts,high=high,assembly_sha256=sha(d/'oracle.s'),log_sha256=sha(d/'gdb.log'),script_sha256=sha(d/'probe.gdb'))
    def collect(r):
        try:return task(r),None
        except Exception as e:return None,dict(cell=r['cell'],error=str(e))
    with ThreadPoolExecutor(max_workers=2) as ex:done=list(ex.map(collect,old['rows']))
    rows=[r for r,e in done if r];errors=[e for r,e in done if e]
    p=dict(schema='gcc-pdp6-subreg-producer-r2-v264',parent_sha256=T['ANCHOR'],cc1_sha256=T['CC'],script_sha256=sha(__file__),natural_sha256=sha(a.natural_report),rows=rows,errors=errors,source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(p,f,sort_keys=True,indent=2);f.write('\n')
    print('COMPLETE',len(rows),'of 16;',len(errors),'errors')
    if errors:raise SystemExit(1)
if __name__=='__main__':main()
