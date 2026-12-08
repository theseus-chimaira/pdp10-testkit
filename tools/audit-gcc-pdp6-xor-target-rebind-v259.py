#!/usr/bin/env python3
"""Replay the natural raw72 XOR producers with the repaired compiler."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
M=ROOT/'manifests'
P=M/'PDP6-GCC-SCALAR-PRECISION-REPAIR-FINAL-20261207-V258.json'
ANCHOR='7c698a25790285daf384b758f88da22253c6e0b57712e107af36f45c847bb9f3'
LIB='lib/gcc-lib/pdp10-dec-none/3.2/cc1'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
def require(ok,msg):
    if not ok:raise ValueError(msg)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--work',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir()
    require(sha(P)==ANCHOR,'parent')
    p=load(P);anc=dict(p['manifest_sha256'],**p['manifests'])
    def bound(n):
        require(sha(M/n)==anc[n],'manifest '+n)
        return load(M/n)
    old=bound('PDP6-GCC-XORDISI-REPAIR-FINAL-20261207-V252.json')
    ref=bound('PDP6-GCC-XORDISI-TARGET-20261207-V252.json')
    om=bound('PDP6-GCC-MD-INVENTORY-20261207-V252.json')
    nm=bound('PDP6-GCC-MD-INVENTORY-20261207-V258.json')
    require(ref['cc1_sha256']==old['cc1_sha256']==om['cc1_sha256'],'old compiler')
    prefix=Path(p['private_prefix']);cc=prefix/LIB;gcc=prefix/'bin/pdp10-dec-none-gcc'
    require(sha(cc)==nm['cc1_sha256']==p['cc1_sha256'],'compiler')
    gen=lambda m:{g['code']:g['name'] for d in m['definitions'] for g in d.get('generated',[])}
    x,y=gen(om),gen(nm)
    require(set(x)==set(y) and len(x)==563,'code domain')
    ren={x[k]:y[k] for k in x if x[k]!=y[k]}
    pattern=re.compile(rb'(; \d+\t)(\*pdp10\.md:\d+)(?=(?:/\d+)?\t\[length = )')
    olddir=Path(old['private_work'])/'target-r2-v252'
    src=w/'xor-shift-v252.c';src.write_bytes((olddir/src.name).read_bytes())
    require(sha(src)==ref['source_sha256'],'fixture')
    env=dict(os.environ,PDP10_PREFIX=str(prefix),TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
    rows=[]
    for r in ref['rows']:
        arch,opt=r['arch'],r['opt'];f='new-%s-%s.s'%(arch,opt)
        oldasm=olddir/f;out=w/f
        require(sha(oldasm)==r['assembly_sha256'],'old target')
        cmd=[gcc,'-march='+arch,'-mlong-long-72bit','-std=c99','-'+opt]
        require(Path(subprocess.check_output([*cmd,'-print-prog-name=cc1'],env=env,text=True).strip()).resolve()==cc.resolve(),'driver')
        subprocess.run([*cmd,'-S','-dp',src.name,'-o',out.name],cwd=w,env=env,check=True)
        expect=pattern.sub(lambda m:m.group(1)+ren.get(m.group(2).decode(),m.group(2).decode()).encode(),oldasm.read_bytes())
        require(expect==out.read_bytes(),'natural xor output')
        pairs=re.findall(r'^\s*xor ([0-7]+),([0-7]+)\s*;[^\n]*\bxordisi3\b[^\n]*\n\s*xor ([0-7]+),([0-7]+)',out.read_text(),re.M)
        require(len(pairs)==2==r['occurrences'],'XOR count')
        for d,m,l,m2 in pairs:
            require(int(l,8)==int(d,8)+1 and m==m2 and int(m,8) not in (int(d,8),int(l,8)),'XOR overlap')
        rows.append(dict(r,old_assembly_sha256=r['assembly_sha256'],assembly_sha256=sha(out)))
    require(len(rows)==6,'grid')
    report=dict(schema='gcc-pdp6-xor-target-rebind-v259',parent_sha256=ANCHOR,
                cc1_sha256=sha(cc),script_sha256=sha(__file__),rows=rows,
                source_sha256=sha(src),natural_occurrences=12,source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 6 natural raw72 cells / 12 disjoint pairs')
if __name__=='__main__':main()
