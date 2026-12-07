#!/usr/bin/env python3
"""Check every natural translation's annotated final output across v240.

This is not a fresh internal producer trace. Coupled with the exact loaded
ELF delta, it binds retained traces to unchanged machine code and template
selection. A change to either the final instruction annotations or the
single repaired template's reachability is a hard rejection.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-DIV-LITERAL-FINAL-20261206-V240.json'

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-prefix','natural-work','elf-report','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=3);a=ap.parse_args();w=a.work;w.mkdir();prior=load(PARENT);require(sha(PARENT)=='dec8fb1393607b98e5412d02bdbc58766ba18177709de282c4c8b685738944fe','parent');elf=load(a.elf_report);require(elf['parent_sha256']==sha(PARENT) and elf['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-elf-delta-v241.py'),'ELF proof')
    lib=Path('lib/gcc-lib/pdp10-dec-none/3.2/cc1');new=a.prefix/lib;old=a.old_prefix/lib;require(sha(new)==elf['cc1_sha256']==prior['driver_selection']['cc1'] and sha(old)==elf['old_cc1_sha256']==prior['old_driver_selection']['cc1'],'cc1 identities')
    r=M/'PDP6-GCC-DIV-LITERAL-NATURAL-20261206-V240.json';require(sha(r)==prior['manifests'][r.name],'natural baseline');rows=load(r)['rows']
    def cell(row):
        n=row['cell'];d=w/n;d.mkdir();src=a.natural_work/n;require(sha(src/'oracle.c')==row['source_sha256'] and sha(src/'oracle.s')==row['assembly_sha256'] and sha(src/'command.json')==row['command_sha256'],'source '+n);(d/'oracle.c').write_bytes((src/'oracle.c').read_bytes());cmd=load(src/'command.json');require(Path(cmd[0]).resolve()==new.resolve(),'command compiler');cmd=cmd+['-dp']
        hashes=[]
        for tag,cc in (('old',old),('new',new)):
            cmd[0]=str(cc)
            with (d/(tag+'.log')).open('wb') as log:subprocess.run(cmd,cwd=d,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=90)
            out=d/(tag+'.s');(d/'oracle.s').rename(out);hashes.append(sha(out))
        require(hashes[0]==hashes[1],'annotated output changed '+n);text=(d/'new.s').read_text();require(not re.search(r';[^\n]*\*DIV/2\b',text),'repaired template reached '+n)
        return dict(cell=n,assembly_sha256=hashes[1],source_sha256=row['source_sha256'],plain_sha256=row['assembly_sha256'],annotation_count=len(re.findall(r'\[length = \d+\]',text)))
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:out=list(ex.map(cell,rows))
    require(len(out)==924 and len({r['cell'] for r in out})==924,'domain');require(sha(new)==elf['cc1_sha256'] and sha(old)==elf['old_cc1_sha256'],'compiler drift')
    report=dict(schema='gcc-pdp6-annotated-delta-v241',parent_sha256=sha(PARENT),cc1_sha256=sha(new),old_cc1_sha256=sha(old),elf_report_sha256=sha(a.elf_report),script_sha256=sha(Path(__file__)),rows=out,identical=924,annotation_count=sum(r['annotation_count'] for r in out),repaired_template_observed=0,source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 924 pairs of annotated assemblies;',report['annotation_count'],'annotations',flush=True)

if __name__=='__main__':main()
