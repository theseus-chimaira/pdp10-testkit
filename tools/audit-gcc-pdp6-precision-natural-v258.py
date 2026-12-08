#!/usr/bin/env python3
"""Recompile the retained natural emission grid after precision repair."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import runpy
import subprocess

ROOT=Path(__file__).resolve().parents[1]
V=runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-narrow-address-v258.py'))
sha,load,require=V['sha'],V['load'],V['require']
REF=ROOT/'manifests/PDP6-GCC-XORDISI-NATURAL-20261207-V252.json'
CC='df569e06336ce8baf504757dc04ac2ba9224b5959f8ca0c2dd1dc1b611ca236c'


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for n in ('prefix','old-work','work','output'):ap.add_argument('--'+n,type=Path,required=True)
    a=ap.parse_args();p=load(V['PARENT']);w=a.work;w.mkdir()
    require(sha(V['PARENT'])==V['ANCHOR'] and sha(REF)==p['manifest_sha256'][REF.name],'ancestry')
    old=load(REF);cc=a.prefix/V['LIB']
    require(sha(cc)==CC and old['cc1_sha256']==p['cc1_sha256'],'compiler')
    def task(r):
        name=r['cell'];src=a.old_work/name;d=w/name;d.mkdir()
        for f,k in (('oracle.c','source_sha256'),('oracle.s','assembly_sha256'),('command.json','command_sha256')):
            require(sha(src/f)==r[k],'retained input '+name+' '+f)
        cmd=load(src/'command.json');require(sha(Path(cmd[0]))==p['cc1_sha256'],'old compiler')
        cmd[0]=str(cc);(d/'oracle.c').write_bytes((src/'oracle.c').read_bytes())
        (d/'command.json').write_text(json.dumps(cmd)+'\n')
        with (d/'compile.log').open('xb') as f:subprocess.run(cmd,cwd=d,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=90)
        h=sha(d/'oracle.s')
        return dict(cell=name,source_sha256=sha(d/'oracle.c'),command_sha256=sha(d/'command.json'),
                    old_assembly_sha256=r['assembly_sha256'],assembly_sha256=h,identical=h==r['assembly_sha256'])
    require(len(old['rows'])==len({r['cell'] for r in old['rows']})==924,'natural domain')
    with ThreadPoolExecutor(max_workers=4) as ex:rows=list(ex.map(task,old['rows']))
    report=dict(schema='gcc-pdp6-precision-natural-v258',parent_sha256=V['ANCHOR'],cc1_sha256=sha(cc),
                old_cc1_sha256=p['cc1_sha256'],baseline_sha256=sha(REF),script_sha256=sha(__file__),
                identical=sum(r['identical'] for r in rows),changed=sum(not r['identical'] for r in rows),
                rows=rows,source_complete=False,deployment_ready=False)
    with a.output.open('x') as f:json.dump(report,f,sort_keys=True,indent=2);f.write('\n')
    print('PASS 924 natural outputs',report['identical'],'identical',report['changed'],'changed')


if __name__=='__main__':main()
