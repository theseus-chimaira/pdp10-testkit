#!/usr/bin/env python3
"""Compare fresh final RTL annotations without normalizing any differences."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
PARENT=M/'PDP6-GCC-NARROW-REPAIR-FINAL-20261207-V260.json'
ANCHOR='fa48be6caec9792cd0c385b646be8e76c80c53571bae16d51327ade7c6a46055'
PREV=M/'PDP6-GCC-REBIND-FINAL-20261207-V259.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def require(ok,msg):
    if not ok:raise ValueError(msg)
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    ap.add_argument('--jobs',type=int,default=2)
    a=ap.parse_args();w=a.work;w.mkdir()
    require(sha(PARENT)==ANCHOR,'parent')
    p=load(PARENT);require(sha(PREV)==p['manifest_sha256'][PREV.name],'v259 parent')
    prev=load(PREV)
    n='PDP6-GCC-ANNOTATED-REBIND-20261207-V259.json'
    require(sha(M/n)==prev['manifests'][n],'old annotated manifest')
    old=load(M/n)
    n='PDP6-GCC-NARROW-NATURAL-20261207-V260.json'
    require(sha(M/n)==p['manifests'][n],'current natural manifest')
    nat=load(M/n);nw=Path(p['private_work'])/'natural-v260'
    ow=Path(prev['private_work'])/'annotated-v259'
    cc=Path(p['private_prefix'])/'lib/gcc-lib/pdp10-dec-none/3.2/cc1'
    require(sha(cc)==nat['cc1_sha256']==p['cc1_sha256'] and old['cc1_sha256']==prev['cc1_sha256'],'compiler binding')
    before={r['cell']:r for r in old['rows']}
    require(len(before)==len(nat['rows'])==924,'grid')
    def task(r):
        name=r['cell'];src=nw/name;d=w/name;d.mkdir()
        q=before[name];prior=ow/name/'oracle.s'
        require(sha(prior)==q['assembly_sha256'],'prior annotated '+name)
        require(sha(src/'oracle.c')==r['source_sha256']==q['source_sha256'] and
                sha(src/'oracle.s')==r['assembly_sha256'] and
                r['old_assembly_sha256']==q['plain_sha256'] and
                sha(src/'command.json')==r['command_sha256'],'natural identity '+name)
        cmd=load(src/'command.json')
        require(Path(cmd[0]).resolve()==cc.resolve(),'compiler selection')
        (d/'oracle.c').write_bytes((src/'oracle.c').read_bytes())
        with (d/'compile.log').open('xb') as f:
            subprocess.run(cmd+['-dp'],cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=90)
        data=(d/'oracle.s').read_bytes()
        count=len(re.findall(rb'\[length = \d+\]',data))
        return dict(cell=name,source_sha256=r['source_sha256'],plain_sha256=r['assembly_sha256'],
                    old_annotation_sha256=q['assembly_sha256'],assembly_sha256=sha(d/'oracle.s'),
                    annotation_count=count,old_annotation_count=q['annotation_count'],
                    identical=data==prior.read_bytes(),plain_identical=r['identical'])
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:rows=list(ex.map(task,nat['rows']))
    require(len(rows)==924 and sha(cc)==p['cc1_sha256'],'final identity')
    result=dict(schema='gcc-pdp6-annotated-rebind-v261',parent_sha256=ANCHOR,
                cc1_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,
                identical=sum(r['identical'] for r in rows),
                changed=sum(not r['identical'] for r in rows),
                annotation_count=sum(r['annotation_count'] for r in rows),
                source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 924 annotated outputs;',result['identical'],'identical;',result['changed'],'changed;',result['annotation_count'],'annotations')
if __name__=='__main__':main()
