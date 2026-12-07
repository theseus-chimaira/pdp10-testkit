#!/usr/bin/env python3
"""Bind retained static printer contexts using the exact ELF delta.

Replay one concrete prior operand case per path in selected profiles.
The remaining machine samples are retained, not counted as new runs.
Verify actual strings, object hashes and original probe artifacts.
"""
import argparse
import ast
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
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
    for n in ('prefix','elf-report','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=2);a=ap.parse_args();w=a.work;w.mkdir();prior=load(PARENT);proof=load(a.elf_report);require(proof['parent_sha256']==sha(PARENT) and proof['script_sha256']==sha(ROOT/'tools/audit-gcc-pdp6-elf-delta-v241.py'),'ELF proof');cc=a.prefix/'lib/gcc-lib/pdp10-dec-none/3.2/cc1';require(sha(cc)==proof['cc1_sha256']==prior['driver_selection']['cc1'],'cc1');gdb=shutil.which('gdb')
    specs=(('count','REBIND-FINAL','COUNT-CONTEXT-REBIND',237,'count-v237',('base-71','pdp6-72')),('logic','LOGIC-CONTEXT-FINAL','LOGIC-CONTEXT',238,'run-r2-v238',('base-71','pdp6-72')),('movement','MOVE-ARITH-FINAL','MOVE-ARITH',239,'run-r2-v239',('base-71','pdp6-72')))
    tasks=[];families=[]
    for family,tag,rname,v,folder,profiles in specs:
        f=M/('PDP6-GCC-%s-20261206-V%d.json'%(tag,v));parent=load(f);r=M/('PDP6-GCC-%s-20261206-V%d.json'%(rname,v));require(sha(r)==parent['manifests'][r.name],'historical manifest');report=load(r);require(report['cc1_sha256']==proof['old_cc1_sha256'],'historical compiler');old=Path(parent['private_work'])/folder
        require(sha(old/'vectors.tsv')==report['vectors_sha256'] and sha(old/'samples.tsv')==report['samples_sha256'],'machine evidence '+family)
        seen=set()
        for p in report['profiles']:
            name=p['profile'];d=old/name;require(sha(d/'printer.gdb')==p['gdb_script_sha256'] and sha(d/'printer.s')==p['printer_sha256'] and sha(d/'probe.dobj')==p['object_sha256'],'printer artifacts '+family+' '+name)
            if name not in profiles:continue
            script=(d/'printer.gdb').read_text();line=next(l for l in script.splitlines() if l.startswith('cases='));cases=ast.literal_eval(line[6:]);lines=(d/'printer.s').read_text().splitlines();require(len(cases)==len(lines)==p['cases'],'printer rows');indices={}
            for i,c in enumerate(cases):
                require(c['code']!=184,'changed DIV unexpectedly in old matrix');indices.setdefault(c['id'],i)
            chosen=sorted(indices.values());seen.update(cases[i]['id'] for i in chosen);tasks.append((family,name,script.replace(line,'cases='+repr([cases[i] for i in chosen]),1),[lines[i] for i in chosen],p['seed_sha256'],chosen))
        require(seen=={p['id'] for p in report['paths']},'selected path coverage '+family);families.append(dict(family=family,report_sha256=sha(r),paths=len(seen),retained_cases=report['printer_cases'],retained_intervals=report['samples']))
    def run(t):
        family,name,script,lines,seed,indices=t;d=w/(family+'-'+name);d.mkdir();(d/'seed.c').write_text('unsigned f(unsigned x) { return x << 3; }\n');(d/'printer.gdb').write_text(script)
        with (d/'gdb.log').open('wb') as log:subprocess.run([gdb,'-nx','-batch','-x','printer.gdb',cc],cwd=d,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
        txt=(d/'gdb.log').read_text();require('PRINT_DONE %d\n'%len(lines) in txt and 'exited normally' in txt,'printer completion '+d.name);require((d/'printer.s').read_text().splitlines()==lines and sha(d/'seed.s')==seed,'printer output '+d.name);print('PASS',d.name,len(lines),flush=True)
        return dict(family=family,profile=name,selected_indices=indices,printer_sha256=sha(d/'printer.s'),seed_sha256=sha(d/'seed.s'),script_sha256=sha(d/'printer.gdb'),log_sha256=sha(d/'gdb.log'))
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:rows=list(ex.map(run,tasks))
    result=dict(schema='gcc-pdp6-printer-delta-v241',parent_sha256=sha(PARENT),cc1_sha256=sha(cc),elf_report_sha256=sha(a.elf_report),script_sha256=sha(Path(__file__)),families=families,rows=rows,fresh_selected_cases=sum(len(r['selected_indices']) for r in rows),retained_intervals=sum(r['retained_intervals'] for r in families),source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS selected printers',result['fresh_selected_cases'],'retained intervals',result['retained_intervals'],flush=True)

if __name__=='__main__':main()
