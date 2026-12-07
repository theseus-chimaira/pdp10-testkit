#!/usr/bin/env python3
"""Check natural 72-bit variable shift emission in both compilers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
PARENT=ROOT/'manifests/PDP6-GCC-REBIND-PARTIAL-20261207-V250.json'
ANCHOR='ae3d5ec8b915ef8c61870e9c5ca73b63c3c9afdc5da481c0b104346f5d45f744'
LIB=Path('lib/gcc-lib/pdp10-dec-none/3.2/cc1')
SOURCE="""long long raw_shift(long long x, unsigned int n)
{
    return x >> n;
}

unsigned long long raw_xor(unsigned long long x, unsigned int m)
{
    unsigned long long mask = ((unsigned long long)m << 36) + m;
    return x ^ mask;
}

unsigned long long high_mask(unsigned long long x)
{
    return raw_xor(x, (unsigned int)(x >> 36));
}
"""


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require(ok,msg):
    if not ok:raise ValueError(msg)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('old-prefix','prefix','work','output','regression'):
        ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();w=a.work;w.mkdir()
    require(sha(PARENT)==ANCHOR,'parent')
    p=json.loads(PARENT.read_text());r=json.loads(a.regression.read_text())
    require(r['parent_sha256']==ANCHOR and sha(a.old_prefix/LIB)==
            p['cc1_sha256']==r['old_cc1_sha256'] and
            sha(a.prefix/LIB)==r['cc1_sha256'],'compiler identities')
    src=w/'xor-shift-v252.c';src.write_text(SOURCE,encoding='ascii')
    rows=[]
    for arch in ('base','pdp6'):
        for opt in ('O0','O2','Os'):
            outputs=[]
            for tag,prefix in (('old',a.old_prefix),('new',a.prefix)):
                env=dict(os.environ,PDP10_PREFIX=str(prefix),
                         TMPDIR=os.environ.get('TMPDIR') or str(Path.home()/'tmp'))
                for n in ('GCC_EXEC_PREFIX','COMPILER_PATH','LIBRARY_PATH'):
                    env.pop(n,None)
                cmd=[prefix/'bin/pdp10-dec-none-gcc','-march='+arch,
                     '-mlong-long-72bit','-std=c99','-'+opt]
                chosen=subprocess.check_output([*cmd,'-print-prog-name=cc1'],
                                               env=env,text=True).strip()
                require(Path(chosen).resolve()==(prefix/LIB).resolve(),'driver')
                out=w/('%s-%s-%s.s'%(tag,arch,opt))
                subprocess.run([*cmd,'-S','-dp',src.name,'-o',out.name],
                               cwd=w,env=env,check=True,timeout=60)
                outputs.append(out)
            require(sha(outputs[0])==sha(outputs[1]),'changed target output')
            s=outputs[1].read_text()
            matches=re.findall(r'^\s*xor ([0-7]+),([0-7]+)\s*;[^\n]*\bxordisi3\b[^\n]*\n\s*xor ([0-7]+),([0-7]+)',s,re.M)
            require(len(matches)==2,'natural pattern count')
            for d,m,l,m2 in matches:
                require(int(l,8)==int(d,8)+1 and m==m2 and
                        int(m,8) not in (int(d,8),int(l,8)),'natural mask overlap')
            rows.append(dict(arch=arch,opt=opt,assembly_sha256=sha(outputs[1]),
                             occurrences=len(matches)))
    result=dict(schema='gcc-pdp6-xordisi-target-v252',parent_sha256=ANCHOR,
                cc1_sha256=r['cc1_sha256'],old_cc1_sha256=r['old_cc1_sha256'],
                regression_sha256=sha(a.regression),script_sha256=sha(__file__),
                source_sha256=sha(src),rows=rows,identical=6,
                natural_occurrences=12,source_complete=False,deployment_ready=False)
    with a.output.open('x',encoding='ascii') as f:
        json.dump(result,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 6 natural configurations; 12 non-overlapping XOR pairs')


if __name__=='__main__':main()
