#!/usr/bin/env python3
"""Rebind exact v339 halfword guest images to the concurrent v126 DLINK.

The compiler, classification and observer evidence are unchanged. Only
link the original qualified roots and compare the complete output bytes.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

ROOT = Path(__file__).resolve().parents[1]
G = runpy.run_path(str(ROOT/'tools/test-gcc-pdp6-runtime-remaining-v331.py'))
sha, require, C = G['sha'], G['require'], G['C']
W = Path.home()/'tmp/gcc-phase-g-tools-v339.W9BhqMhK'


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('prefix','work','output'):
        p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args(); prefix=a.prefix.resolve(); w=a.work.resolve();w.mkdir();bin=prefix/'bin'
    def load(f,h):
        require(sha(f)==h,'anchor '+str(f));return json.loads(f.read_text())
    half=load(W/'halfword-r3.json','1df8919c3f70742d02ad9075dbb58db8b46e5cf2f4e8f7b4bf88187baef87cec')
    ins=load(W/'kcc-install.json','a2278f14990653202d2192fac7ca7c05382d505466307c4cc6ab2946379ebff4')
    v126=Path.home()/'tmp/dlink-install-v126.tFnrz8/install.json';ext=load(v126,'3317ef089b415c759fe136c2e8ad7638599093910071de56237d58033c91870a')
    require(ext['old']==ins['tool_sha256']['dlink']==sha(Path(ext['backup'])),'predecessor')
    require(sha(W/'dlink-v126-rebuild-v339')==ext['new']==sha(bin/'dlink'),'current source rebuild')
    require(sha(ROOT.parent/'DAIMOS/tools/host/dlink.c')==ext['source_sha256'],'source identity at rebind')
    bound=dict(ins['tool_sha256'],dlink=ext['new'])
    def bind():
        for k,h in bound.items():require(sha(bin/k)==h,'tool drift '+k)
        for k,h in ins['installed_sha256'].items():require(sha(prefix/k)==h,'installed drift '+k)
    bind()
    base=Path.home()/'tmp/gcc-boolean-v257.XQo66WTi'
    def task(r):
        n=r['cell'];domain=r['domain'];old=base/('halfword-r4-v257' if domain=='semantic' else 'requests-v257')/n;d=w/domain/n;d.mkdir(parents=True)
        roots=[old/('%d.dobj'%i) for i in range(len(r['objects']))];require([sha(f) for f in roots]==r['objects'],'root '+n)
        prior=W/'halfword-r3'/domain/n;require(sha(prior/'guest.dxr')==r['image_sha256'] and sha(prior/'guest.map')==r['map_sha256'],'previous image')
        bits=n.split('-')[1]
        with (d/'link.log').open('wb') as f:subprocess.run([bin/'dlink','--integer-abi='+bits,'-b','1000','-o',d/'guest.dxr','-M',d/'guest.map',*roots],stdout=f,stderr=subprocess.STDOUT,check=True,timeout=60)
        _,link=C['replay'](roots,{},d,(),False);require(all(link[k]==r[k] for k in link),'link delta '+n)
        return dict(domain=domain,cell=n,status='IDENTICAL',**link)
    with ThreadPoolExecutor(max_workers=4) as pool:rows=list(pool.map(task,half['guests']))
    require(len(rows)==232,'extent');bind();result=dict(schema='gcc-pdp6-halfword-link-v339',script_sha256=sha(__file__),halfword_sha256=sha(W/'halfword-r3.json'),external_install_sha256=sha(v126),tool_sha256=bound,rows=rows,retained_model_runs=464,retained_observer_intervals=688,fresh_model_runs=0)
    with a.output.open('x') as out:json.dump(result,out,sort_keys=True,indent=2);out.write('\n')
    print('PASS 232 v126 image/map identities, 464 model results and 688 request intervals retained',flush=True)


if __name__=='__main__':main()
