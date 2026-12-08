#!/usr/bin/env python3
"""Verify the v301 annotation deltas by exact generated MD identity."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
SCAN='100e9babaae6ace556157cfac64998ed27eaff30279ac4ef5f8d1209a5a24507'
PAT=re.compile(r'^(.*;\s*\d+\s+)(\*pdp10\.md:\d+)(.*\[length = \d+\])$')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load(p):
    return json.loads(Path(p).read_text())


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('build','work','output'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args()
    require(sha(a.work/'rebind-v305.json')==SCAN,'scan')
    scan=load(a.work/'rebind-v305.json')
    p=M/'PDP6-GCC-NATURAL-GUEST-REBIND-20261207-V288.json'
    require(sha(p)==scan['natural_parent_sha256'],'prior manifest')
    b=load(p);bw=Path(b['private_work'])
    require(sha(bw/'scan-r2-v288.json')==b['reports']['scan-r2-v288.json'],'prior scan')
    oldrows={r['cell']:r for r in load(bw/'scan-r2-v288.json')['rows']}
    p=M/'PDP6-GCC-ANNOTATION-PRODUCER-20261207-V289.json'
    require(sha(p)=='0a2c069e957a2d5f5534da44ee2c7e06190f5b14604b26cb0cafaf2906ecfb2a','inventory parent')
    oldinv=Path(load(p)['private_work'])/'annotation-r2-v289/inventory-v289.json'
    require(sha(oldinv)=='c9c0315b61d716b44349103650ac425b79a154c22e6f6a4debad647875ad793c','old inventory')
    old=load(oldinv)
    require(sha(a.build/'cc1')==scan['cc1_sha256'],'compiler')
    md=ROOT.parent/'pdp10-gcc/gcc/config/pdp10/pdp10.md'
    gen=a.build/'insn-output.c'
    require(subprocess.check_output([a.build/'genoutput','pdp10.md'],cwd=md.parent)==gen.read_bytes(),'generated output')
    require(subprocess.check_output([a.build/'gencodes','pdp10.md'],cwd=md.parent)==(a.build/'insn-codes.h').read_bytes(),'generated codes')
    defs,atoms=runpy.run_path(str(ROOT/'tools/inventory-gcc-pdp6-md-v122.py'))['inventory'](md,gen.read_text())
    def names(ds):
        return {g['name']:(d,g) for d in ds for g in d.get('generated',[])
                if g['role']=='insn' and g['name'].startswith('*pdp10.md:')}
    om,nm=names(old['definitions']),names(defs)
    deltas=[];counts=Counter()
    for r in scan['rows']:
        n=r['cell'];p=bw/'scan-r2-v288'/n/'annotated.s';q=a.work/'rebind-v305'/n/'annotated.s'
        require(sha(p)==oldrows[n]['annotation_sha256'] and sha(q)==r['annotation_sha256'],'annotation bytes')
        if r['annotation_identical']:
            require(sha(p)==sha(q),'unchanged annotation');continue
        u,v=p.read_text().splitlines(),q.read_text().splitlines()
        require(len(u)==len(v),'annotation extent')
        changes=[]
        for i,(x,y) in enumerate(zip(u,v),1):
            if x==y:continue
            f,g=PAT.match(x),PAT.match(y)
            require(f and g and f[1]==g[1] and f[3]==g[3],'non-name delta')
            od,og=om[f[2]];nd,ng=nm[g[2]]
            require(od['id']==nd['id'] and od['sha256']==nd['sha256'],'MD source changed')
            require({k:v for k,v in og.items() if k!='name'}=={k:v for k,v in ng.items() if k!='name'},'generated metadata changed')
            changes.append(dict(line=i,old_name=f[2],new_name=g[2],id=nd['id'],code=ng['code'],definition_sha256=nd['sha256']))
            counts[f[2],g[2]]+=1
        require(changes,'missing delta')
        deltas.append(dict(cell=n,changes=changes))
    require(len(deltas)==202 and counts=={('*pdp10.md:1046','*pdp10.md:1014'):382,('*pdp10.md:2529','*pdp10.md:2497'):294},'delta extent')
    inv=dict(cc1_sha256=scan['cc1_sha256'],md_sha256=sha(md),generated_sha256=sha(gen),definitions=defs,atoms=atoms)
    p=a.work/'inventory-v305.json'
    with p.open('x') as out:json.dump(inv,out,sort_keys=True,indent=2);out.write('\n')
    report=dict(schema='gcc-pdp6-annotation-rebind-v305',cc1_sha256=scan['cc1_sha256'],scan_sha256=SCAN,
                script_sha256=sha(__file__),inventory_sha256=sha(p),exact_cells=722,changed_cells=202,
                changed_records=sum(counts.values()),name_pairs=[dict(old=x,new=y,count=n) for (x,y),n in sorted(counts.items())],
                deltas=deltas,source_complete=False,deployment_ready=False)
    with a.output.open('x') as out:json.dump(report,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 924 cells; 676 name-only changes across two unchanged MD definitions')


if __name__=='__main__':main()
